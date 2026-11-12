"""Tải base model GGUF từ HuggingFace về models/qwen3-4b-gguf/.

Dùng snapshot_download/hf_hub_download của huggingface_hub (đã có trong venv),
tự resume khi mạng đứt.
"""

import sys
import time
from pathlib import Path

from huggingface_hub import hf_hub_download

REPO = "Qwen/Qwen3-4B-GGUF"
FILE = "Qwen3-4B-Q4_K_M.gguf"
DEST = Path(r"D:\MathMind-AI\models\qwen3-4b-gguf")

DEST.mkdir(parents=True, exist_ok=True)
target = DEST / FILE
if target.is_file():
    print(f"Đã có {target} rồi, bỏ qua tải.")
    raise SystemExit(0)

print(f"Tải {REPO}/{FILE} -> {target} (khoảng 2.5GB)", flush=True)
started = time.perf_counter()
hf_hub_download(repo_id=REPO, filename=FILE, local_dir=str(DEST))
print(f"Thời gian tải: {time.perf_counter() - started:.0f}s")
if not target.is_file():
    print("Tải xong nhưng không thấy file đích!", file=sys.stderr)
    raise SystemExit(1)
print("OK")
