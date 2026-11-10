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

from config import MIN_SCORE, TOP_K, runtime_config, setup_utf8
from rag_pipeline import RAGAnswer, RAGPipeline
from router import AllProvidersFailed, provider_status

import cli_render


def format_answer(result: RAGAnswer, show_sources: bool = False) -> str:
    lines = [
        "=" * 64,
        f"Provider: {result.provider} | Model: {result.model}"
        f" | Cache: {'có' if result.cached else 'không'}"
        f" | RAG: {'có' if result.used_rag else 'không'}",
        "=" * 64,
        result.answer.strip(),
    ]
    if result.provider == "retrieval":
        lines.append(
            "\n[i] Chế độ chỉ tra cứu: không gọi LLM, đây là bài tương tự."
        )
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

    if result.figure:
        figure = result.figure
        assessment = figure.get("assessment") or {}
        lines.append(f"\n[Hình] {figure.get('path')}")
        if assessment.get("confidence"):
            lines.append(
                f"       Độ tin cậy hình: {assessment['confidence']}"
                f" (sai số {assessment.get('max_residual')})"
            )
        if assessment.get("issues"):
            lines.append("       Lưu ý: " + "; ".join(assessment["issues"]))

    if result.explanation:
        lines.append("\n" + "-" * 64)
        lines.append("GIẢI THÍCH CHI TIẾT")
        lines.append("-" * 64)
        lines.append(result.explanation.strip())

    if show_sources:
        lines.append("\nNguồn tham khảo:")
        if not result.sources:
            lines.append("  (không có)")
        for index, source in enumerate(result.sources, start=1):
            labels = ", ".join(source.labels) or "không nhãn"
            problem = source.problem.replace("\n", " ")[:150]
            meta = "/".join(
                item for item in (source.subject, source.type, source.level) if item
            )
            lines.append(
                f"  [{index}] score={source.cosine_score:.3f} | {labels}"
                + (f" | {meta}" if meta else "")
                + f"\n      {problem}"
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
    parser.add_argument(
        "--no-draw", action="store_true", help="Không tự động vẽ hình minh hoạ 2D"
    )
    parser.add_argument(
        "--image", type=str, default="", help="Ảnh đề bài (PNG/JPG/WEBP)"
    )
    parser.add_argument(
        "--image-hint", type=str, default="", help="Gợi ý thêm khi đọc ảnh"
    )
    parser.add_argument(
        "--draw", action="store_true", help="Vẽ hình minh hoạ 2D (PNG)"
    )
    parser.add_argument(
        "--figure-out", type=str, default="", help="Đường dẫn file hình đầu ra"
    )
    parser.add_argument("--open", action="store_true", help="Mở hình sau khi vẽ")
    parser.add_argument(
        "--explain", action="store_true", help="Viết lại lời giải chi tiết cho học sinh"
    )
    parser.add_argument(
        "--reasoning-effort",
        type=str,
        default=None,
        choices=["none", "low", "medium", "high"],
        help="Khả năng reasoning của model (Groq gpt-oss)",
    )
    consistency_group = parser.add_mutually_exclusive_group()
    consistency_group.add_argument(
        "--self-consistency",
        action="store_true",
        dest="self_consistency",
        default=None,
        help="Bật self-consistency (chạy LLM nhiều lần và bỏ phiếu đáp án)",
    )
    consistency_group.add_argument(
        "--no-self-consistency",
        action="store_false",
        dest="self_consistency",
        help="Tắt self-consistency",
    )
    parser.add_argument(
        "--show-config",
        action="store_true",
        help="In cấu hình hiệu lực (sau khi áp dụng .env) rồi thoát",
    )
    parser.add_argument(
        "--provider-status",
        action="store_true",
        help="In thứ tự provider, key đã cấu hình và quota còn lại rồi thoát",
    )
    parser.add_argument(
        "--no-llm",
        "--retrieval-only",
        action="store_true",
        dest="no_llm",
        help="Không gọi LLM, chỉ trả các bài tương tự (retrieval-only)",
    )
    parser.add_argument(
        "--format",
        type=str,
        default="rich",
        choices=["rich", "plain"],
        help="Định dạng xuất CLI: rich (màu sắc, render LaTeX) hoặc plain (văn bản thô).",
    )
    args = parser.parse_args()

    if args.show_config:
        print(json.dumps(runtime_config(), ensure_ascii=False, indent=2))
        return

    if args.provider_status:
        print(
            json.dumps(
                {"providers": provider_status()},
                ensure_ascii=False,
                indent=2,
            )
        )
        return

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
                draw=not args.no_draw,
                reasoning_effort=args.reasoning_effort,
                self_consistency=args.self_consistency,
                # --no-llm: buộc retrieval-only; không truyền: theo .env (có fallback).
                retrieval_only=True if args.no_llm else None,
            )
        except AllProvidersFailed as error:
            print(f"LỖI: {error}")
            print("Gợi ý: copy .env.example -> .env và điền GROQ_API_KEY.")
            return
        except ValueError as error:
            print(f"LỖI: {error}")
            return

        retrieval_result = args.no_llm or result.provider == "retrieval"

        if args.explain:
            if retrieval_result:
                print("\n[i] Bỏ qua --explain: không có lời giải LLM để giải thích.")
            else:
                try:
                    from explain import explain_solution

                    explanation = explain_solution(
                        question,
                        result.answer,
                        providers=providers,
                        model=args.model,
                        use_cache=not args.no_cache,
                        max_tokens=args.max_tokens or 3000,
                    )
                    result.explanation = explanation["text"]
                except AllProvidersFailed as error:
                    print(f"[!] Không tạo được phần giải thích: {error}")

        if args.draw or args.figure_out:
            # Pipeline đã tự vẽ nếu đây là hình học 2D và draw=bật.
            if retrieval_result:
                print("[i] Bỏ qua vẽ hình: không có lời giải LLM để vẽ từ đó.")
            elif result.figure and not args.figure_out:
                pass  # đã có hình từ pipeline
            else:
                try:
                    from geometry import is_3d_geometry_problem
                    from geometry_pipeline import create_figure

                    if is_3d_geometry_problem(question):
                        print("[i] Bỏ qua vẽ hình: bài có yếu tố 3D, hiện chỉ hỗ trợ hình phẳng 2D.")
                    else:
                        result.figure = create_figure(
                            question,
                            result.answer,
                            output_path=args.figure_out or None,
                            providers=providers,
                            model=args.model,
                            use_cache=not args.no_cache,
                        )
                except Exception as error:  # noqa: BLE001 - không làm hỏng câu trả lời
                    print(f"[!] Không vẽ được hình: {error}")

        if args.open and result.figure:
            try:
                import os

                os.startfile(result.figure["path"])  # type: ignore[attr-defined]
            except OSError:
                pass

        if args.json:
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
        else:
            if args.format == "plain":
                print(result.answer)
            else:
                print(cli_render.format_cli_answer(result, show_sources=args.sources))

    if args.image:
        from vision import VisionError, extract_problem_from_image

        try:
            image_info = extract_problem_from_image(
                args.image,
                hint=args.image_hint,
                use_cache=not args.no_cache,
            )
        except (VisionError, AllProvidersFailed) as error:
            print(f"LỖI đọc ảnh: {error}")
            print(
                "Gợi ý: đặt OPENROUTER_API_KEY trong .env và kiểm tra "
                "VISION_MODEL (model phải hỗ trợ ảnh)."
            )
            return
        question = image_info["text"]
        if args.question:
            question = f"{args.question.strip()}\n\n[Đề bài trong ảnh]\n{question}"
        solve(question)
        return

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
