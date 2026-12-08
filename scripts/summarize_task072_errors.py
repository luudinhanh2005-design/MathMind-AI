"""Summarize the TASK 07.2 error dataset into the taxonomy CSV + JSON summary."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ERROR_PATH = ROOT / "data" / "evaluation" / "error_analysis" / "error_dataset.csv"
REPORT_DIR = ROOT / "reports" / "geometry_task07"
TAXO_PATH = REPORT_DIR / "18_task072_error_taxonomy.csv"
JSON_PATH = REPORT_DIR / "_error_summary.json"

GROUPS = {
    "A": "Question Understanding",
    "B": "Mathematical Knowledge",
    "C": "Mathematical Reasoning",
    "D": "Calculation",
    "E": "Geometry",
    "F": "Advanced Mathematics",
    "G": "Final Answer",
    "H": "System/Infrastructure",
}


def main() -> None:
    df = pd.read_csv(ERROR_PATH)
    n = len(df)
    levels = [f"Level {i}" for i in range(1, 6)]

    rows = []
    for group, name in GROUPS.items():
        sub = df[df["primary_error_group"] == group]
        if sub.empty:
            continue
        rows.append({
            "row_type": "group",
            "error_group": group,
            "group_name": name,
            "label": "(group total)",
            "count": len(sub),
            "pct_of_errors": round(100.0 * len(sub) / n, 2),
            **{f"level_{i}": int((sub["difficulty_level"] == f"Level {i}").sum()) for i in range(1, 6)},
            "diagram_yes": int((sub["diagram_dependent"] == "YES").sum()),
            "verdict_fail": int((sub["evaluator_verdict"] == "FAIL").sum()),
            "verdict_unparseable": int((sub["evaluator_verdict"] == "UNPARSEABLE").sum()),
            "example_ids": " ".join(str(x) for x in sub["question_id"].head(5)),
            "ids": " ".join(str(x) for x in sub["question_id"]),
        })

    for label, sub in df.groupby("primary_error"):
        group = sub["primary_error_group"].iloc[0]
        rows.append({
            "row_type": "label",
            "error_group": group,
            "group_name": GROUPS[group],
            "label": label,
            "count": len(sub),
            "pct_of_errors": round(100.0 * len(sub) / n, 2),
            **{f"level_{i}": int((sub["difficulty_level"] == f"Level {i}").sum()) for i in range(1, 6)},
            "diagram_yes": int((sub["diagram_dependent"] == "YES").sum()),
            "verdict_fail": int((sub["evaluator_verdict"] == "FAIL").sum()),
            "verdict_unparseable": int((sub["evaluator_verdict"] == "UNPARSEABLE").sum()),
            "example_ids": " ".join(str(x) for x in sub["question_id"].head(5)),
            "ids": " ".join(str(x) for x in sub["question_id"]),
        })

    out = pd.DataFrame(rows)
    out.to_csv(TAXO_PATH, index=False, encoding="utf-8")

    summary = {
        "run_id": "task06_trace_norag_nocache_20261208",
        "num_error_questions": n,
        "verdicts": df["evaluator_verdict"].value_counts().to_dict(),
        "primary_groups": df["primary_error_group"].value_counts().sort_index().to_dict(),
        "primary_labels": df["primary_error"].value_counts().to_dict(),
        "secondary_groups": df["secondary_error_group"].value_counts().sort_index().to_dict(),
        "secondary_labels": df["secondary_error"].value_counts().to_dict(),
        "levels": df["difficulty_level"].value_counts().sort_index().to_dict(),
        "diagram_dependent": df["diagram_dependent"].value_counts().to_dict(),
        "confidence": df["confidence"].value_counts().to_dict(),
        "solver_status": df["solver_status"].value_counts().to_dict(),
        "model_vs_system": {
            "model": int((df["primary_error_group"] != "H").sum()),
            "system": int((df["primary_error_group"] == "H").sum()),
        },
        "solver_help": df["solver_can_help"].value_counts().to_dict(),
        "sympy_verify": df["sympy_can_verify"].value_counts().to_dict(),
        "rag_help": df["rag_can_help"].value_counts().to_dict(),
        "fine_tuning": df["fine_tuning_candidate"].value_counts().to_dict(),
    }
    JSON_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {TAXO_PATH} rows={len(out)}")
    print(f"wrote {JSON_PATH}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
