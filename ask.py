"""CLI hỏi đáp toán bằng RAG.

Ví dụ:
    python ask.py "Giải phương trình x^2 - 5x + 6 = 0"
    python ask.py "Tính diện tích hình tròn bán kính 5" --sources
    python ask.py                      # chế độ tương tác
    python ask.py "..." --json
"""

from __future__ import annotations

import argparse
import json

from config import MIN_SCORE, TOP_K, setup_utf8
from rag_pipeline import RAGAnswer, RAGPipeline
from router import AllProvidersFailed


def format_answer(result: RAGAnswer, show_sources: bool = False) -> str:
    lines = [
        "=" * 64,
        f"Provider: {result.provider} | Model: {result.model}"
        f" | Cache: {'có' if result.cached else 'không'}"
        f" | RAG: {'có' if result.used_rag else 'không'}",
        "=" * 64,
        result.answer.strip(),
    ]
    if result.truncated:
        lines.append(
            "\n[!] Lời giải có thể bị cắt vì giới hạn token; hãy kiểm tra lại."
        )
    if result.final_answer:
        lines.append(f"\nĐáp án trích xuất: {result.final_answer}")

    # Hiển thị kết quả kiểm chứng SymPy
    if result.verification:
        v = result.verification
        if v.status == "verified":
            lines.append(
                f"\n[✓] Đã kiểm chứng bằng SymPy: {v.detail}"
            )
        elif v.status == "failed":
            lines.append(
                f"\n[✗] Kiểm chứng thất bại: {v.detail}"
            )
        else:
            lines.append(
                f"\n[?] Chưa kiểm chứng được: {v.detail}"
            )

    if show_sources:
        lines.append("\nNguồn tham khảo:")
        if not result.sources:
            lines.append("  (không có)")
        for index, source in enumerate(result.sources, start=1):
            labels = ", ".join(source.labels) or "không nhãn"
            problem = source.problem.replace("\n", " ")[:150]
            lines.append(
                f"  [{index}] score={source.cosine_score:.3f} | {labels}\n"
                f"      {problem}"
            )
    return "\n".join(lines)


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="MathMind-AI CLI")
    parser.add_argument("question", nargs="?", help="Đề bài cần giải")
    parser.add_argument("--top-k", type=int, default=TOP_K)
    parser.add_argument("--min-score", type=float, default=MIN_SCORE)
    parser.add_argument("--no-rag", action="store_true", help="Không dùng bài tham khảo")
    parser.add_argument("--sources", action="store_true", help="In nguồn tham khảo")
    parser.add_argument("--provider", type=str, default="", help="Ví dụ: groq,qwen")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--json", action="store_true", help="Xuất JSON")
    args = parser.parse_args()

    pipeline = RAGPipeline()
    providers = [item for item in args.provider.split(",") if item.strip()] or None

    def solve(question: str) -> None:
        try:
            result = pipeline.answer(
                question,
                top_k=args.top_k,
                min_score=args.min_score,
                use_rag=not args.no_rag,
                use_cache=not args.no_cache,
                providers=providers,
                model=args.model,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
            )
        except AllProvidersFailed as error:
            print(f"LỖI: {error}")
            print("Gợi ý: copy .env.example -> .env và điền GROQ_API_KEY.")
            return
        except ValueError as error:
            print(f"LỖI: {error}")
            return

        if args.json:
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        else:
            print(format_answer(result, show_sources=args.sources))

    if args.question:
        solve(args.question)
        return

    print("MathMind-AI — nhập đề bài (exit để thoát).")
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"exit", "quit", "q", ""}:
            break
        solve(question)


if __name__ == "__main__":
    main()
