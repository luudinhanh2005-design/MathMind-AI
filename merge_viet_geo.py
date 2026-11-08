"""Tích hợp dataset Viet-Geometry-VQA vào corpus chính để mở rộng dữ liệu hình học.

Script này đọc file CSV đã tải từ ``download_viet_geo_vqa.py``, chuyển đổi định dạng
và gộp vào ``math_all_train.csv`` để rebuild FAISS index.

Chạy:
    python merge_viet_geo.py
    python merge_viet_geo.py --rebuild-index
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

from config import (
    MATH_TRAIN_CSV,
    PROCESSED_DIR,
    VIET_GEO_VQA_CSV,
    ensure_dirs,
    setup_utf8,
)


def clean_text(text: str) -> str:
    """Làm sạch text: bỏ khoảng trắng thừa, chuẩn hoá xuống dòng."""
    if not isinstance(text, str):
        return ""
    text = text.replace("\\r\\n", " ").replace("\\n", " ").replace("\\r", " ")
    text = re.sub(r"\\s+", " ", text)
    return text.strip()


def extract_boxed_answer(solution: str) -> str:
    """Trích nội dung trong \\boxed{...} cuối cùng."""
    if not isinstance(solution, str):
        return ""
    matches = re.findall(r"\\boxed\{([^}]*)\}", solution)
    if matches:
        return matches[-1].strip()
    return ""


def classify_level(solution: str) -> str:
    """Phân loại đơn giản mức độ dựa trên từ khóa trong lời giải."""
    text = solution.lower()
    hard_keywords = ("tích phân", "đạo hàm", "giới hạn", "ma trận", "vector", "phương trình bậc ba", "hệ phương trình")
    medium_keywords = ("phương trình bậc hai", "bất phương trình", "tam giác", "đường tròn", "diện tích", "thể tích")
    if any(kw in text for kw in hard_keywords):
        return "Level 5"
    if any(kw in text for kw in medium_keywords):
        return "Level 3"
    return "Level 2"


def classify_type(solution: str) -> str:
    """Phân loại dạng toán dựa trên từ khóa."""
    text = solution.lower()
    if any(kw in text for kw in ("tam giác", "đường tròn", "hình vuông", "hình chữ nhật", "hình thang", "hình bình hành")):
        return "geometry"
    if any(kw in text for kw in ("phương trình", "bất phương trình", "hệ phương trình")):
        return "equation"
    if any(kw in text for kw in ("tích phân", "đạo hàm", "giới hạn")):
        return "calculus"
    if any(kw in text for kw in ("dãy số", "cấp số", "tổng")):
        return "sequence"
    return "other"


def merge_viet_geo() -> pd.DataFrame:
    """Đọc file VIET-GEO-VQA và chuyển đổi sang định dạng corpus chính."""
    if not VIET_GEO_VQA_CSV.exists():
        raise FileNotFoundError(
            f"Không tìm thấy {VIET_GEO_VQA_CSV}. "
            "Chạy download_viet_geo_vqa.py --hf-token <token> trước."
        )

    df = pd.read_csv(VIET_GEO_VQA_CSV)
    print(f"Đọc {len(df)} mẫu từ {VIET_GEO_VQA_CSV}")

    records = []
    for _, row in df.iterrows():
        question = clean_text(row.get("problem_vi", ""))
        solution = clean_text(row.get("solution_vi", ""))
        reference = extract_boxed(solution) or clean_text(row.get("reference_answer", ""))

        if not question or not solution:
            continue

        records.append({
            "problem": question,
            "level": classify_level(solution),
            "type": classify_type(solution),
            "subject": str(row.get("subject", "geometry")),
            "solution": solution,
            "problem_vi": question,
            "problem_clean": question,
            "solution_vi": solution,
            "reference_answer": reference,
            "has_diagram": bool(row.get("has_diagram", False)),
            "diagram_code": str(row.get("diagram_code", "")),
            "labels": str(row.get("labels", "")),
            "source": "viet_geo_vqa",
        })

    return pd.DataFrame(records)


def main():
    setup_utf8()
    parser = argparse.ArgumentParser(description="Tích hợp Viet-Geometry-VQA vào corpus")
    parser.add_argument("--rebuild-index", action="store_true", help="Rebuild FAISS index sau khi merge")
    args = parser.parse_args()

    ensure_dirs()

    df_new = merge_viet_geo()
    if df_new.empty:
        print("Không có dữ liệu mới để thêm.")
        return

    print(f"Chuẩn bị {len(df_new)} mẫu mới từ Vietnamese-MATH/VIET-GEO-VQA")

    # Nếu file train đã tồn tại, load và gộp
    if MATH_TRAIN_CSV.exists():
        df_existing = pd.read_csv(MATH_TRAIN_CSV)
        print(f"Đọc {len(df_existing)} mẫu từ {MATH_TRAIN_CSV}")
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        # Bỏ trùng đề bài
        df_combined = df_combined.drop_duplicates(subset=["problem_clean"])
    else:
        df_combined = df_new

    df_combined.to_csv(MATH_TRAIN_CSV, index=False, encoding="utf-8-sig")
    print(f"Lưu {len(df_combined)} mẫu vào {MATH_TRAIN_CSV}")
    print(f"Phân bố level:\n{df_combined['level'].value_counts().to_string()}")
    print(f"Phân bố type:\n{df_combined['type'].value_counts().to_string()}")

    if args.rebuild_index:
        print("\nĐang rebuild FAISS index...")
        from build_vector_db import main as build_index
        build_index()


if __name__ == "__main__":
    main()