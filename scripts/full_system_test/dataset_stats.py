import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "full_system_test" / "data" / "dataset_stats.json"

stats = {}
for rel in ["data/processed/math_all_test.csv", "data/processed/math_all_train.csv"]:
    df = pd.read_csv(ROOT / rel)
    stats[rel] = {
        "rows": len(df),
        "subjects": df["subject"].value_counts().to_dict(),
        "types": df["type"].value_counts().to_dict(),
        "levels": df["level"].value_counts().to_dict(),
        "with_reference": int(df["reference_answer"].notna().sum()),
        "unique_problems": int(df["problem_clean"].nunique()),
    }

# overlap train/test
train = pd.read_csv(ROOT / "data/processed/math_all_train.csv", usecols=["problem_clean"])
test = pd.read_csv(ROOT / "data/processed/math_all_test.csv", usecols=["problem_clean"])
overlap = set(train["problem_clean"].dropna()) & set(test["problem_clean"].dropna())
stats["train_test_problem_overlap"] = len(overlap)

p = ROOT / "data/raw/vi_gsm8k/vi_test.json"
if p.exists():
    data = json.loads(p.read_text(encoding="utf-8"))
    stats["vi_gsm8k_test"] = {"rows": len(data)}

OUT.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(stats, indent=2, ensure_ascii=False)[:3000])
