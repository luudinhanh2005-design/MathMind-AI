"""Gộp adapter LoRA vào base Qwen3-4B (fp16, CPU) và lưu sang thư mục đích.

Chạy trên CPU, ~30s nạp base + ~21s merge (máy đo với Xeon E5-2670 v2).
Không cần VRAM.
"""

import argparse
import time
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(r"D:\MathMind-AI")

parser = argparse.ArgumentParser()
parser.add_argument("--base", type=Path, default=ROOT / "models" / "qwen3-4b")
parser.add_argument("--adapter", type=Path, default=ROOT / "models" / "qwen3_4b_math_final")
parser.add_argument("--out", type=Path, default=ROOT / "models" / "qwen3-4b-merged")
args = parser.parse_args()

started = time.perf_counter()
print(f"nạp base fp16 từ {args.base} (CPU)...", flush=True)
model = AutoModelForCausalLM.from_pretrained(
    str(args.base), torch_dtype=torch.float16, low_cpu_mem_usage=True
)
print(f"base xong {time.perf_counter() - started:.1f}s", flush=True)

started = time.perf_counter()
model = PeftModel.from_pretrained(model, str(args.adapter))
print("gộp adapter...", flush=True)
model = model.merge_and_unload()
print(f"merge xong {time.perf_counter() - started:.1f}s", flush=True)

print(f"lưu sang {args.out} ...", flush=True)
model.save_pretrained(str(args.out), safe_serialization=True)
tokenizer = AutoTokenizer.from_pretrained(str(args.base))
tokenizer.save_pretrained(str(args.out))
print("DONE", flush=True)
