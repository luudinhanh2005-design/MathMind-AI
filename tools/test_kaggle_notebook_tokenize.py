# -*- coding: utf-8 -*-
"""Test cell 'tokenize' của notebook bằng tokenizer V1 (không cần GPU/model).

Chạy: python tools/test_kaggle_notebook_tokenize.py
"""
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NB = REPO / "tools" / "kaggle_train_viet_geometry_vqa.ipynb"
SIM = Path(os.environ.get("TEMP", ".")) / "opencode" / "kaggle_sim"
WORK = SIM / "work" / "kaggle_work" / "MathMind-AI-V2"


def main() -> int:
    from transformers import AutoTokenizer

    nb = json.loads(NB.read_text(encoding="utf-8"))
    cells = {c["id"]: "".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"}

    # Dung lai tokenizer V1 nhung viet lai config (ban goc de "extra_special_tokens"
    # dang list -> transformers >=4.57 bao loi).
    tok_dir = SIM / "tok_v1"
    tok_dir.mkdir(parents=True, exist_ok=True)
    src = REPO / "models" / "qwen3_4b_math_final"
    for name in ("tokenizer.json", "chat_template.jinja"):
        (tok_dir / name).write_bytes((src / name).read_bytes())
    (tok_dir / "tokenizer_config.json").write_text(json.dumps({
        "tokenizer_class": "Qwen2Tokenizer",
        "eos_token": "<|im_end|>",
        "pad_token": "<|endoftext|>",
        "model_max_length": 131072,
        "clean_up_tokenization_spaces": False,
    }), encoding="utf-8")

    def load(name, limit):
        rows = []
        with (WORK / "data" / name).open(encoding="utf-8") as f:
            for line in f:
                rows.append(json.loads(line))
                if len(rows) >= limit:
                    break
        return rows

    tok = AutoTokenizer.from_pretrained(str(tok_dir), trust_remote_code=True)
    tok.chat_template = (tok_dir / "chat_template.jinja").read_text(encoding="utf-8")
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    tok.padding_side = "right"
    print("Tokenizer:", type(tok).__name__, "| vocab", len(tok))

    def apply_template(messages, tokenize=False, add_generation_prompt=False, **kw):
        kw.setdefault("enable_thinking", False)
        try:
            return tok.apply_chat_template(messages, tokenize=tokenize,
                                           add_generation_prompt=add_generation_prompt, **kw)
        except TypeError:
            kw.pop("enable_thinking", None)
            return tok.apply_chat_template(messages, tokenize=tokenize,
                                           add_generation_prompt=add_generation_prompt, **kw)

    ns = {
        "__name__": "__main__",
        "TOKENIZER": tok,
        "apply_template": apply_template,
        "MAX_LEN": 1536,
        "TRAIN_ROWS": load("train.jsonl", 400),
        "VAL_ROWS": load("val.jsonl", 40),
    }
    print("Thu 400 mau train + 40 val")
    exec(compile(cells["tokenize"], "tokenize", "exec"), ns)

    train_ds = ns["train_ds"]
    ex = train_ds[0]
    n_mask = sum(1 for l in ex["labels"] if l == -100)
    print(f"\nMau 0: {len(ex['input_ids'])} token, {n_mask} token bi mask")
    print("Giai doan mask (dau):", tok.decode([t for t in ex["input_ids"][:n_mask]][:40]))
    print("Phan duoc hoc (dau):", tok.decode([t for t, l in zip(ex["input_ids"], ex["labels"]) if l != -100][:40]))

    # Collator thật sự dùng trong cell train
    from transformers import DataCollatorForSeq2Seq
    coll = DataCollatorForSeq2Seq(tok, padding=True, pad_to_multiple_of=8, label_pad_token_id=-100)
    batch = coll([train_ds[i] for i in range(3)])
    print("\nBatch:", {k: tuple(v.shape) for k, v in batch.items()})
    assert batch["labels"].shape == batch["input_ids"].shape
    print("\nTOKENIZE CELL: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
