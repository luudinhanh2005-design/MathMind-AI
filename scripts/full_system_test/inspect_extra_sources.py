"""Inspect candidate held-out sources for the 500-question benchmark."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/full_system_test/data/extra_sources.txt"
lines = []


def add(*parts):
    lines.append(" ".join(str(p) for p in parts))


for rel in [
    "data/evaluation/baseline_hard.csv",
    "data/evaluation/baseline_mix100.csv",
    "data/evaluation/baseline_geometry.csv",
    "data/processed/algebra_test.csv",
]:
    p = ROOT / rel
    df = pd.read_csv(p)
    add(f"=== {rel} rows={len(df)} cols={list(df.columns)}")
    add(df.head(2).to_string(max_colwidth=160))
    add("")

for rel in ["data/processed/sft/val.jsonl", "data/processed/sft/bench.jsonl",
            "data/processed/sft/bench_gsm.jsonl"]:
    p = ROOT / rel
    rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    add(f"=== {rel} rows={len(rows)} keys={list(rows[0].keys()) if rows else []}")
    if rows:
        add(json.dumps(rows[0], ensure_ascii=False)[:800])
    add("")

p = ROOT / "data/raw/vi_gsm8k/vi_test.json"
data = json.loads(p.read_text(encoding="utf-8"))
add(f"=== vi_gsm8k/vi_test.json rows={len(data)} keys={list(data[0].keys()) if data else []}")
if data:
    add(json.dumps(data[0], ensure_ascii=False)[:600])

OUT.write_text("\n".join(lines), encoding="utf-8")
print("written", OUT)
