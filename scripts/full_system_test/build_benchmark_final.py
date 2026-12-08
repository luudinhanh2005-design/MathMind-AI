"""Build the final 500-question held-out benchmark.

Sources:
- MATH test split (data/processed/math_all_test.csv), exact train overlap removed.
- 60 generated calculus questions whose references were computed and re-checked
  with SymPy (data/../calculus_generated.csv produced by generate_calculus.py).

Target distribution (500):
  algebra 90, geometry 110, calculus 60, probability 55, number_theory 55,
  prealgebra 45, precalculus_graph 55, advanced_multistep 30.
"""
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "full_system_test" / "data"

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

used: set = set()
frames = []


def pick(pool: pd.DataFrame, n: int) -> pd.DataFrame:
    pool = pool[~pool.index.isin(used)]
    if len(pool) <= n:
        chosen = pool
    else:
        levels = sorted(pool["level"].unique())
        per = max(1, n // len(levels))
        parts = []
        for lv in levels:
            parts.append(pool[pool["level"] == lv].head(per))
        chosen = pd.concat(parts)
        if len(chosen) < n:
            rest = pool.drop(index=chosen.index)
            chosen = pd.concat([chosen, rest.head(n - len(chosen))])
        chosen = chosen.head(n)
    used.update(chosen.index)
    return chosen


def add(name: str, pool: pd.DataFrame, n: int):
    chosen = pick(pool, n)
    if len(chosen) < n:
        raise SystemExit(f"not enough rows for {name}: {len(chosen)} < {n}")
    part = chosen.copy()
    part["group"] = name
    frames.append(part)


add("advanced_multistep", test[(test["level"] == "Level 5") & test["subject"].isin(
    ["intermediate_algebra", "geometry", "precalculus", "algebra"])], 30)
add("algebra", test[test["subject"] == "algebra"], 90)
add("geometry", test[test["subject"] == "geometry"], 110)
add("probability", test[test["subject"] == "counting_and_probability"], 55)
add("number_theory", test[test["subject"] == "number_theory"], 55)
add("prealgebra", test[test["subject"] == "prealgebra"], 45)
add("precalculus_graph", test[test["subject"] == "precalculus"], 55)

math_rows = pd.concat(frames).reset_index(drop=True)
math_rows["bench_id"] = [f"M{i+1:03d}" for i in range(len(math_rows))]
math_rows["source"] = "MATH test split (held-out), problem_vi translation"
math_rows["verification_method"] = "dataset reference_answer"

difficulty_map = {"Level 1": "Easy", "Level 2": "Easy", "Level 3": "Medium",
                  "Level 4": "Hard", "Level 5": "Very Hard"}
math_rows["difficulty"] = math_rows["level"].map(difficulty_map).fillna("Medium")
math_rows["subject"] = math_rows["subject"]
math_rows["problem"] = math_rows["problem"]

cols = ["bench_id", "group", "subject", "level", "difficulty", "problem_vi",
        "problem", "reference_answer", "solution_vi", "source", "verification_method"]
math_out = math_rows[cols]

calc = pd.read_csv(OUT / "calculus_generated.csv")
calc = calc[cols]

bench = pd.concat([math_out, calc], ignore_index=True)
# Keep deterministic grouping order.
order = ["algebra", "geometry", "calculus", "probability", "number_theory",
         "prealgebra", "precalculus_graph", "advanced_multistep"]
bench["group_order"] = bench["group"].map({g: i for i, g in enumerate(order)})
bench = bench.sort_values(["group_order", "bench_id"]).drop(columns=["group_order"]).reset_index(drop=True)

assert len(bench) == 500, len(bench)
assert bench["problem_vi"].is_unique, "duplicate problems in benchmark"
bench.to_csv(OUT / "benchmark_500.csv", index=False, encoding="utf-8")

by_group = bench["group"].value_counts().to_dict()
by_diff = bench["difficulty"].value_counts().to_dict()
by_subject = bench["subject"].value_counts().to_dict()
summary = {
    "requested_total": 500,
    "actual_total": int(len(bench)),
    "by_group": {g: int(by_group.get(g, 0)) for g in order},
    "by_difficulty": {d: int(by_diff.get(d, 0)) for d in ["Easy", "Medium", "Hard", "Very Hard"]},
    "by_subject": {k: int(v) for k, v in by_subject.items()},
    "sources": {
        "MATH_test": int((bench["source"].str.startswith("MATH")).sum()),
        "generated_calculus_sympy_verified": int((bench["source"].str.startswith("generated")).sum()),
    },
    "leakage_control": "exact problem_clean overlap with MATH train removed",
    "notes": [
        "MATH has no calculus subject; calculus group is a transparent generated set, "
        "every reference computed by SymPy and independently re-checked.",
        "No question was copied from the training split.",
    ],
}
(OUT / "benchmark_summary.json").write_text(
    json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=2, ensure_ascii=False))
