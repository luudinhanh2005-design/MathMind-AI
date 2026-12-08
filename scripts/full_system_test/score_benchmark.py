"""Score MATH_BENCHMARK_RESULTS.csv and emit an aggregate summary."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / "reports/full_system_test/MATH_BENCHMARK_RESULTS.csv"
OUT = ROOT / "reports/full_system_test/data/benchmark_scored.json"


def pct(n, d):
    return round(n / d * 100, 2) if d else 0.0


def main():
    df = pd.read_csv(CSV)
    df["correct"] = df["correct"].astype(str).str.lower().isin({"true", "1"})
    df = df.drop_duplicates("bench_id")
    total = len(df)
    correct = int(df["correct"].sum())
    errors = int((df["match_method"] == "error").sum())

    by_group = {}
    for group, sub in df.groupby("group"):
        by_group[group] = {
            "total": len(sub),
            "correct": int(sub["correct"].sum()),
            "accuracy": pct(int(sub["correct"].sum()), len(sub)),
        }
    by_diff = {}
    for diff, sub in df.groupby("difficulty"):
        by_diff[diff] = {
            "total": len(sub),
            "correct": int(sub["correct"].sum()),
            "accuracy": pct(int(sub["correct"].sum()), len(sub)),
        }
    by_source = {}
    for source, sub in df.groupby("source"):
        by_source[str(source)] = {
            "total": len(sub),
            "correct": int(sub["correct"].sum()),
            "accuracy": pct(int(sub["correct"].sum()), len(sub)),
        }
    by_method = df["match_method"].value_counts().to_dict()
    lat = df["latency_s"].astype(float)
    tokens = df["completion_tokens"].astype(float)
    prompt_tokens = df["prompt_tokens"].astype(float)
    gen_time = lat.sum()
    summary = {
        "total": total,
        "correct": correct,
        "accuracy": pct(correct, total),
        "errors": errors,
        "empty_predictions": int((df["predicted_answer"].astype(str).str.strip() == "").sum()),
        "by_group": by_group,
        "by_difficulty": by_diff,
        "by_source": by_source,
        "match_methods": {str(k): int(v) for k, v in by_method.items()},
        "latency_s": {
            "mean": round(lat.mean(), 2),
            "median": round(lat.median(), 2),
            "p95": round(lat.quantile(0.95), 2),
            "max": round(lat.max(), 2),
            "total": round(gen_time, 1),
        },
        "tokens": {
            "prompt_total": int(prompt_tokens.sum()),
            "completion_total": int(tokens.sum()),
            "completion_mean": round(tokens.mean(), 2),
            "generation_tokens_per_s": round(tokens.sum() / gen_time, 2)
            if gen_time else 0.0,
        },
        "has_diagram": {
            "total": int(df["has_diagram"].astype(str).str.lower().isin({"true", "1"}).sum()),
            "correct": int(df[df["has_diagram"].astype(str).str.lower().isin({"true", "1"})]["correct"].sum()),
        },
        "caveats": [
            "Direct-answer probe with assistant prefill '\\boxed{' and max_tokens=32; "
            "it measures the deployed local model's short-answer accuracy, not the "
            "full chain-of-thought pipeline.",
            "GEOMETRY questions containing diagrams cannot be fully solved from text; "
            "see the subset results.",
            "Calculus group is a transparent generated set because MATH has no calculus "
            "subject; references were computed and re-checked with SymPy.",
        ],
    }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
