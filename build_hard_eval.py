"""Tạo eval set khó (Level 4-5) và eval set hình học từ MATH test.

Chạy:
    python build_hard_eval.py --kind hard --n 150
    python build_hard_eval.py --kind geometry --n 100
"""

from __future__ import annotations

import argparse

import pandas as pd

from config import (
    EVAL_DIR,
    GEOMETRY_EVAL_CSV,
    HARD_EVAL_CSV,
    MATH_TEST_CSV,
    ensure_dirs,
    setup_utf8,
)


def stratified_sample(
    frame: pd.DataFrame,
    n: int,
    seed: int,
    group_columns: list[str],
) -> pd.DataFrame:
    """Lấy mẫu vòng tròn theo nhóm để không bỏ sót nhóm nhỏ."""
    if frame.empty:
        return frame
    for column in group_columns:
        if column not in frame.columns:
            frame[column] = ""
    frame = frame.copy()
    frame["_group"] = frame[group_columns].astype(str).agg("/".join, axis=1)

    groups = [
        group for _, group in frame.groupby("_group", sort=False) if len(group)
    ]
    # Ưu tiên nhóm nhỏ trước để mỗi nhóm có ít nhất một câu.
    groups.sort(key=len)

    picked: list[pd.DataFrame] = []
    total = 0
    while groups and total < n:
        next_groups: list[pd.DataFrame] = []
        for group in groups:
            take = group.sample(n=1, random_state=seed + total)
            picked.append(take)
            total += 1
            remaining = group.drop(index=take.index)
            if len(remaining):
                next_groups.append(remaining)
            if total >= n:
                break
        groups = next_groups

    if not picked:
        return frame.head(0)
    result = pd.concat(picked)
    return result.drop(columns=["_group"]).sample(
        frac=1.0, random_state=seed
    ).reset_index(drop=True)


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Tạo eval set khó/hình học")
    parser.add_argument("--kind", choices=("hard", "geometry"), default="hard")
    parser.add_argument("--n", type=int, default=150)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=str, default="")
    args = parser.parse_args()

    ensure_dirs()
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    if not MATH_TEST_CSV.exists():
        raise SystemExit(
            f"Không thấy {MATH_TEST_CSV}. Chạy prepare_math_data.py trước."
        )
    frame = pd.read_csv(MATH_TEST_CSV)
    frame = frame.dropna(subset=["problem_clean", "solution_vi"]).reset_index(drop=True)
    frame["id"] = frame.index.astype(int)

    if args.kind == "hard":
        allowed = {"Level 4", "Level 5"}
        pool = frame[frame["level"].astype(str).isin(allowed)].copy()
        groups = ["subject", "level"]
        default_output = HARD_EVAL_CSV
    else:
        pool = frame[frame["subject"].astype(str) == "geometry"].copy()
        groups = ["level"]
        default_output = GEOMETRY_EVAL_CSV

    if pool.empty:
        raise SystemExit("Không có câu nào khớp điều kiện.")

    sampled = stratified_sample(pool, args.n, args.seed, groups)

    records = []
    for _, row in sampled.iterrows():
        records.append(
            {
                "id": int(row["id"]),
                "problem_vi": str(row["problem_clean"]).strip(),
                "problem_original": str(row.get("problem_vi", "")).strip(),
                "solution_vi": str(row["solution_vi"]).strip(),
                "reference_answer": str(row.get("reference_answer", "")).strip(),
                "labels": "",
                "level": str(row.get("level", "")).strip(),
                "subject": str(row.get("subject", "")).strip(),
                "type": str(row.get("type", "")).strip(),
                "has_diagram": bool(row.get("has_diagram", False)),
                "diagram_code": str(row.get("diagram_code", "") or ""),
            }
        )

    output = pd.DataFrame(records)
    path = args.output or str(default_output)
    output.to_csv(path, index=False, encoding="utf-8-sig")

    missing = int((output["reference_answer"] == "").sum())
    print(f"Đã tạo {len(output)} câu -> {path}")
    print(f"Thiếu đáp án \\boxed{{}}: {missing}")
    print("\nPhân bố theo nhóm:")
    print(output.groupby(["subject", "level"]).size().to_string())
    print("\nVí dụ:")
    print(
        output[["problem_vi", "reference_answer", "level", "subject"]]
        .head(3)
        .to_string()
    )


if __name__ == "__main__":
    main()
