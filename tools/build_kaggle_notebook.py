# -*- coding: utf-8 -*-
"""Sinh notebook Kaggle train Viet-Geometry-VQA (V2).

Chạy:  python tools/build_kaggle_notebook.py
Ghi ra: tools/kaggle_train_viet_geometry_vqa.ipynb
"""
import json
from pathlib import Path

OUT_PATH = Path(__file__).with_name("kaggle_train_viet_geometry_vqa.ipynb")

MD_INTRO = r"""# MathMind-AI V2 — Fine-tune Qwen3-4B trên Viet-Geometry-VQA (Kaggle)

Notebook tự động: dữ liệu -> làm sạch -> trộn replay V1 -> QLoRA tiếp nối adapter V1 -> lưu adapter -> eval mẫu.

## Chuẩn bị (làm 1 lần, trước khi Save & Run All)

1. **Add Input**: dataset `Viet-Geometry-VQA` (dạng `save_to_disk` hoặc parquet/json).
2. **Add Input**: dataset chứa adapter V1 `qwen3_4b_math_final`
   (bắt buộc có `adapter_config.json` + `adapter_model.safetensors`).
   Notebook **dừng và báo lỗi** nếu thiếu — không train lại từ base.
3. **Add Input (khuyến nghị)**: `data/processed/sft/train.jsonl` của V1 (13.136 mẫu)
   để trộn replay, chống quên kiến thức cũ.
4. Settings: Accelerator = **GPU T4 x2** (hoặc P100), Internet = **On**.
5. **Save Version -> Save & Run All**. Sau khi bấm, có thể tắt máy.

## Ghi chú

- Checkpoint mỗi 100 bước trong `/kaggle/working/MathMind-AI-V2/checkpoints`.
- Chạy lại notebook sẽ **tự resume** từ checkpoint mới nhất.
- Kết quả cuối: `final_adapter/`, `logs/`, `eval/`, file zip tổng.
"""

MD_DATA = r"""## Bước 2 — Dựng dữ liệu SFT từ Viet-Geometry-VQA

Mỗi dòng của dataset là 1 bài (10 lượt hỏi–đáp). Notebook tách thành từng cặp
`(câu hỏi, câu trả lời)` và gắn phần `description` (mô tả hình + đề) làm ngữ cảnh,
vì đây là dataset ảnh: không có `description` thì câu hỏi vô nghĩa.

Lọc bỏ các dòng không phải hình học (ví dụ "Bức ảnh ... không có hình học").
"""

MD_MODEL = r"""## Bước 4 — Nạp base Qwen3-4B (4-bit) + adapter V1

Adapter V1 được nạp bằng `PeftModel(..., is_trainable=True)` và **train tiếp trực tiếp**
(không merge, không khởi tạo LoRA mới) => đúng nghĩa "tiếp tục từ checkpoint-1730".
"""

MD_TRAIN = r"""## Bước 5 — QLoRA training (resume được)

Cùng cấu hình V1: r=16, alpha=32, 7 target module, `paged_adamw_8bit`, mask prompt,
drop mẫu quá dài thay vì cắt cụt lời giải.
"""

MD_FINAL = r"""## Bước 6 — Lưu adapter, sinh thử, đóng gói

Xuất `final_adapter/`, log CSV, report JSON, 5 câu sinh thử và file zip để tải về.
"""

CELL_ENV = r'''# ===== Cell 1: cấu hình + kiểm tra môi trường =====
import os, sys, json, math, random, shutil, subprocess, zipfile, time
from pathlib import Path

# QLoRA 4-bit khong chay duoc DataParallel -> chi dung 1 GPU (T4 x2 van chi dung 1).
# Phai dat TRUOC khi import torch.
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")

IN_KAGGLE = Path("/kaggle/working").exists()
WORK = Path("/kaggle/working") if IN_KAGGLE else Path("./kaggle_work")
WORK.mkdir(parents=True, exist_ok=True)
OUT = WORK / "MathMind-AI-V2"
for _sub in ["data", "checkpoints", "logs", "eval", "final_adapter"]:
    (OUT / _sub).mkdir(parents=True, exist_ok=True)

# Cho phép test local: đặt biến môi trường KAGGLE_INPUT trỏ tới thư mục giả lập.
KAGGLE_INPUT = Path(os.environ.get("KAGGLE_INPUT", "/kaggle/input"))

SEED = 42
BASE_MODEL = "Qwen/Qwen3-4B"
MAX_LEN = 1536          # như V1: đủ cho lời giải hình học, không cắt cụt
EPOCHS = 2
LR = 1e-4
BATCH = 1
GRAD_ACCUM = 8
SAVE_STEPS = 100
EVAL_STEPS = 100
TIME_LIMIT_MIN = 390    # Gioi han thoi gian train (phut) -> dung em de luu checkpoint truoc khi het quota
REPLAY_RATIO = 0.20     # trộn 20% dữ liệu V1 để chống quên
VAL_RATIO = 0.05
MIN_GEO_KEYWORDS = 2

SYSTEM_PROMPT = """Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.

Nguyên tắc:
1. Trình bày lời giải theo từng bước rõ ràng, dùng ký hiệu toán học chuẩn LaTeX.
   Mỗi bước quan trọng phải nêu lý do: định lý, tính chất hoặc phép biến đổi đã dùng.
2. Nếu có "Bài tham khảo", chỉ dùng khi thật sự liên quan. Không bê nguyên lời giải
   của bài khác nếu đề bài khác. Có thể học cách biến đổi và dạng đáp án từ bài
   cùng dạng, nhưng phải tự tính lại cho đề đang hỏi.
3. Không bịa dữ kiện. Nếu đề thiếu thông tin hoặc không thể giải chắc chắn, nói rõ
   điều đó và đưa hướng tiếp cận thay vì đoán bừa.
4. Đáp án cuối cùng phải đặt trong \\boxed{...}, chỉ một lần, ở cuối lời giải.
5. Trước khi đưa ra \\boxed{}, tự kiểm tra lại: thay đáp án vào đề/điều kiện,
   kiểm tra dấu và đơn vị. Nếu không khớp, sửa lại thay vì giữ đáp án cũ.
6. Nếu là trắc nghiệm, ghi rõ phương án chọn trong \\boxed{}.
7. Trả lời bằng tiếng Việt, trừ khi đề bài yêu cầu ngôn ngữ khác.
8. Với bài hình học, nêu rõ giả thiết, kết luận, các điểm phụ (nếu có) và lý do
   dựng điểm phụ. Không khẳng định điều chưa chứng minh.
9. Luôn bọc công thức trong dấu $: công thức sát dòng dùng $...$, công thức
   riêng một dòng dùng $$...$$. KHÔNG dùng (…) hoặc [...] làm delimiter công
   thức. Hệ phương trình hoặc công thức nhiều dòng: đặt cả khối trong $$...$$
   và dùng \\begin{aligned}...\\end{aligned}.
10. Một lời giải chỉ có đúng một \\boxed{...}, ở cuối. Không đặt \\boxed
    ở giữa lời giải."""

print("=" * 70)
print("CELL 1 - MOI TRUONG")
print("=" * 70)
print("Python      :", sys.version.split()[0])
print("Kaggle      :", IN_KAGGLE)
print("WORK        :", WORK.resolve())
print("KAGGLE_INPUT:", KAGGLE_INPUT)

try:
    import torch
    print("PyTorch     :", torch.__version__, "| CUDA build:", torch.version.cuda)
    print("CUDA avail  :", torch.cuda.is_available())
    if torch.cuda.is_available():
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            print(f"  GPU {i}: {p.name} | {p.total_memory/1024**3:.1f} GB | cc {p.major}.{p.minor}")
        print("  bf16 supported:", torch.cuda.is_bf16_supported())
    else:
        print("  CANH BAO: khong co GPU -> se rat cham.")
except ImportError:
    print("PyTorch     : CHUA CAI")

try:
    import psutil
    m = psutil.virtual_memory()
    print(f"RAM         : {m.total/1024**3:.1f} GB (con {m.available/1024**3:.1f} GB)")
except ImportError:
    pass

du = shutil.disk_usage(str(WORK))
print(f"Disk        : {du.total/1024**3:.1f} GB, con {du.free/1024**3:.1f} GB")
'''

CELL_DEPS = r'''# ===== Cell 2: thư viện (chỉ cài khi thiếu/cũ) =====
import importlib.metadata as im

REQUIRED = {
    "transformers": "4.51.0",
    "peft": "0.21.0",
    "datasets": "2.21.0",
    "accelerate": "0.34.0",
    "bitsandbytes": "0.44.0",
}

def _ver(pkg):
    try:
        return im.version(pkg)
    except im.PackageNotFoundError:
        return None

def _tuple(v):
    out = []
    for part in v.split(".")[:3]:
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num) if num else 0)
    return tuple(out)

missing = []
for pkg, minimum in REQUIRED.items():
    cur = _ver(pkg)
    if cur is None or _tuple(cur) < _tuple(minimum):
        missing.append(f"{pkg}>={minimum}")
        print(f"{pkg:14s} {str(cur):10s} -> can >= {minimum}")
    else:
        print(f"{pkg:14s} {cur:10s} OK")

if missing:
    print("\nDang cai:", missing)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U"] + missing, check=True)
    print("Da cai xong. Neu vua nang transformers, hay Restart & Run All.")
else:
    print("\nTat ca thu vien dat yeu cau.")

import torch, transformers, peft, datasets
print("torch", torch.__version__, "| transformers", transformers.__version__, "| peft", peft.__version__)
'''

CELL_FIND = r'''# ===== Cell 3: tìm dataset + adapter + replay trong /kaggle/input =====
print("=" * 70)
print("CELL 3 - TIM INPUT")
print("=" * 70)

if not KAGGLE_INPUT.exists():
    raise FileNotFoundError(f"Khong thay {KAGGLE_INPUT}. Tren Kaggle phai Add Data truoc.")

for p in sorted(KAGGLE_INPUT.iterdir()):
    n_files = sum(1 for f in p.rglob("*") if f.is_file()) if p.is_dir() else 0
    print(f"  {p.name:45s} {n_files} file")

# Dataset upload bang --dir-mode zip se nam trong .zip -> giai nen ra /kaggle/working.
EXTRACT = WORK / "input_unzipped"
zips = [z for z in KAGGLE_INPUT.rglob("*.zip")]
if zips:
    EXTRACT.mkdir(parents=True, exist_ok=True)
    for z in zips:
        target = EXTRACT / z.parent.relative_to(KAGGLE_INPUT)
        target.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(z) as zf:
            zf.extractall(target)
    print(f"\nDa giai nen {len(zips)} file zip -> {EXTRACT}")

SEARCH_ROOTS = [KAGGLE_INPUT, EXTRACT]

def find_dirs_with(pred):
    hits = []
    for root in SEARCH_ROOTS:
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if p.is_dir() and pred(p):
                hits.append(p)
    return hits

# 1) Dataset đã save_to_disk
hf_dirs = find_dirs_with(lambda d: (d / "dataset_dict.json").exists() or (d / "dataset_info.json").exists())
# 2) Dataset dạng parquet/jsonl
data_dirs = find_dirs_with(lambda d: any(f.suffix in {".parquet", ".jsonl"} for f in d.iterdir() if f.is_file()))
# 3) Adapter LoRA
adapter_dirs = find_dirs_with(lambda d: (d / "adapter_config.json").exists())

print("\nHF dataset dirs :", [str(p) for p in hf_dirs] or "khong co")
print("raw data dirs   :", [str(p) for p in data_dirs] or "khong co")
print("adapter dirs    :", [str(p) for p in adapter_dirs] or "khong co")

if not hf_dirs and not data_dirs:
    raise FileNotFoundError(
        "Khong tim thay dataset trong /kaggle/input. Add Data -> Viet-Geometry-VQA."
    )

if not adapter_dirs:
    raise FileNotFoundError(
        "KHONG TIM THAY ADAPTER V1 (adapter_config.json).\n"
        "Yeu cau: upload qwen3_4b_math_final len Kaggle Dataset roi Add Data.\n"
        "Khong duoc train lai tu base -> dung notebook tai day."
    )

def pick_adapter(dirs):
    for d in dirs:
        if (d / "adapter_model.safetensors").exists() or (d / "adapter_model.bin").exists():
            return d
    return dirs[0]

ADAPTER_V1 = pick_adapter(adapter_dirs)
print("\nADAPTER_V1 =", ADAPTER_V1)
print("  files:", sorted(f.name for f in ADAPTER_V1.iterdir() if f.is_file()))
'''

CELL_DATA = r'''# ===== Cell 4: load dataset -> SFT (lọc hình học, tách cặp Q/A) =====
from datasets import load_from_disk, load_dataset

print("=" * 70)
print("CELL 4 - DUNG DU LIEU SFT")
print("=" * 70)

ds = None
if hf_dirs:
    for cand in hf_dirs:
        try:
            ds = load_from_disk(str(cand))
            print("load_from_disk OK:", cand)
            break
        except Exception as exc:
            print("  that bai:", cand, "->", type(exc).__name__, exc)

if ds is None:
    files = []
    for d in data_dirs:
        files += [str(f) for f in d.iterdir() if f.suffix in {".parquet", ".jsonl"}]
    files = sorted(set(files))
    print("Fallback doc file:", files[:5], "... tong", len(files))
    fmt = "parquet" if any(f.endswith(".parquet") for f in files) else "json"
    ds = load_dataset(fmt, data_files=files)

if hasattr(ds, "keys"):
    split = "train" if "train" in ds else list(ds.keys())[0]
    print("Splits:", {k: len(ds[k]) for k in ds})
    raw = ds[split]
else:
    raw = ds

print("Columns:", raw.column_names)
print("Rows   :", len(raw))
assert "conversations" in raw.column_names, "Dataset thieu cot 'conversations'"
assert "description" in raw.column_names, "Dataset thieu cot 'description'"

first = raw[0]
print("\n--- Mau 0 (rut gon) ---")
for k, v in first.items():
    if k == "image":
        print(f"  image: <{type(v).__name__}>")
    else:
        print(f"  {k}: {str(v)[:220]}")
print("------------------------")

# Bo cot image khi duyet: khong giai ma anh -> nhanh hon nhieu.
slim = raw.select_columns([c for c in raw.column_names if c != "image"])

GEO_TERMS = [
    "tam giác", "đường tròn", "tứ giác", "hình vuông", "hình chữ nhật",
    "hình thang", "hình bình hành", "hình thoi", "góc", "vuông góc",
    "song song", "chứng minh", "nội tiếp", "đồng dạng", "trung tuyến",
    "đường cao", "tiếp tuyến", "diện tích", "chu vi", "bán kính",
    "đường kính", "hình học", "trung trực", "phân giác", "thể tích",
]
NEG_TERMS = ["không có hình học", "không có hình vẽ", "không liên quan hình học"]

def geo_score(text):
    t = (text or "").lower()
    if any(n in t for n in NEG_TERMS):
        return -1
    return sum(1 for k in GEO_TERMS if k in t)

kept_rows = 0
dropped_rows = 0
pairs = []
for row in slim:
    desc = (row.get("description") or "").strip()
    convs = row.get("conversations") or []
    if geo_score(desc) < MIN_GEO_KEYWORDS:
        dropped_rows += 1
        continue
    if not isinstance(convs, list) or len(convs) < 2:
        dropped_rows += 1
        continue

    local = []
    for i in range(0, len(convs) - 1, 2):
        q = (convs[i].get("content") or "").strip()
        a = (convs[i + 1].get("content") or "").strip()
        if convs[i].get("role") != "user" or convs[i + 1].get("role") != "assistant":
            continue
        if len(q) < 8 or len(a) < 20:
            continue
        local.append((q, a))
    if not local:
        dropped_rows += 1
        continue

    kept_rows += 1
    for q, a in local:
        pairs.append({
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Đề bài và hình vẽ được mô tả như sau:\n{desc}\n\nCâu hỏi: {q}"},
                {"role": "assistant", "content": a},
            ],
            "source": "viet-geometry-vqa",
        })

print(f"\nDong giu lai : {kept_rows}")
print(f"Dong loai bo: {dropped_rows}")
print(f"Cap Q/A tho  : {len(pairs)}")

seen = set()
unique = []
for p in pairs:
    key = (p["messages"][1]["content"], p["messages"][2]["content"])
    if key in seen:
        continue
    seen.add(key)
    unique.append(p)
print(f"Sau dedup    : {len(unique)} (bo {len(pairs) - len(unique)})")

if len(unique) < 100:
    raise RuntimeError(f"Chi con {len(unique)} mau hinh hoc - kiem tra lai bo loc.")

GEO_PATH = OUT / "data" / "geometry_sft.jsonl"
with GEO_PATH.open("w", encoding="utf-8") as f:
    for p in unique:
        f.write(json.dumps(p, ensure_ascii=False) + "\n")
print("Da ghi:", GEO_PATH)

GEO_SAMPLES = unique
'''

CELL_SPLIT = r'''# ===== Cell 5: trộn replay V1 + chia train/val =====
print("=" * 70)
print("CELL 5 - REPLAY + SPLIT")
print("=" * 70)

def find_v1_train():
    """Tìm file SFT V1 (jsonl có khóa 'messages') trong /kaggle/input."""
    cands = []
    for f in KAGGLE_INPUT.rglob("*.jsonl"):
        if "train" not in f.name.lower():
            continue
        try:
            with f.open(encoding="utf-8") as fh:
                first = json.loads(fh.readline())
        except Exception:
            continue
        if isinstance(first, dict) and isinstance(first.get("messages"), list):
            cands.append((f.stat().st_size, f))
    if not cands:
        return None
    return max(cands)[1]

replay = []
v1_path = find_v1_train()
if v1_path is None:
    print("KHONG thay train.jsonl cua V1 -> train chi tren hinh hoc (de quen kien thuc cu).")
else:
    with v1_path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            msgs = obj.get("messages") or []
            if len(msgs) >= 2 and msgs[-1].get("role") == "assistant":
                replay.append({"messages": msgs, "source": "replay_v1"})
    print(f"Replay V1: {v1_path} -> {len(replay)} mau")

n_replay = min(len(replay), int(len(GEO_SAMPLES) * REPLAY_RATIO))
rng = random.Random(SEED)
if n_replay > 0:
    replay = rng.sample(replay, n_replay)
else:
    replay = []
print(f"Dung {n_replay} mau replay ({REPLAY_RATIO:.0%} cua {len(GEO_SAMPLES)} mau hinh hoc)")

all_rows = GEO_SAMPLES + replay
rng.shuffle(all_rows)
n_val = max(50, int(len(all_rows) * VAL_RATIO))
val_rows = all_rows[:n_val]
train_rows = all_rows[n_val:]

print(f"Tong   : {len(all_rows)}")
print(f"Train  : {len(train_rows)}")
print(f"Val    : {len(val_rows)}")

for name, rows in (("train", train_rows), ("val", val_rows)):
    path = OUT / "data" / f"{name}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("Da ghi:", path)

TRAIN_ROWS, VAL_ROWS = train_rows, val_rows
'''

CELL_MODEL = r'''# ===== Cell 6: nạp base 4-bit + adapter V1 (train tiếp, không merge) =====
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from peft import PeftModel, prepare_model_for_kbit_training

print("=" * 70)
print("CELL 6 - NAP MODEL + ADAPTER V1")
print("=" * 70)

assert torch.cuda.is_available(), "Can GPU. Settings -> Accelerator -> GPU T4 x2."

# T4 (cc 7.5) khong co bf16 native -> dung fp16 cho nhanh va on dinh.
USE_BF16 = torch.cuda.is_bf16_supported() and torch.cuda.get_device_capability(0)[0] >= 8
COMPUTE_DTYPE = torch.bfloat16 if USE_BF16 else torch.float16
print("compute dtype:", COMPUTE_DTYPE, "| bf16:", USE_BF16)

bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=COMPUTE_DTYPE,
    bnb_4bit_use_double_quant=True,
)

# Luu y: KHONG load tokenizer tu thu muc adapter - tokenizer_config.json cua V1
# co "extra_special_tokens" dang list, transformers >= 4.57 se bao loi.
tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, trust_remote_code=True)
_jinja = ADAPTER_V1 / "chat_template.jinja"
if _jinja.exists():
    tokenizer.chat_template = _jinja.read_text(encoding="utf-8")
    print("chat_template: lay tu adapter V1 (giong luc train V1)")
else:
    print("chat_template: dung mac dinh cua base")
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"

print("Dang nap base 4-bit:", BASE_MODEL)
model = AutoModelForCausalLM.from_pretrained(
    BASE_MODEL,
    quantization_config=bnb_config,
    device_map={"": 0},
    trust_remote_code=True,
)
model.config.use_cache = False

model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)

print("Dang nap adapter V1:", ADAPTER_V1)
model = PeftModel.from_pretrained(model, str(ADAPTER_V1), is_trainable=True)

trainable = [(n, p.numel()) for n, p in model.named_parameters() if p.requires_grad]
n_train = sum(n for _, n in trainable)
print(f"Tham so trainable: {n_train:,} ({len(trainable)} tensor)")
assert n_train > 0, "Khong co tham so trainable -> adapter khong nap dung."
names = sorted({n.split(".")[-3] if "lora" in n else n for n, _ in trainable})
print("Vi du ten tham so:", names[:5])

cfg = model.peft_config["default"]
print("LoRA config:", {"r": cfg.r, "alpha": cfg.lora_alpha, "dropout": cfg.lora_dropout,
                       "targets": list(cfg.target_modules)})

MODEL, TOKENIZER = model, tokenizer

def apply_template(messages, tokenize=False, add_generation_prompt=False, **kw):
    """Chat template TAT thinking (giong luc inference o backend)."""
    kw.setdefault("enable_thinking", False)
    try:
        return TOKENIZER.apply_chat_template(
            messages, tokenize=tokenize,
            add_generation_prompt=add_generation_prompt, **kw
        )
    except TypeError:
        kw.pop("enable_thinking", None)
        return TOKENIZER.apply_chat_template(
            messages, tokenize=tokenize,
            add_generation_prompt=add_generation_prompt, **kw
        )

print("Template assistant bat dau bang:",
      repr(apply_template([{"role": "user", "content": "x"}],
                          add_generation_prompt=True)[-60:]))
'''

CELL_TOKENIZE = r'''# ===== Cell 7: tokenize + mask prompt + bỏ mẫu quá dài =====
from datasets import Dataset

print("=" * 70)
print("CELL 7 - TOKENIZE")
print("=" * 70)

def tokenize_example(example, tok, mask_prompt=True):
    """Giống V1: tokenize cả hội thoại, mask phần đề (chỉ học câu trả lời)."""
    messages = example["messages"]
    text = apply_template(messages, add_generation_prompt=False)
    encoded = tok(text, truncation=False, padding=False)
    input_ids = encoded["input_ids"]
    labels = list(input_ids)

    if mask_prompt and len(messages) >= 2:
        prompt_text = apply_template(messages[:-1], add_generation_prompt=True)
        prompt_ids = tok(prompt_text, add_special_tokens=False)["input_ids"]
        if input_ids[: len(prompt_ids)] == prompt_ids:
            for i in range(min(len(prompt_ids), len(labels))):
                labels[i] = -100
        else:
            print("CANH BAO: chat template khong khop tien to -> khong mask prompt.")

    return {"input_ids": input_ids, "labels": labels}

def build(split_name, rows):
    ds = Dataset.from_list(rows).map(
        lambda ex: tokenize_example(ex, TOKENIZER),
        remove_columns=["messages", "source"],
        desc=f"Tokenize {split_name}",
    )
    ds = ds.map(lambda ex: {"length": len(ex["input_ids"])}, desc="Do dai")
    lengths = sorted(ds["length"])
    p50 = lengths[len(lengths) // 2]
    p95 = lengths[int(len(lengths) * 0.95)]
    print(f"{split_name}: n={len(ds)} | tokens p50={p50} p95={p95} max={lengths[-1]}")
    kept = ds.filter(lambda ex: ex["length"] <= MAX_LEN)
    print(f"{split_name}: bo {len(ds) - len(kept)} mau > {MAX_LEN} token, con {len(kept)}")
    return kept.remove_columns(["length"])

train_ds = build("train", TRAIN_ROWS)
val_ds = build("val", VAL_ROWS)

# Gioi han val de eval_loss khong lam cham training (van luu file val day du).
if len(val_ds) > 300:
    val_ds = val_ds.select(range(300))
    print(f"val_ds rut gon con {len(val_ds)} mau de eval nhanh")

if len(train_ds) == 0:
    raise RuntimeError("Khong con mau train nao sau khi loc do dai.")

n_masked = 0
for ex in train_ds.select(range(min(5, len(train_ds)))):
    if any(l == -100 for l in ex["labels"]):
        n_masked += 1
print(f"Mask prompt hoat dong: {n_masked}/5 mau dau co nhan -100")
assert n_masked > 0, "Mask prompt khong chay -> kiem tra lai tokenizer/template."
'''


# --- PART 3 ---

CELL_TRAIN = r'''# ===== Cell 8: QLoRA training (tự resume) =====
import csv
import time
import math
import json
from transformers import Trainer, TrainingArguments, DataCollatorForSeq2Seq, TrainerCallback

print("=" * 70, flush=True)
print("CELL 8 - TRAINING", flush=True)
print("=" * 70, flush=True)

CKPT_DIR = OUT / "checkpoints"

total_steps = math.ceil(len(train_ds) / (BATCH * GRAD_ACCUM)) * EPOCHS
warmup_steps = max(1, int(total_steps * 0.03))

args_kwargs = dict(
    output_dir=str(CKPT_DIR),
    num_train_epochs=EPOCHS,
    per_device_train_batch_size=BATCH,
    per_device_eval_batch_size=1,
    gradient_accumulation_steps=GRAD_ACCUM,
    learning_rate=LR,
    warmup_steps=warmup_steps,
    lr_scheduler_type="cosine",
    logging_steps=10,
    save_steps=SAVE_STEPS,
    save_total_limit=3,
    eval_steps=EVAL_STEPS,
    fp16=not USE_BF16,
    bf16=USE_BF16,
    gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},  # Tránh deadlock/lỗi graph với QLoRA
    optim="paged_adamw_8bit",
    max_grad_norm=0.3,
    report_to=[],                                            # Đã sửa lỗi dù dấu phẩy
    remove_unused_columns=False,
    dataloader_pin_memory=True,
    dataloader_num_workers=0,                                # Tránh fork deadlock trên Kaggle
    disable_tqdm=False,
    seed=SEED,
)

try:
    training_args = TrainingArguments(eval_strategy="no", **args_kwargs)
except TypeError:
    training_args = TrainingArguments(evaluation_strategy="no", **args_kwargs)

try:
    collator = DataCollatorForSeq2Seq(
        TOKENIZER, padding=True, pad_to_multiple_of=8, label_pad_token_id=-100
    )
except TypeError:
    collator = DataCollatorForSeq2Seq(
        processing_class=TOKENIZER, padding=True,
        pad_to_multiple_of=8, label_pad_token_id=-100
    )

# Callback ép in log ngay lập tức để theo dõi khi Commit trên Kaggle
class FlushLogCallback(TrainerCallback):
    def on_log(self, args, state, control, logs=None, **kwargs):
        if logs:
            print(f"[Step {state.global_step}/{state.max_steps}] {logs}", flush=True)

# Callback dung train truoc khi het thoi gian -> kernel ket thuc em, luu checkpoint
class TimeLimitCallback(TrainerCallback):
    def __init__(self, limit_minutes):
        self.limit_seconds = float(limit_minutes) * 60.0
        self.t0 = None
    def on_train_begin(self, args, state, control, **kwargs):
        self.t0 = time.time()
    def on_step_end(self, args, state, control, **kwargs):
        if self.t0 is not None and (time.time() - self.t0) > self.limit_seconds:
            print(f"[TimeLimit] {time.time() - self.t0:.0f}s > {self.limit_seconds:.0f}s -> dung train em", flush=True)
            control.should_training_stop = True

trainer = Trainer(
    model=MODEL,
    args=training_args,
    train_dataset=train_ds,
    eval_dataset=val_ds,
    data_collator=collator,
    callbacks=[FlushLogCallback(), TimeLimitCallback(TIME_LIMIT_MIN)],
)

print(f"Train {len(train_ds)} mau | {total_steps} buoc toi uu | {EPOCHS} epoch", flush=True)
print(f"lr={LR} batch={BATCH} grad_accum={GRAD_ACCUM} max_len={MAX_LEN}", flush=True)

import shutil
import glob as _glob
from pathlib import Path

def _read_global_step(ts_path):
    try:
        with open(ts_path, "r", encoding="utf-8") as f:
            return int(json.load(f).get("global_step", 0) or 0)
    except Exception:
        return 0

# Do checkpoint trong /kaggle/input thay vi doan duong dan co dinh (loi v6/v7).
_ckpt_dirs = {}
for _ts in _glob.glob(str(KAGGLE_INPUT / "**" / "trainer_state.json"), recursive=True):
    _d = Path(_ts).parent
    if "checkpoint-" not in _d.name and "mathmind-checkpoint" not in str(_d):
        continue
    _ckpt_dirs[str(_d)] = _read_global_step(_ts)

print("Cac checkpoint tim thay trong /kaggle/input:", flush=True)
for _d, _s in sorted(_ckpt_dirs.items(), key=lambda kv: kv[1]):
    print(f"  step={_s}  {_d}", flush=True)

if not _ckpt_dirs:
    raise FileNotFoundError(
        "KHONG tim thay checkpoint nao (trainer_state.json) trong /kaggle/input. "
        "Dung lai de tranh train tu base."
    )

_src_dir, _src_step = max(_ckpt_dirs.items(), key=lambda kv: kv[1])
CKPT_SRC = Path(_src_dir)
CKPT_DST = CKPT_DIR / f"checkpoint-{_src_step}"
shutil.copytree(CKPT_SRC, CKPT_DST, dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("checkpoint-*"))
print(f"Da copy checkpoint-{_src_step}: {CKPT_SRC} -> {CKPT_DST}", flush=True)

existing = []
if CKPT_DIR.exists():
    for p in CKPT_DIR.iterdir():
        if p.is_dir() and p.name.startswith("checkpoint-"):
            try:
                existing.append((int(p.name.split("-")[-1]), p))
            except ValueError:
                pass
existing.sort()
resume_from = str(existing[-1][1]) if existing else None
if resume_from is None:
    raise RuntimeError("KHONG co checkpoint de resume — dung de tranh train tu base.")
print("Resume tu:", resume_from, flush=True)

t0 = time.time()
train_result = trainer.train(resume_from_checkpoint=resume_from)
elapsed = time.time() - t0
print(f"Train xong sau {elapsed/60:.1f} phut | loss={train_result.training_loss:.4f}", flush=True)

log_path = OUT / "logs" / "training_log.csv"
history = trainer.state.log_history
keys = []
for row in history:
    for k in row:
        if k not in keys:
            keys.append(k)
with log_path.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=keys)
    w.writeheader()
    w.writerows(history)
print("Da ghi:", log_path, flush=True)

if os.environ.get("V2_EVAL_FINAL", "0") == "1":
    val_metrics = trainer.evaluate()
else:
    val_metrics = {"eval_loss": float("nan")}
print("Val:", val_metrics, flush=True)

report = {
    "base_model": BASE_MODEL,
    "adapter_v1": str(ADAPTER_V1),
    "dataset": "Viet-Geometry-VQA",
    "train_rows": len(train_ds),
    "val_rows": len(val_ds),
    "epochs": EPOCHS,
    "learning_rate": LR,
    "batch_size": BATCH,
    "grad_accum": GRAD_ACCUM,
    "max_len": MAX_LEN,
    "lora_r": int(cfg.r),
    "lora_alpha": int(cfg.lora_alpha),
    "train_loss": float(train_result.training_loss),
    "val_loss": float(val_metrics.get("eval_loss", float("nan"))),
    "global_step": int(train_result.global_step),
    "minutes": round(elapsed / 60, 2),
    "compute_dtype": str(COMPUTE_DTYPE),
    "replay_rows": len(replay),
}
with (OUT / "logs" / "training_report.json").open("w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)
print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
'''

CELL_SAVE = r'''# ===== Cell 9: lưu adapter + sinh thử =====
print("=" * 70)
print("CELL 9 - LUU ADAPTER + SINH THU")
print("=" * 70)

FINAL = OUT / "final_adapter"
FINAL.mkdir(parents=True, exist_ok=True)
MODEL.save_pretrained(str(FINAL))
TOKENIZER.save_pretrained(str(FINAL))
size_mb = sum(f.stat().st_size for f in FINAL.iterdir() if f.is_file()) / 1024**2
print(f"Da luu {FINAL} ({size_mb:.1f} MB)")
print("Files:", sorted(f.name for f in FINAL.iterdir() if f.is_file()))

QUESTIONS = [
    "Cho tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính độ dài BC và diện tích tam giác ABC.",
    "Cho đường tròn (O; 5 cm) và dây AB = 8 cm. Tính khoảng cách từ O đến AB.",
    "Cho tam giác ABC cân tại A, AB = AC = 13 cm, BC = 10 cm. Tính độ dài đường cao AH.",
    "Cho hình thang ABCD (AB // CD) có AB = 6, CD = 10, chiều cao 4. Tính diện tích hình thang.",
    "Cho tam giác ABC có góc A = 60 độ, AB = 5, AC = 8. Tính độ dài cạnh BC.",
]

MODEL.eval()
predictions = []
for q in QUESTIONS:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": q},
    ]
    text = apply_template(messages, add_generation_prompt=True)
    inputs = TOKENIZER(text, return_tensors="pt").to("cuda")
    with torch.no_grad():
        out = MODEL.generate(
            **inputs, max_new_tokens=320, do_sample=False,
            pad_token_id=TOKENIZER.pad_token_id,
        )
    answer = TOKENIZER.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    predictions.append({"question": q, "answer": answer})
    print("\nQ:", q)
    print("A:", answer[:400].replace("\n", " "))
    print("-" * 60)

with (OUT / "eval" / "sample_predictions.json").open("w", encoding="utf-8") as f:
    json.dump(predictions, f, ensure_ascii=False, indent=2)
print("\nDa ghi:", OUT / "eval" / "sample_predictions.json")
'''

CELL_FINAL = r'''# ===== Cell 10: báo cáo cuối + đóng gói =====
print("=" * 70)
print("CELL 10 - BAO CAO CUOI")
print("=" * 70)

expected = {
    "final_adapter/adapter_config.json": "cau hinh adapter",
    "final_adapter/adapter_model.safetensors": "trong so adapter",
    "final_adapter/tokenizer.json": "tokenizer",
    "data/train.jsonl": "du lieu train",
    "data/val.jsonl": "du lieu val",
    "logs/training_log.csv": "log train",
    "logs/training_report.json": "bao cao train",
    "eval/sample_predictions.json": "sinh thu",
}

ok = True
for rel, desc in expected.items():
    p = OUT / rel
    if p.exists():
        print(f"  OK      {desc:18s} {rel} ({p.stat().st_size/1024**2:.2f} MB)")
    else:
        print(f"  THIEU   {desc:18s} {rel}")
        ok = False

ckpts = []
if (OUT / "checkpoints").exists():
    for p in (OUT / "checkpoints").iterdir():
        if p.is_dir() and p.name.startswith("checkpoint-"):
            ckpts.append(p.name)
ckpts.sort(key=lambda s: int(s.split("-")[-1]))
print("\nCheckpoints:", ckpts[-5:] if ckpts else "khong co")

zip_path = WORK / "MathMind-AI-V2-output.zip"
if zip_path.exists():
    zip_path.unlink()
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
    for p in OUT.rglob("*"):
        if p.is_file():
            zf.write(p, p.relative_to(WORK))
print(f"\nDa dong goi: {zip_path} ({zip_path.stat().st_size/1024**2:.1f} MB)")

report_path = OUT / "logs" / "training_report.json"
if report_path.exists():
    rep = json.loads(report_path.read_text(encoding="utf-8"))
    print("\n--- TOM TAT ---")
    for k in ("train_rows", "val_rows", "epochs", "global_step", "train_loss",
              "val_loss", "minutes", "replay_rows"):
        if k in rep:
            print(f"  {k:12s}: {rep[k]}")

print("\n" + "=" * 70)
print("TRANG THAI:", "THANH CONG" if ok else "THIEU FILE - xem log phia tren")
print("Thu muc   :", OUT)
print("Zip       :", zip_path)
print("=" * 70)
'''


def _src(text):
    lines = text.splitlines(keepends=True)
    return [ln for ln in lines] if lines else [""]


def code_cell(cid, text):
    return {
        "cell_type": "code",
        "id": cid,
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": _src(text),
    }


def md_cell(cid, text):
    return {"cell_type": "markdown", "id": cid, "metadata": {}, "source": _src(text)}


cells = [
    md_cell("intro", MD_INTRO),
    code_cell("env", CELL_ENV),
    code_cell("deps", CELL_DEPS),
    code_cell("find", CELL_FIND),
    md_cell("md-data", MD_DATA),
    code_cell("data", CELL_DATA),
    code_cell("split", CELL_SPLIT),
    md_cell("md-model", MD_MODEL),
    code_cell("model", CELL_MODEL),
    code_cell("tokenize", CELL_TOKENIZE),
    md_cell("md-train", MD_TRAIN),
    code_cell("train", CELL_TRAIN),
    md_cell("md-final", MD_FINAL),
    code_cell("save", CELL_SAVE),
    code_cell("final", CELL_FINAL),
]

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

OUT_PATH.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"Da ghi {OUT_PATH} ({len(cells)} cells, "
      f"{sum(1 for c in cells if c['cell_type'] == 'code')} code)")

