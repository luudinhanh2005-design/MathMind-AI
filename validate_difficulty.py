"""Đo chất lượng bộ phân loại độ khó trên tập có nhãn ``level``.

Chạy:
    python validate_difficulty.py
    python validate_difficulty.py --csv data/evaluation/rag_eval_hard.csv
    python validate_difficulty.py --csv data/processed/math_all_test.csv --samples 5

Quy ước nhãn: ``Level 4``/``Level 5`` là ``hard``, các mức còn lại là ``easy``
(có thể đổi bằng ``--hard-levels``). Script in confusion matrix, precision,
recall, F1 và độ chính xác theo từng Level.
"""

from __future__ import annotations

import argparse

import pandas as pd

import difficulty_model
from config import setup_utf8

DEFAULT_CSV = "data/processed/math_all_test.csv"


def _truth(levels: pd.Series, hard_levels: set[str]) -> pd.Series:
    return levels.astype(str).isin(hard_levels).astype(int)


def evaluate(
    frame: pd.DataFrame,
    hard_levels: set[str],
    threshold: float | None = None,
) -> dict:
    questions = frame["problem_vi"].fillna("").astype(str)
    predictions = [
        difficulty_model.classify(text, threshold=threshold) for text in questions
    ]
    predicted = pd.Series(
        [1 if label == "hard" else 0 for label in predictions], index=frame.index
    )
    truth = _truth(frame["level"], hard_levels)
    tp = int(((predicted == 1) & (truth == 1)).sum())
    fp = int(((predicted == 1) & (truth == 0)).sum())
    fn = int(((predicted == 0) & (truth == 1)).sum())
    tn = int(((predicted == 0) & (truth == 0)).sum())
    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    accuracy = (tp + tn) / max(len(frame), 1)
    return {
        "n": len(frame),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / max(precision + recall, 1e-9),
        "frame": frame.assign(_predicted=predicted, _truth=truth),
    }


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Đo bộ phân loại độ khó")
    parser.add_argument("--csv", default=DEFAULT_CSV, help="CSV có cột level")
    parser.add_argument(
        "--hard-levels",
        default="Level 4,Level 5",
        help="Danh sách Level được coi là hard",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Ngưỡng xác suất (mặc định dùng trong difficulty_model)",
    )
    parser.add_argument(
        "--samples", type=int, default=0, help="In thêm N câu đoán sai"
    )
    args = parser.parse_args()

    frame = pd.read_csv(args.csv, encoding="utf-8-sig")
    if "level" not in frame.columns or "problem_vi" not in frame.columns:
        raise SystemExit("CSV cần có cột 'level' và 'problem_vi'")
    hard_levels = {item.strip() for item in args.hard_levels.split(",") if item.strip()}
    result = evaluate(frame, hard_levels, args.threshold)

    print(f"File: {args.csv} | n = {result['n']}")
    print(
        f"Accuracy {result['accuracy']:.3f} | Precision {result['precision']:.3f} "
        f"| Recall {result['recall']:.3f} | F1 {result['f1']:.3f}"
    )
    print("Confusion matrix (hàng = thật, cột = đoán):")
    print(f"  hard:  TP={result['tp']:5d}  FN={result['fn']:5d}")
    print(f"  easy:  FP={result['fp']:5d}  TN={result['tn']:5d}")

    predicted_frame = result["frame"]
    print("\nTheo Level:")
    for level in sorted(predicted_frame["level"].astype(str).unique()):
        subset = predicted_frame[predicted_frame["level"].astype(str) == level]
        rate = subset["_predicted"].mean()
        print(f"  {level:10s} n={len(subset):4d}  đoán hard={rate:.1%}")

    if args.samples:
        wrong = predicted_frame[predicted_frame["_predicted"] != predicted_frame["_truth"]]
        print(f"\n{min(args.samples, len(wrong))} câu đoán sai:")
        for _, row in wrong.head(args.samples).iterrows():
            truth = "hard" if row["_truth"] else "easy"
            guess = "hard" if row["_predicted"] else "easy"
            text = " ".join(str(row["problem_vi"]).split())[:140]
            print(f"  [{row['level']}] thật={truth} đoán={guess} | {text}")


if __name__ == "__main__":
    main()
