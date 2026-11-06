"""Xây dựng FAISS index từ dữ liệu multi-label đã phân loại."""

from __future__ import annotations

import json

import faiss
import pandas as pd
from sentence_transformers import SentenceTransformer

from config import (
    DOCUMENTS_PATH,
    EMBEDDING_MODEL,
    INDEX_PATH,
    MULTILABEL_V3_CSV,
    VECTOR_CONFIG_PATH,
    VECTOR_DB_DIR,
    ensure_dirs,
    setup_utf8,
)


def main() -> None:
    setup_utf8()
    ensure_dirs()
    VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(MULTILABEL_V3_CSV)
    df = df.dropna(subset=["problem_vi", "solution_vi"])

    documents = []
    for _, row in df.iterrows():
        documents.append(
            {
                "problem": str(row["problem_vi"]).strip(),
                "solution": str(row["solution_vi"]).strip(),
                "labels": [
                    label.strip()
                    for label in str(row.get("labels", "")).split(",")
                    if label.strip()
                ],
                # Chỉ embed đề bài: embedding cả lời giải làm nhiễu truy vấn.
                "text": str(row["problem_vi"]).strip(),
            }
        )

    print(f"Đang tải embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL)

    texts = [doc["text"] for doc in documents]
    print(f"Đang mã hóa {len(texts)} tài liệu...")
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

    with DOCUMENTS_PATH.open("w", encoding="utf-8") as f:
        json.dump(documents, f, ensure_ascii=False, indent=2)

    with VECTOR_CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "model_name": EMBEDDING_MODEL,
                "num_documents": len(documents),
                "embedding_dimension": int(embeddings.shape[1]),
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print("\nHoàn tất xây dựng vector database!")
    print("Số tài liệu:", index.ntotal)
    print("Kích thước vector:", embeddings.shape[1])
    print("Đã lưu tại:", VECTOR_DB_DIR)


if __name__ == "__main__":
    main()
