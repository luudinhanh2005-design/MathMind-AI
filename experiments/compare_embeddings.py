"""Thí nghiệm so sánh embedding model cho retrieval tiếng Việt.

Chạy:
    python experiments/compare_embeddings.py --model intfloat/multilingual-e5-small
    python experiments/compare_embeddings.py --model bkai-foundation-models/vietnamese-bi-encoder

Không ghi đè index chính; chỉ in top-3 để đánh giá bằng mắt.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import MULTILABEL_V3_CSV, setup_utf8

QUERIES = [
    "Giải phương trình x^2 - 5x + 6 = 0",
    "Tính diện tích hình tròn bán kính 5",
    "Tìm số hạng thứ 10 của cấp số cộng",
    "Xác suất chọn được viên bi đỏ",
    "Rút gọn biểu thức chứa căn bậc hai",
    "Tìm giá trị lớn nhất của hàm số bậc hai",
]


def encode(model, model_name: str, texts: list[str], is_query: bool):
    if "e5" in model_name.lower():
        prefix = "query: " if is_query else "passage: "
        texts = [prefix + text for text in texts]
    return model.encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    ).astype("float32")


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    df = pd.read_csv(MULTILABEL_V3_CSV)
    problems = df["problem_vi"].astype(str).tolist()

    started = time.perf_counter()
    model = SentenceTransformer(args.model)
    doc_vectors = encode(model, args.model, problems, is_query=False)
    query_vectors = encode(model, args.model, QUERIES, is_query=True)
    elapsed = time.perf_counter() - started

    print(f"\nModel: {args.model}")
    print(f"Encode {len(problems)} docs + {len(QUERIES)} queries: {elapsed:.1f}s")
    print("=" * 80)

    scores = query_vectors @ doc_vectors.T
    for query, row in zip(QUERIES, scores):
        top = np.argsort(-row)[: args.top_k]
        print(f"\nQUERY: {query}")
        for rank, idx in enumerate(top, start=1):
            print(f"  {rank}. [{row[idx]:.3f}] {problems[idx][:160]}")


if __name__ == "__main__":
    main()
