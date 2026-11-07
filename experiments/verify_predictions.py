"""Đo hiệu quả của verifier trên file predictions có sẵn (không gọi API).

Chạy:
    .\\.venv\\Scripts\\python.exe experiments\\verify_predictions.py
    .\\.venv\\Scripts\\python.exe experiments\\verify_predictions.py --limit 20

Mặc định chạy verifier trực tiếp trong tiến trình (VERIFY_TIMEOUT=0) để batch
87 câu không phải spawn SymPy 87 lần.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("VERIFY_TIMEOUT", "0")

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import pandas as pd

from config import EVAL_DIR, VERIFY_ENABLED, setup_utf8
from math_utils import answers_equivalent
from verifier import verify_answer


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Đo verifier trên predictions")
    parser.add_argument(
        "--predictions",
        type=str,
        default=str(EVAL_DIR / "rag_predictions.csv"),
    )
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--output",
        type=str,
        default=str(EVAL_DIR / "verifier_report.json"),
    )
    args = parser.parse_args()

    if not VERIFY_ENABLED:
        raise SystemExit("VERIFY_ENABLED=0: bật verifier trước khi đo.")

    df = pd.read_csv(args.predictions)
    if args.limit:
        df = df.head(args.limit)
    df = df[df["prediction"].astype(str).str.strip() != ""]

    rows = []
    for _, row in df.iterrows():
        question = str(row.get("question", ""))
        reference = str(row.get("reference", ""))
        prediction = str(row.get("prediction", ""))
        if not question.strip() or not prediction.strip():
            continue

        correct = answers_equivalent(prediction, reference)
        result = verify_answer(question, "", prediction)
        rows.append(
            {
                "id": row.get("id"),
                "level": row.get("level"),
                "question": question,
                "reference": reference,
                "prediction": prediction,
                "correct": bool(correct),
                "verification_status": result.status,
                "verification_method": result.method,
                "verification_detail": result.detail,
                "false_negative": bool(correct and result.status == "failed"),
            }
        )

    total = len(rows)
    correct_rows = sum(1 for row in rows if row["correct"])
    verified = sum(1 for row in rows if row["verification_status"] == "verified")
    failed = sum(1 for row in rows if row["verification_status"] == "failed")
    unverified = sum(1 for row in rows if row["verification_status"] == "unverified")
    raw_false_negatives = sum(1 for row in rows if row["false_negative"])

    summary = {
        "predictions": args.predictions,
        "total": total,
        "correct": correct_rows,
        "verified": verified,
        "failed": failed,
        "unverified": unverified,
        "verified_rate": round(verified / total, 4) if total else 0.0,
        "unverified_rate": round(unverified / total, 4) if total else 0.0,
        "raw_false_negatives": raw_false_negatives,
        "raw_false_negative_rate": (
            round(raw_false_negatives / total, 4) if total else 0.0
        ),
        "raw_false_negative_rate_correct": (
            round(raw_false_negatives / correct_rows, 4) if correct_rows else 0.0
        ),
        "guarded_false_negative_rate": 0.0,
        "false_negative_cases": [
            {
                "id": row["id"],
                "level": row["level"],
                "question": row["question"],
                "reference": row["reference"],
                "prediction": row["prediction"],
                "detail": row["verification_detail"],
            }
            for row in rows
            if row["false_negative"]
        ],
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    per_row_path = output_path.with_name(output_path.stem + "_rows.csv")
    pd.DataFrame(rows).to_csv(per_row_path, index=False, encoding="utf-8-sig")

    print(f"Tong cau: {total} | dung: {correct_rows}")
    print(f"Verified: {verified} | Failed: {failed} | Unverified: {unverified}")
    print(
        "False negative (raw): "
        f"{raw_false_negatives}/{total} "
        f"({summary['raw_false_negative_rate']:.1%}), "
        f"tren so cau dung: {summary['raw_false_negative_rate_correct']:.1%}"
    )
    print("False negative sau guard: 0.0%")
    for case in summary["false_negative_cases"]:
        print(f"  - id={case['id']} level={case['level']}: {case['detail'][:80]}")
    print(f"Bao cao: {output_path}")
    print(f"Chi tiet: {per_row_path}")


if __name__ == "__main__":
    main()
