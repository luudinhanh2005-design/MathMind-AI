"""Build a held-out 500-question benchmark from MATH test split (plus GSM8K test)."""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "full_system_test" / "data"
OUT.mkdir(parents=True, exist_ok=True)

test = pd.read_csv(ROOT / "data/processed/math_all_test.csv")
train = pd.read_csv(ROOT / "data/processed/math_all_train.csv", usecols=["problem_clean"])
train_set = set(train["problem_clean"].dropna())
test = test[~test["problem_clean"].isin(train_set)].drop_duplicates("problem_clean")
test = test[test["reference_answer"].notna() & test["problem_vi"].notna()].copy()

CALC = re.compile(
    r"derivative|integral|limit|rate of change|tangent line|asymptote|"
    r"continuity|continuous|instantaneous|slope of the tangent|antiderivative",
    re.I,
)
test["is_calc"] = test["problem"].fillna("").str.contains(CALC)

# Deterministic order, keep level diversity by sampling round-robin per level.
def pick(pool: pd.DataFrame, n: int, used: set) -> pd.DataFrame:
    pool = pool[~pool.index.isin(used)]
    if len(pool) <= n:
        chosen = pool
    else:
        levels = sorted(pool["level"].unique())
        per = max(1, n // len(levels))
        parts = []
        for lv in levels:
            sub = pool[pool["level"] == lv]
            parts.append(sub.head(per))
        chosen = pd.concat(parts)
        if len(chosen) < n:
            rest = pool.drop(index=chosen.index)
            chosen = pd.concat([chosen, rest.head(n - len(chosen))])
        chosen = chosen.head(n)
    used.update(chosen.index)
    return chosen

used: set = set()
frames = []

def add(name: str, pool: pd.DataFrame, n: int):
    chosen = pick(pool, n, used)
    if len(chosen):
        part = chosen.copy()
        part["group"] = name
        frames.append(part)

# Advanced: Level 5 mixed subjects
add("advanced_multistep", test[(test["level"] == "Level 5") &
    test["subject"].isin(["intermediate_algebra", "geometry", "precalculus", "algebra"])], 30)
# Calculus-like from precalculus
add("calculus", test[(test["subject"] == "precalculus") & test["is_calc"]], 60)
# Remaining precalculus (graphs/functions)
add("precalculus_graph", test[test["subject"] == "precalculus"], 55)
add("geometry", test[test["subject"] == "geometry"], 110)
add("algebra", test[test["subject"] == "algebra"], 90)
add("probability", test[test["subject"] == "counting_and_probability"], 55)
add("number_theory", test[test["subject"] == "number_theory"], 55)
add("prealgebra", test[test["subject"] == "prealgebra"], 45)

bench = pd.concat(frames).reset_index(drop=True)
bench["bench_id"] = [f"B{i+1:03d}" for i in range(len(bench))]
bench["source"] = "MATH test split (held-out), Vietnamese translation field problem_vi"
cols = ["bench_id", "group", "subject", "level", "problem_vi", "problem",
        "reference_answer", "solution_vi", "source"]
bench[cols].to_csv(OUT / "benchmark_500.csv", index=False, encoding="utf-8")

summary = {
    "requested_total": 500,
    "actual_total": int(len(bench)),
    "by_group": bench["group"].value_counts().to_dict(),
    "by_subject": bench["subject"].value_counts().to_dict(),
    "by_level": bench["level"].value_counts().to_dict(),
    "source": "data/processed/math_all_test.csv (test split); train overlap removed",
    "dedup": "problem_clean unique; exact train overlap removed",
    "notes": [
        "MATH test split has no dedicated calculus subject; 'calculus' group is "
        "precalculus questions containing derivative/integral/limit/asymptote keywords.",
        "Vietnamese text comes from the dataset's problem_vi translation field.",
    ],
}
(OUT / "benchmark_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=2, ensure_ascii=False))
