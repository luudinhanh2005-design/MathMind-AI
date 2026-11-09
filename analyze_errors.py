"""Phân tích các câu trả lời sai từ file dự đoán của ``evaluate_rag.py``.

Chạy:
    python analyze_errors.py data/evaluation/hard_predictions.csv
    python analyze_errors.py hard_predictions.csv --eval-csv data/evaluation/rag_eval_hard.csv
    python analyze_errors.py hard_predictions.csv --samples 20 --csv wrong_rows.csv

Mục tiêu: biết nên sửa gì tiếp theo (retrieval, prompt, model, verifier) thay vì đoán.
"""

from __future__ import annotations

import argparse
from collections import Counter

import pandas as pd

from config import setup_utf8


def _as_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes"})


def failure_reason(row: pd.Series) -> str:
    """Gắn nhãn lý do thất bại có thể hành động được."""
    prediction = str(row.get("prediction") or "").strip()
    reference = str(row.get("reference") or "").strip()
    if _as_bool(pd.Series([row.get("truncated", False)])).iloc[0]:
        return "output bị cắt token"
    if not prediction:
        return "không trích được đáp án"
    if any(word in reference.lower() for word in ("vé", "học sinh", "cm", "mét", "đồng")):
        return "bài chữ / đơn vị (khó so khớp)"
    try:
        float(prediction.replace(",", "."))
        numeric_prediction = True
    except ValueError:
        numeric_prediction = False
    if not numeric_prediction and len(prediction) > 40:
        return "đáp án dài / không chuẩn hoá"
    return "sai nội dung toán"


def summarize(predictions: pd.DataFrame) -> dict:
    evaluated = predictions[predictions["error"].fillna("") == ""].copy()
    if evaluated.empty:
        return {"evaluated": 0, "wrong": 0}
    evaluated["correct"] = _as_bool(evaluated["correct"])
    evaluated["truncated"] = _as_bool(evaluated["truncated"])
    wrong = evaluated[~evaluated["correct"]]
    return {
        "evaluated": len(evaluated),
        "wrong": len(wrong),
        "wrong_rate": len(wrong) / len(evaluated) if len(evaluated) else 0.0,
        "wrong_frame": wrong,
    }


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Phân tích câu sai")
    parser.add_argument("predictions", help="File CSV do evaluate_rag.py tạo")
    parser.add_argument("--eval-csv", type=str, default="", help="Bộ eval gốc để lấy nhãn")
    parser.add_argument("--samples", type=int, default=10, help="Số câu sai in ra")
    parser.add_argument("--csv", type=str, default="", help="Ghi các câu sai ra CSV")
    args = parser.parse_args()

    predictions = pd.read_csv(args.predictions, encoding="utf-8-sig").fillna("")
    summary = summarize(predictions)
    total = summary["evaluated"]
    wrong = summary["wrong"]
    if not total:
        print("Không có câu nào chấm được trong file.")
        return
    print(f"Đã chấm: {total} | Sai: {wrong} ({summary['wrong_rate']:.1%})")

    wrong_frame = summary["wrong_frame"]
    if wrong and args.eval_csv:
        truth = pd.read_csv(args.eval_csv, encoding="utf-8-sig")
        keep = ["id"] + [
            column
            for column in ("labels", "type", "subject")
            if column in truth.columns and column not in wrong_frame.columns
        ]
        if keep:
            wrong_frame = wrong_frame.merge(truth[keep], on="id", how="left")

    def breakdown(column: str) -> None:
        if column not in wrong_frame.columns:
            return
        counts = wrong_frame[column].astype(str).value_counts()
        print(f"\nSai theo {column}:")
        for name, count in counts.head(8).items():
            print(f"  {name:32s} {count:3d}")

    breakdown("level")
    breakdown("difficulty")
    breakdown("type")
    breakdown("verification_status")

    print("\nLý do thất bại (theo thứ tự phổ biến):")
    reasons = Counter(failure_reason(row) for _, row in wrong_frame.iterrows())
    for reason, count in reasons.most_common():
        print(f"  {reason:38s} {count:3d}")

    print(f"\nMẫu {min(args.samples, wrong)} câu sai:")
    for _, row in wrong_frame.head(args.samples).iterrows():
        question = " ".join(str(row.get("question", "")).split())[:180]
        print("-" * 70)
        print(f"[{row.get('id')}] {row.get('level', '')} | {row.get('difficulty', '')}")
        print(f"  Đề : {question}")
        print(f"  Ref: {str(row.get('reference', ''))[:80]}")
        print(f"  Dự : {str(row.get('prediction', ''))[:80]}")

    if args.csv and wrong:
        wrong_frame.to_csv(args.csv, index=False, encoding="utf-8-sig")
        print(f"\nĐã ghi {len(wrong_frame)} câu sai: {args.csv}")


if __name__ == "__main__":
    main()
