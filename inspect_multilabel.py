import argparse
import random
from pathlib import Path

import pandas as pd

from classify_multilabel import (
    LABELS,
    classify_with_evidence,
    DEFAULT_OUTPUT,
)


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FILE = BASE_DIR / "data" / "processed" / "algebra_train_multilabel_v2.csv"


def shorten(text, limit=420):
    text = "" if pd.isna(text) else str(text)
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit] + " ..."


def print_summary(df):
    label_lengths = df["labels"].str.split(",").str.len()
    print("=== TỔNG QUAN ===")
    print("Tổng số câu:", len(df))
    print("Nhãn trung bình/câu:", round(label_lengths.mean(), 2))
    print("Câu có nhiều nhãn:", int((label_lengths > 1).sum()))
    print("Câu có một nhãn:", int((label_lengths == 1).sum()))
    print("Câu có 'other':", int(df["labels"].str.split(",").apply(lambda x: "other" in x).sum()))
    print()

    print("=== SỐ LƯỢNG NHÃN ===")
    for label in LABELS:
        count = int(df["labels"].str.split(",").apply(lambda x: label in x).sum())
        print(f"{label:18s} {count:4d}  ({count / len(df) * 100:5.2f}%)")
    print()


def print_label_samples(df, label, n, seed):
    matching = df[df["labels"].str.split(",").apply(lambda x: label in x)]
    if matching.empty:
        print(f"Không có câu nào có nhãn '{label}'.")
        return

    print(f"=== MẪU CÓ NHÃN: {label} ({len(matching)} câu) ===")
    sample = matching.sample(n=min(n, len(matching)), random_state=seed)

    for index, row in sample.iterrows():
        labels, evidence = classify_with_evidence(row["problem"])
        print(f"\n--- Dòng {index} | Nhãn: {', '.join(labels)} ---")
        print("Problem:")
        print(shorten(row["problem"], 700))
        print("Problem_vi:")
        print(shorten(row.get("problem_vi", ""), 350))
        print("Evidence:")
        for ev_label, patterns in evidence.items():
            if ev_label == label:
                for pattern in patterns:
                    print(f"  - {pattern}")
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Kiểm tra phân loại multi-label của algebra_train"
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="File CSV multi-label cần kiểm tra",
    )
    parser.add_argument(
        "--label",
        choices=LABELS,
        default=None,
        help="Nhãn cần xem mẫu. Bỏ trống để chỉ in tổng quan.",
    )
    parser.add_argument(
        "--n",
        type=int,
        default=10,
        help="Số mẫu muốn xem",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed cho việc chọn mẫu ngẫu nhiên",
    )
    args = parser.parse_args()

    if not args.file.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {args.file}")

    df = pd.read_csv(args.file)
    required_columns = {"problem", "labels"}
    if not required_columns.issubset(df.columns):
        raise ValueError("File CSV phải có các cột 'problem' và 'labels'.")

    print_summary(df)

    if args.label:
        print_label_samples(df, args.label, args.n, args.seed)
    else:
        print("Dùng --label <label> để xem mẫu theo từng nhãn.")
        print("Ví dụ: python inspect_multilabel.py --label number_theory --n 20")


if __name__ == "__main__":
    main()
