"""Create a stratified 100-question subset for the full-reasoning LLM run."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/full_system_test/data"
df = pd.read_csv(OUT / "benchmark_500.csv")
targets = {
    "algebra": 13,
    "geometry": 13,
    "calculus": 13,
    "probability": 13,
    "number_theory": 12,
    "prealgebra": 12,
    "precalculus_graph": 12,
    "advanced_multistep": 12,
}
frames = []
for group, n in targets.items():
    pool = df[df["group"] == group]
    # round-robin across difficulties, then ids
    parts = []
    levels = ["Easy", "Medium", "Hard", "Very Hard"]
    i = 0
    while sum(len(p) for p in parts) < n and i < 200:
        for level in levels:
            sub = pool[(pool["difficulty"] == level) & (~pool["bench_id"].isin(
                pd.concat(parts)["bench_id"] if parts else []))]
            if len(sub) and sum(len(p) for p in parts) < n:
                parts.append(sub.head(1))
        i += 1
    chosen = pd.concat(parts) if parts else pool.head(n)
    chosen = chosen.head(n)
    frames.append(chosen)
subset = pd.concat(frames, ignore_index=True)
subset.to_csv(OUT / "benchmark_subset_100.csv", index=False, encoding="utf-8")
summary = {
    "total": len(subset),
    "by_group": subset["group"].value_counts().to_dict(),
    "by_difficulty": subset["difficulty"].value_counts().to_dict(),
}
(OUT / "benchmark_subset_100_summary.json").write_text(
    json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=2, ensure_ascii=False))
