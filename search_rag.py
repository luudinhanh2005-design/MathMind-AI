"""CLI kiểm tra nhanh retrieval."""

from __future__ import annotations

from config import TOP_K, setup_utf8
from retrieval import get_retriever


def search(query: str, top_k: int = TOP_K) -> None:
    documents = get_retriever().retrieve(query, top_k=top_k)
    if not documents:
        print("Không tìm thấy tài liệu phù hợp.")
        return
    for rank, doc in enumerate(documents, start=1):
        print(f"\n===== TOP {rank} =====")
        print(f"Điểm tương đồng: {doc.cosine_score:.4f} (rerank: {doc.score:.4f})")
        print("Nhãn:", ", ".join(doc.labels) or "(không có)")
        print("Đề bài:", doc.problem)
        print("Lời giải:", doc.solution[:500])


def main() -> None:
    setup_utf8()
    get_retriever()  # load sớm để lần hỏi đầu không bị chậm
    while True:
        query = input("\nNhập bài toán (exit để thoát): ").strip()
        if query.lower() in {"exit", "quit", ""}:
            break
        search(query)


if __name__ == "__main__":
    main()
