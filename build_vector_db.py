"""Xây dựng FAISS index từ toàn bộ 7 nhóm bài Vietnamese-MATH.

Khác bản cũ (chỉ algebra), script này lưu thêm metadata ``subject``, ``type``,
``level``, ``has_diagram`` và ``diagram_code`` để retrieval có thể lọc/boost
theo dạng toán và mức độ khó.

Chạy:
    python build_vector_db.py
"""

from __future__ import annotations

import json

import faiss
import pandas as pd
from sentence_transformers import SentenceTransformer

from classify_multilabel import classify_with_evidence
from config import (
    DOCUMENTS_PATH,
    EMBEDDING_MODEL,
    INDEX_PATH,
    MATH_TRAIN_CSV,
    MULTILABEL_V3_CSV,
    VECTOR_CONFIG_PATH,
    VECTOR_DB_DIR,
    ensure_dirs,
    setup_utf8,
)


def load_training_frame() -> pd.DataFrame:
    path = MATH_TRAIN_CSV if MATH_TRAIN_CSV.exists() else MULTILABEL_V3_CSV
    if not path.exists():
        raise FileNotFoundError(
            f"Không thấy {path}. Chạy prepare_math_data.py trước."
        )
    frame = pd.read_csv(path)
    required = {"problem_vi", "solution_vi"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{path} thiếu cột: {sorted(missing)}")

    if "problem_clean" not in frame.columns:
        frame["problem_clean"] = frame["problem_vi"]
    frame["problem_clean"] = frame["problem_clean"].fillna("").astype(str).str.strip()
    frame["solution_vi"] = frame["solution_vi"].fillna("").astype(str).str.strip()
    frame = frame[(frame["problem_clean"] != "") & (frame["solution_vi"] != "")]

    # Bỏ trùng đề bài sau khi đã làm sạch.
    key = frame["problem_clean"].str.replace(r"\s+", " ", regex=True).str.lower()
    frame = frame.loc[~key.duplicated()].reset_index(drop=True)
    return frame


def build_documents(frame: pd.DataFrame) -> list[dict]:
    documents: list[dict] = []
    for index, row in frame.iterrows():
        if "labels" in frame.columns and isinstance(row.get("labels"), str):
            labels = [
                label.strip()
                for label in str(row["labels"]).split(",")
                if label.strip()
            ]
        else:
            labels, _ = classify_with_evidence(row.get("problem", ""))
        if not labels:
            labels = ["other"]

        documents.append(
            {
                "problem": str(row["problem_clean"]).strip(),
                "solution": str(row["solution_vi"]).strip(),
                "labels": labels,
                "subject": str(row.get("subject", "") or ""),
                "type": str(row.get("type", "") or ""),
                "level": str(row.get("level", "") or ""),
                "has_diagram": bool(row.get("has_diagram", False)),
                "diagram_code": str(row.get("diagram_code", "") or ""),
                # Chỉ embed đề bài: embedding cả lời giải làm nhiễu truy vấn.
                "text": str(row["problem_clean"]).strip(),
            }
        )
        if (index + 1) % 1000 == 0:
            print(f"  đã chuẩn bị {index + 1}/{len(frame)} tài liệu")
    return documents


def main() -> None:
    setup_utf8()
    ensure_dirs()
    VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)

    frame = load_training_frame()
    print(f"Đang đọc {len(frame)} bài từ dữ liệu đã xử lý")
    documents = build_documents(frame)

    print(f"Đang tải embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL)

    texts = [doc["text"] for doc in documents]
    print(f"Đang mã hoá {len(texts)} tài liệu...")
    embeddings = model.encode(
        texts,
        batch_size=16,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).astype("float32")

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    faiss.write_index(index, str(INDEX_PATH))

    with DOCUMENTS_PATH.open("w", encoding="utf-8") as handle:
        json.dump(documents, handle, ensure_ascii=False, indent=2)

    subjects = pd.Series([doc["subject"] for doc in documents]).value_counts()
    levels = pd.Series([doc["level"] for doc in documents]).value_counts()
    with VECTOR_CONFIG_PATH.open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "model_name": EMBEDDING_MODEL,
                "num_documents": len(documents),
                "embedding_dimension": int(embeddings.shape[1]),
                "subjects": {str(k): int(v) for k, v in subjects.items()},
                "levels": {str(k): int(v) for k, v in levels.items()},
                "with_diagram": int(sum(doc["has_diagram"] for doc in documents)),
            },
            handle,
            ensure_ascii=False,
            indent=2,
        )

    print("\nHoàn tất xây dựng vector database!")
    print("Số tài liệu:", index.ntotal)
    print("Kích thước vector:", embeddings.shape[1])
    print("Đã lưu tại:", VECTOR_DB_DIR)


if __name__ == "__main__":
    main()
