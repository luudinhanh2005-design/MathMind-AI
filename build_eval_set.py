"""Tạo bộ eval retrieval 100 câu từ tập test.

Mỗi dòng gồm đề tiếng Việt, lời giải tham khảo, đáp án trong ``\\boxed{}``,
nhãn multi-label (phân loại trên đề gốc tiếng Anh) và mức độ khó.

Chạy:
    python build_eval_set.py
    python build_eval_set.py --n 100 --seed 42
"""

from __future__ import annotations

import argparse

import pandas as pd

from classify_multilabel import classify_with_evidence
from config import EVAL_DIR, RAG_EVAL_CSV, TEST_CSV, ensure_dirs, setup_utf8
from math_utils import extract_boxed


def stratified_sample(df: pd.DataFrame, n: int, seed: int) -> pd.DataFrame:
    """Lấy mẫu giữ tỉ lệ theo cột ``level`` (nếu có)."""
    if "level" not in df.columns or df["level"].isna().all():
        return df.sample(n=min(n, len(df)), random_state=seed).reset_index(drop=True)

    parts = []
    levels = df["level"].dropna().unique()
    for level in levels:
        subset = df[df["level"] == level]
        share = len(subset) / len(df)
        take = max(1, round(n * share))
        take = min(take, len(subset))
        parts.append(subset.sample(n=take, random_state=seed))

    sampled = pd.concat(parts)
    # Có thể lệch vài dòng do làm tròn: cắt hoặc bù cho đủ n.
    if len(sampled) > n:
        sampled = sampled.sample(n=n, random_state=seed)
    elif len(sampled) < n:
        remaining = df.drop(index=sampled.index)
        extra = remaining.sample(
            n=min(n - len(sampled), len(remaining)), random_state=seed
        )
        sampled = pd.concat([sampled, extra])

    return sampled.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Tạo eval set retrieval")
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=str, default=str(RAG_EVAL_CSV))
    args = parser.parse_args()

    ensure_dirs()
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(TEST_CSV)
    df = df.dropna(subset=["problem_vi", "solution_vi"]).reset_index(drop=True)

    sampled = stratified_sample(df, args.n, args.seed)

    records = []
    for source_id, row in sampled.iterrows():
        solution = str(row["solution_vi"])
        reference = extract_boxed(solution)
        labels, _ = classify_with_evidence(row.get("problem", ""))

        records.append(
            {
                "id": int(source_id),
                "problem_vi": str(row["problem_vi"]).strip(),
                "solution_vi": solution.strip(),
                "reference_answer": reference,
                "labels": ";".join(labels),
                "level": row.get("level", ""),
            }
        )

    output = pd.DataFrame(records)
    output.to_csv(args.output, index=False, encoding="utf-8-sig")

    missing = int((output["reference_answer"] == "").sum())
    print(f"Đã tạo {len(output)} câu -> {args.output}")
    print(f"Thiếu đáp án \\boxed{{}}: {missing}")
    print("Phân bố level:")
    print(output["level"].value_counts().to_string())
    print("\nVí dụ:")
    print(output[["problem_vi", "reference_answer", "labels", "level"]].head(3).to_string())


if __name__ == "__main__":
    main()
