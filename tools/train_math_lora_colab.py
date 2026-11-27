"""Train LoRA adapter cho Qwen3-4B Math bằng QLoRA trên Google Colab (T4).

Bản này sửa các vấn đề của lần train 2.000 câu:
  * File SFT xếp theo môn -> lấy N dòng đầu chỉ ra algebra. Nay có --shuffle.
  * max_len 1024 cắt mất đáp án của 30% câu hình học. Nay --max-len mặc định 1536
    và --drop-overlong (bỏ câu quá dài thay vì cắt cụt).
  * Loss tính cả phần đề bài -> lãng phí. Nay --mask-prompt (chỉ học phần trả lời).
  * T4 không hỗ trợ bf16 -> dùng fp16 + 8bit optimizer + gradient checkpointing.
  * Chạy dài trên Colab hay bị ngắt -> checkpoint theo bước + tự resume + --max-hours.

Ví dụ (phase 1 - toàn bộ kho, 1 epoch):
    python train_math_lora_colab.py \
        --sft-path /content/work/train.jsonl \
        --output-dir /content/drive/MyDrive/qwen3_4b_math_full \
        --max-rows 0 --shuffle --drop-overlong --mask-prompt \
        --max-len 1536 --epochs 1 --batch-size 1 --grad-accum 8 \
        --save-steps 100 --max-hours 5

Ví dụ (phase 2 - tăng cường hình học, nối tiếp adapter phase 1):
    python train_math_lora_colab.py \
        --sft-path /content/work/train.jsonl \
        --output-dir /content/drive/MyDrive/qwen3_4b_math_geo \
        --resume-adapter /content/drive/MyDrive/qwen3_4b_math_full \
        --subject-filter geometry \
        --shuffle --drop-overlong --mask-prompt \
        --max-len 1536 --epochs 3 --batch-size 1 --grad-accum 8 \
        --save-steps 100 --max-hours 3

Chỉ kiểm tra dữ liệu, không train:
    python train_math_lora_colab.py --sft-path ... --max-len 1536 --dry-run
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
from pathlib import Path

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import torch
from datasets import Dataset
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    DataCollatorForSeq2Seq,
    Trainer,
    TrainerCallback,
    TrainingArguments,
)

BASE_MODEL = "Qwen/Qwen3-4B"
SFT_TRAIN_PATH = "data/processed/sft/train.jsonl"
OUTPUT_DIR = "/content/qwen3_4b_math_full"

# Thời gian/bước đo được trên T4 với batch 1 + gradient checkpointing, quy về
# 1024 token. Dùng để in ước lượng thời gian trước khi train (chỉ là dự báo).
SECONDS_PER_STEP_AT_1024 = 17.0


# ---------------------------------------------------------------------------
# Dữ liệu
# ---------------------------------------------------------------------------


def load_rows(
    path: str,
    subject_filter: list[str] | None = None,
    use_shuffle: bool = True,
    seed: int = 42,
    max_rows: int = 0,
) -> list[dict]:
    """Đọc JSONL SFT, giữ metadata môn để thống kê.

    ``max_rows=0`` nghĩa là lấy toàn bộ. Luôn xáo trộn trước khi cắt, vì file
    gốc xếp theo môn (algebra -> prealgebra -> ... -> gsm8k), cắt thẳng sẽ chỉ
    lấy được 1-2 môn đầu.
    """
    rows: list[dict] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            messages = item.get("messages") or item.get("conversations")
            if not messages:
                continue
            subject = item.get("subject") or item.get("source") or "unknown"
            if subject_filter and subject not in subject_filter:
                continue
            rows.append(
                {
                    "messages": messages,
                    "subject": subject,
                    "level": str(item.get("level") or ""),
                }
            )

    if use_shuffle:
        random.Random(seed).shuffle(rows)
    if max_rows and max_rows > 0:
        rows = rows[:max_rows]
    return rows


def tokenize_example(example: dict, tokenizer, mask_prompt: bool) -> dict:
    """Tokenize 1 hội thoại (không cắt) và mask phần đề nếu cần."""
    messages = example["messages"]
    text = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=False
    )
    # Không truncate ở đây: cần đo độ dài thật để quyết định bỏ hay cắt.
    encoded = tokenizer(text, truncation=False, padding=False)
    input_ids = encoded["input_ids"]
    labels = list(input_ids)

    if mask_prompt and len(messages) >= 2:
        prompt_text = tokenizer.apply_chat_template(
            messages[:-1], tokenize=False, add_generation_prompt=True
        )
        prompt_ids = tokenizer(prompt_text, add_special_tokens=False)["input_ids"]
        # Template phải là tiền tố của câu đầy đủ; nếu lệch (tokenizer khác
        # phiên bản) thì bỏ mask để không làm hỏng nhãn.
        if input_ids[: len(prompt_ids)] == prompt_ids:
            for i in range(min(len(prompt_ids), len(labels))):
                labels[i] = -100

    encoded["labels"] = labels
    return encoded


def prepare_dataset(
    rows: list[dict],
    tokenizer,
    max_len: int,
    mask_prompt: bool,
    drop_overlong: bool,
) -> tuple[Dataset, dict]:
    """Tokenize + lọc câu quá dài, trả về dataset và thống kê."""
    raw = Dataset.from_list(rows)
    tokenized = raw.map(
        lambda ex: tokenize_example(ex, tokenizer, mask_prompt),
        remove_columns=["messages"],
        desc="Tokenize",
    )
    tokenized = tokenized.map(
        lambda ex: {"length": len(ex["input_ids"])}, desc="Đo độ dài"
    )

    # Thống kê độ dài trên toàn bộ mẫu TRƯỚC khi cắt/bỏ, để thấy rõ đánh đổi.
    all_lengths = sorted(tokenized["length"])

    overlong = tokenized.filter(lambda ex: ex["length"] > max_len)
    dropped = 0
    if drop_overlong:
        tokenized = tokenized.filter(lambda ex: ex["length"] <= max_len)
        dropped = len(overlong)
    elif len(overlong):
        # Không bỏ: cắt cụt cho vừa max_len (chấp nhận mất phần cuối).
        tokenized = tokenized.map(
            lambda ex: {
                "input_ids": ex["input_ids"][:max_len],
                "labels": ex["labels"][:max_len],
            },
            desc="Cắt bớt câu dài",
        )

    lengths = all_lengths
    if not lengths:
        raise SystemExit("Không còn mẫu nào sau khi lọc — kiểm tra lại --max-len/--subject-filter.")

    def pct(q: float) -> int:
        return lengths[min(len(lengths) - 1, int(q * len(lengths)))]

    stats = {
        "rows": len(tokenized),
        "dropped_overlong": dropped,
        "overlong_subjects": {},
        "p50": pct(0.50),
        "p90": pct(0.90),
        "p95": pct(0.95),
        "max": lengths[-1],
    }
    if dropped:
        counts: dict[str, int] = {}
        for subject in overlong["subject"]:
            counts[subject] = counts.get(subject, 0) + 1
        stats["overlong_subjects"] = dict(
            sorted(counts.items(), key=lambda kv: -kv[1])
        )

    return tokenized, stats


def count_by_subject(dataset: Dataset) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for subject in dataset["subject"]:
        counts[subject] = counts.get(subject, 0) + 1
    return sorted(counts.items(), key=lambda kv: -kv[1])


def latest_checkpoint(output_dir: str) -> str | None:
    """Checkpoint mới nhất (sort theo số, không theo tên chuỗi)."""
    root = Path(output_dir)
    if not root.is_dir():
        return None
    found: list[tuple[int, Path]] = []
    for item in root.glob("checkpoint-*"):
        suffix = item.name.rsplit("-", 1)[-1]
        if suffix.isdigit():
            found.append((int(suffix), item))
    if not found:
        return None
    found.sort(key=lambda pair: pair[0])
    return str(found[-1][1])


# ---------------------------------------------------------------------------
# Callback: dừng an toàn khi hết "giờ được phép" của phiên Colab
# ---------------------------------------------------------------------------


class TimeLimitCallback(TrainerCallback):
    def __init__(self, hours: float) -> None:
        self.hours = hours
        self.deadline: float | None = None

    def on_train_begin(self, args, state, control, **kwargs):  # noqa: ANN001
        # Bắt đầu tính giờ khi train thật sự chạy (bỏ qua thời gian nạp model/tokenize).
        self.deadline = time.time() + self.hours * 3600.0
        return control

    def on_step_end(self, args, state, control, **kwargs):  # noqa: ANN001
        if self.deadline is not None and time.time() >= self.deadline:
            print(
                f"\n[HẾT GIỜ {self.hours:g}h] Dừng an toàn tại step {state.global_step}. "
                "Lần sau chạy lại đúng lệnh này để tiếp tục từ checkpoint.",
                flush=True,
            )
            # Lưu checkpoint ngay tại bước dừng để phiên sau không phải làm lại.
            control.should_save = True
            control.should_training_stop = True
        return control


# ---------------------------------------------------------------------------
# Train
# ---------------------------------------------------------------------------


def build_model(args, tokenizer):
    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_use_double_quant=True,
    )
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        quantization_config=bnb,
        device_map={"": 0},
        torch_dtype=torch.float16,
    )
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

    if args.resume_adapter:
        print(f"Nối tiếp adapter: {args.resume_adapter}", flush=True)
        model = PeftModel.from_pretrained(model, args.resume_adapter, is_trainable=True)
    else:
        lora = LoraConfig(
            r=args.lora_r,
            lora_alpha=args.lora_alpha,
            lora_dropout=0.05,
            target_modules=[
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
            task_type="CAUSAL_LM",
        )
        model = get_peft_model(model, lora)
    model.print_trainable_parameters()
    return model


def make_trainer(args, model, tokenizer, dataset):
    # Trainer của transformers >= 4.53 đổi tên tham số tokenizer -> processing_class.
    kwargs = dict(
        model=model,
        args=TrainingArguments(
            output_dir=args.output_dir,
            per_device_train_batch_size=args.batch_size,
            gradient_accumulation_steps=args.grad_accum,
            num_train_epochs=args.epochs,
            learning_rate=args.lr,
            fp16=True,
            bf16=False,
            optim="paged_adamw_8bit",
            gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False},
            logging_steps=10,
            save_strategy="steps",
            save_steps=args.save_steps,
            save_total_limit=3,
            save_safetensors=True,
            report_to="none",
            seed=args.seed,
            data_seed=args.seed,
            lr_scheduler_type="cosine",
            warmup_ratio=0.03,
            dataloader_num_workers=0,
        ),
        train_dataset=dataset,
        data_collator=DataCollatorForSeq2Seq(
            tokenizer,
            padding=True,
            label_pad_token_id=-100,
        ),
    )
    try:
        trainer = Trainer(processing_class=tokenizer, **kwargs)
    except TypeError:
        trainer = Trainer(tokenizer=tokenizer, **kwargs)
    if args.max_hours and args.max_hours > 0:
        trainer.add_callback(TimeLimitCallback(args.max_hours))
    return trainer


def print_plan(dataset: Dataset, stats: dict, args) -> None:
    steps = math.ceil(
        len(dataset) / (args.batch_size * args.grad_accum) * args.epochs
    )
    sec_per_step = SECONDS_PER_STEP_AT_1024 * args.max_len / 1024.0
    sec_per_step *= 1.0 if args.batch_size == 1 else 1.45
    hours = steps * sec_per_step / 3600.0

    print("\n=== KẾ HOẠCH TRAIN ===", flush=True)
    print(f"Tổng mẫu           : {stats['rows']}")
    if stats["dropped_overlong"]:
        print(f"Bỏ vì quá dài      : {stats['dropped_overlong']}  "
              f"{stats['overlong_subjects']}")
    print("Phân bố môn        :")
    for subject, count in count_by_subject(dataset):
        print(f"  - {subject:24s} {count:5d}")
    print(f"Token p50/p90/p95  : {stats['p50']} / {stats['p90']} / {stats['p95']} "
          f"(max {stats['max']})")
    print(f"Epoch              : {args.epochs}")
    print(f"Batch x accum      : {args.batch_size} x {args.grad_accum}")
    print(f"Tổng bước          : ~{steps}")
    print(f"Ước lượng thời gian: ~{hours:.1f} giờ ({sec_per_step:.0f}s/bước)")
    if args.max_hours and args.max_hours > 0:
        print(f"Giới hạn phiên     : {args.max_hours:g} giờ (sẽ dừng an toàn)")
    print("======================\n", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--sft-path", default=SFT_TRAIN_PATH)
    parser.add_argument("--output-dir", default=OUTPUT_DIR)
    parser.add_argument(
        "--resume-adapter",
        default="",
        help="Adapter cũ để nối tiếp (phase 2). Để trống = train mới từ base.",
    )
    parser.add_argument("--max-rows", type=int, default=0, help="0 = lấy toàn bộ")
    parser.add_argument("--max-len", type=int, default=1536)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=8)
    parser.add_argument("--save-steps", type=int, default=100)
    parser.add_argument(
        "--max-hours",
        type=float,
        default=0,
        help="Tự dừng an toàn sau N giờ (0 = chạy đến hết). Dùng cho phiên Colab.",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--shuffle",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Xáo trộn trước khi cắt (mặc định bật).",
    )
    parser.add_argument("--drop-overlong", action="store_true")
    parser.add_argument("--mask-prompt", action="store_true")
    parser.add_argument(
        "--subject-filter",
        default="",
        help="Chỉ lấy vài môn, ví dụ: geometry hoặc geometry,precalculus",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    subject_filter = [s.strip() for s in args.subject_filter.split(",") if s.strip()]

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    rows = load_rows(
        args.sft_path,
        subject_filter=subject_filter or None,
        use_shuffle=args.shuffle,
        seed=args.seed,
        max_rows=args.max_rows,
    )
    if not rows:
        raise SystemExit("Không đọc được dòng nào từ --sft-path (hoặc filter rỗng).")
    print(f"Đọc {len(rows)} mẫu từ {args.sft_path}", flush=True)

    dataset, stats = prepare_dataset(
        rows,
        tokenizer,
        max_len=args.max_len,
        mask_prompt=args.mask_prompt,
        drop_overlong=args.drop_overlong,
    )
    print_plan(dataset, stats, args)

    if args.dry_run:
        print("DRY-RUN: chỉ kiểm tra dữ liệu, không train.")
        return

    assert torch.cuda.is_available(), "Không thấy GPU — Colab cần Runtime > T4 GPU."
    print(f"GPU: {torch.cuda.get_device_name(0)}", flush=True)

    model = build_model(args, tokenizer)
    trainer = make_trainer(
        args, model, tokenizer, dataset.select_columns(["input_ids", "labels"])
    )

    # Checkpoint cũ có thể chứa scaler.pt rỗng -> Trainer._load_scaler nổ với
    # AttributeError: 'NoneType' object has no attribute 'load_state_dict'.
    def _safe_load_scaler(self, resume_from_checkpoint=None):  # noqa: ANN001
        return None

    Trainer._load_scaler = _safe_load_scaler  # type: ignore[assignment]

    resume_from = latest_checkpoint(args.output_dir)
    if resume_from:
        print(f"Tiếp tục từ {resume_from}", flush=True)
    else:
        print("Bắt đầu train mới từ đầu.", flush=True)

    trainer.train(resume_from_checkpoint=resume_from)
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    print(f"DA TRAIN XONG -> {args.output_dir}")
    print("Nếu còn bước chưa chạy hết: chạy lại đúng lệnh này để tiếp tục.")


if __name__ == "__main__":
    main()
