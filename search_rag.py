"""CLI kiểm tra nhanh retrieval.

    python search_rag.py "Tính diện tích hình tròn bán kính 5"
    python search_rag.py            # chế độ tương tác
"""

from __future__ import annotations

import argparse

from config import TOP_K, setup_utf8
from retrieval import get_retriever


def search(query: str, top_k: int = TOP_K) -> None:
    documents = get_retriever().retrieve(query, top_k=top_k)
    if not documents:
        print("Không tìm thấy tài liệu phù hợp.")
        return
    for rank, doc in enumerate(documents, start=1):
        print(f"\n===== TOP {rank} =====")
        print(
            f"Điểm tương đồng: {doc.cosine_score:.4f}"
            f" | từ khoá: {doc.lexical_score:.2f}"
            f" | rerank: {doc.score:.4f}"
        )
        print("Nhãn:", ", ".join(doc.labels) or "(không có)")
        print("Đề bài:", doc.problem)
        print("Lời giải:", doc.solution[:500])


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Tìm bài toán tương tự")
    parser.add_argument("question", nargs="*", help="Đề bài cần tìm")
    parser.add_argument("--top-k", type=int, default=TOP_K)
    args = parser.parse_args()

    get_retriever()  # load sớm để lần hỏi đầu không bị chậm

    if args.question:
        search(" ".join(args.question), top_k=args.top_k)
        return

    while True:
        query = input("\nNhập bài toán (exit để thoát): ").strip()
        if query.lower() in {"exit", "quit", ""}:
            break
        search(query, top_k=args.top_k)


if __name__ == "__main__":
    main()
