"""Tải và chuẩn hoá toàn bộ 7 nhóm bài của Vietnamese-MATH.

Nguồn: ``ura-hcmut/Vietnamese-MATH`` (MIT) — bản dịch tiếng Việt của MATH.
Project cũ chỉ dùng config ``algebra`` (1.744 bài). Script này lấy đủ 12.500
bài (7.500 train + 5.000 test), tách mã vẽ hình Asymptote ra khỏi đề bài và
lưu thành một CSV thống nhất để build FAISS.

Chạy:
    python prepare_math_data.py
    python prepare_math_data.py --force   # tải lại parquet đã có trong cache
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd
from huggingface_hub import hf_hub_download

from config import (
    MATH_TEST_CSV,
    MATH_TRAIN_CSV,
    PROCESSED_DIR,
    ensure_dirs,
    setup_utf8,
)
from math_utils import extract_boxed

REPO_ID = "ura-hcmut/Vietnamese-MATH"
CONFIGS = (
    "algebra",
    "prealgebra",
    "intermediate_algebra",
    "geometry",
    "counting_and_probability",
    "number_theory",
    "precalculus",
)

ASY_BLOCK_RE = re.compile(r"\[asy\].*?\[/asy\]", re.IGNORECASE | re.DOTALL)
ASY_ENV_RE = re.compile(
    r"\\begin\{asy\}.*?\\end\{asy\}", re.IGNORECASE | re.DOTALL
)


def split_diagram(text: str) -> tuple[str, str]:
    """Tách khối Asymptote khỏi đề bài.

    Trả về ``(đề đã làm sạch, mã vẽ hình)``. Giữ mã hình lại để sau này có
    thể render đúng hình gốc của dataset.
    """
    raw = str(text or "")
    blocks = ASY_BLOCK_RE.findall(raw) + ASY_ENV_RE.findall(raw)
    cleaned = ASY_BLOCK_RE.sub(" ", raw)
    cleaned = ASY_ENV_RE.sub(" ", cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned, "\n\n".join(block.strip() for block in blocks)


def _download_split(config: str, split: str, force: bool = False) -> pd.DataFrame:
    filename = f"{config}/{split}-00000-of-00001.parquet"
    path = hf_hub_download(
        repo_id=REPO_ID,
        filename=filename,
        repo_type="dataset",
        force_download=force,
    )
    return pd.read_parquet(path)


def load_all(force: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    frames: dict[str, list[pd.DataFrame]] = {"train": [], "test": []}
    for config in CONFIGS:
        for split in ("train", "test"):
            frame = _download_split(config, split, force=force)
            frame["subject"] = config
            frames[split].append(frame)
            print(f"  {config:24s} {split:5s}: {len(frame):5d} bài")
    return pd.concat(frames["train"], ignore_index=True), pd.concat(
        frames["test"], ignore_index=True
    )


def clean_frame(frame: pd.DataFrame, split: str) -> pd.DataFrame:
    frame = frame.copy()
    for column in ("problem_vi", "solution_vi"):
        if column not in frame.columns:
            raise ValueError(f"Thiếu cột {column} trong split {split}")
        frame[column] = frame[column].fillna("").astype(str).str.strip()

    frame = frame[(frame["problem_vi"] != "") & (frame["solution_vi"] != "")]

    cleaned = frame["problem_vi"].map(split_diagram)
    frame["problem_clean"] = [item[0] for item in cleaned]
    frame["diagram_code"] = [item[1] for item in cleaned]
    frame["has_diagram"] = frame["diagram_code"].str.len() > 0
    frame["reference_answer"] = frame["solution_vi"].map(extract_boxed)

    frame["level"] = frame.get("level", "").fillna("").astype(str).str.strip()
    frame["type"] = frame.get("type", "").fillna("").astype(str).str.strip()
    frame["subject"] = frame["subject"].fillna("").astype(str).str.strip()

    # Bỏ trùng đề bài; giữ bản đầu tiên. MATH gốc không trùng nhiều nhưng
    # các bản dịch có thể lặp do OCR.
    key = (
        frame["problem_clean"]
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .str.lower()
    )
    before = len(frame)
    frame = frame.loc[~key.duplicated()].reset_index(drop=True)
    if before != len(frame):
        print(f"  Đã bỏ {before - len(frame)} đề trùng trong {split}")

    columns = [
        "problem",
        "level",
        "type",
        "subject",
        "solution",
        "problem_vi",
        "problem_clean",
        "solution_vi",
        "reference_answer",
        "has_diagram",
        "diagram_code",
    ]
    for column in columns:
        if column not in frame.columns:
            frame[column] = ""
    return frame[columns]


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Chuẩn bị toàn bộ Vietnamese-MATH")
    parser.add_argument("--force", action="store_true", help="Tải lại parquet")
    args = parser.parse_args()

    ensure_dirs()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Đang tải {REPO_ID} ...")
    train, test = load_all(force=args.force)
    train = clean_frame(train, "train")
    test = clean_frame(test, "test")

    train.to_csv(MATH_TRAIN_CSV, index=False, encoding="utf-8-sig")
    test.to_csv(MATH_TEST_CSV, index=False, encoding="utf-8-sig")

    print(f"\nĐã lưu train: {len(train)} bài -> {MATH_TRAIN_CSV}")
    print(f"Đã lưu test : {len(test)} bài -> {MATH_TEST_CSV}")
    print("\nPhân bố train theo nhóm:")
    print(train["subject"].value_counts().to_string())
    print("\nPhân bố train theo level:")
    print(train["level"].value_counts().sort_index().to_string())
    print(
        "\nBài có hình Asymptote: "
        f"{int(train['has_diagram'].sum())} train / "
        f"{int(test['has_diagram'].sum())} test"
    )
    missing = int((train["reference_answer"] == "").sum())
    print(f"Thiếu đáp án \\boxed{{}} trong train: {missing}")


if __name__ == "__main__":
    main()
