import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "full_system_test" / "data" / "dataset_inspection.txt"
lines = []
for rel in [
    "data/processed/math_all_test.csv",
    "data/processed/math_all_train.csv",
    "data/processed/algebra_test.csv",
    "data/evaluation/baseline_geometry.csv",
    "data/evaluation/rag_eval_hard.csv",
    "data/evaluation/baseline_mix100.csv",
]:
    path = ROOT / rel
    if not path.exists():
        lines.append(f"MISSING {rel}")
        continue
    try:
        df = pd.read_csv(path, nrows=5000)
    except Exception as exc:
        lines.append(f"ERROR {rel}: {exc}")
        continue
    lines.append(f"=== {rel} ===")
    lines.append(f"rows(sample)={len(df)} columns={list(df.columns)}")
    lines.append(df.head(3).to_string(max_colwidth=120))
    lines.append("")

# vi gsm8k
p = ROOT / "data/raw/vi_gsm8k/vi_test.json"
if p.exists():
    data = json.loads(p.read_text(encoding="utf-8"))
    lines.append("=== vi_gsm8k/vi_test.json ===")
    lines.append(f"type={type(data)} len={len(data)}")
    sample = data[:2] if isinstance(data, list) else data
    lines.append(json.dumps(sample, ensure_ascii=False)[:1200])
    lines.append("")

# sft bench
p = ROOT / "data/processed/sft/bench.jsonl"
if p.exists():
    lines.append("=== sft/bench.jsonl ===")
    with p.open(encoding="utf-8") as fh:
        for i in range(2):
            lines.append(fh.readline()[:1000])
    lines.append("")

OUT.write_text("\n".join(lines), encoding="utf-8")
print("written", OUT)
