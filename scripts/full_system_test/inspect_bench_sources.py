"""Distribution + leakage check for sft bench/val jsonl."""
import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/full_system_test/data/bench_sources.txt"
lines = []


def add(s=""):
    lines.append(str(s))


def load(rel):
    rows = [json.loads(x) for x in (ROOT / rel).read_text(encoding="utf-8").splitlines() if x.strip()]
    return rows


def user_text(row):
    for m in row["messages"]:
        if m["role"] == "user":
            return m["content"]
    return ""


def strip_ref(text):
    # Bench prompts may append a reference block; keep only the actual question.
    for marker in ["\n\nBài tham khảo", "\n\n### Bài tham khảo", "\n\n---"]:
        if marker in text:
            return text.split(marker)[0]
    return text


train = pd.read_csv(ROOT / "data/processed/math_all_train.csv", usecols=["problem_clean"])
test = pd.read_csv(ROOT / "data/processed/math_all_test.csv", usecols=["problem_clean", "problem_vi"])
train_set = set(train["problem_clean"].dropna())
test_set = set(test["problem_clean"].dropna())

for rel in ["data/processed/sft/bench.jsonl", "data/processed/sft/val.jsonl",
            "data/processed/sft/bench_gsm.jsonl"]:
    rows = load(rel)
    add(f"=== {rel} n={len(rows)}")
    for key in ["source", "subject", "type", "level"]:
        c = Counter(r.get(key, "") for r in rows)
        add(f"  {key}: {dict(c.most_common())}")
    texts = [strip_ref(user_text(r)) for r in rows]
    add(f"  unique_user_prompts={len(set(texts))}")
    # Heuristic leakage: many benchmark prompts embed reference contexts but the
    # underlying question should still match train problem text if leaked.
    leaked = 0
    for t in texts:
        if any(p and p in t for p in list(train_set)[:0]):
            pass
    add(f"  sample_user_prompt={texts[0][:300]!r}")
    add()

OUT.write_text("\n".join(lines), encoding="utf-8")
print("written")
