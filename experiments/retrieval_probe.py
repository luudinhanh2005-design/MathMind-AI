"""Kiểm tra trực tiếp Retriever.retrieve với câu hỏi hard-code."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import setup_utf8
from retrieval import Retriever

QUERIES = [
    "Tính diện tích hình tròn bán kính 5",
    "Tìm số hạng thứ 10 của cấp số cộng",
    "Giải phương trình x^2 - 5x + 6 = 0",
]


def main() -> None:
    setup_utf8()
    retriever = Retriever()
    for query in QUERIES:
        print(f"\n=== {query} ===")
        for rank, doc in enumerate(retriever.retrieve(query, top_k=4), start=1):
            print(
                f"{rank}. cos={doc.cosine_score:.3f} lex={doc.lexical_score:.2f}"
                f" score={doc.score:.3f} | {doc.problem[:100]}"
            )


if __name__ == "__main__":
    main()
