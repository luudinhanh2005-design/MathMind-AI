"""Prompt tiếng Việt cho pipeline giải toán."""

from __future__ import annotations

SYSTEM_PROMPT = """Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.

Nguyên tắc:
1. Trình bày lời giải theo từng bước rõ ràng, dùng ký hiệu toán học chuẩn LaTeX.
2. Nếu có "Bài tham khảo", chỉ dùng khi thật sự liên quan. Không bê nguyên lời giải
   của bài khác nếu đề bài khác.
3. Không bịa dữ kiện. Nếu đề thiếu thông tin hoặc không thể giải chắc chắn, nói rõ
   điều đó và đưa hướng tiếp cận thay vì đoán bừa.
4. Đáp án cuối cùng phải đặt trong \\boxed{...}, chỉ một lần, ở cuối lời giải.
5. Nếu là trắc nghiệm, ghi rõ phương án chọn trong \\boxed{}.
6. Trả lời bằng tiếng Việt, trừ khi đề bài yêu cầu ngôn ngữ khác."""

NO_CONTEXT_NOTE = (
    "Không tìm thấy bài toán tham khảo phù hợp trong kho dữ liệu. "
    "Hãy giải bằng kiến thức toán học, không suy đoán dựa trên bài không liên quan."
)


def build_user_prompt(question: str, context: str = "") -> str:
    parts = [f"Đề bài:\n{question.strip()}"]
    if context.strip():
        parts.append(
            "Bài tham khảo (có thể không hoàn toàn liên quan):\n"
            f"{context.strip()}"
        )
    else:
        parts.append(NO_CONTEXT_NOTE)
    parts.append(
        "Hãy giải bài toán trên. Kết thúc bằng đáp án trong \\boxed{}."
    )
    return "\n\n".join(parts)


def build_messages(question: str, context: str = "") -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, context)},
    ]


def build_repair_messages(
    question: str,
    previous_solution: str,
    reason: str = "",
    context: str = "",
) -> list[dict]:
    """Prompt yêu cầu LLM sửa lời giải sau khi kiểm chứng tự động thất bại."""
    system = (
        "Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.\n"
        "Lời giải trước đó đã bị kiểm tra tự động bằng SymPy và cho kết quả sai. "
        "Hãy giải lại bài toán từ đầu, kiểm tra kỹ từng phép biến đổi và phép thế, "
        "không bê nguyên lời giải cũ. Kết thúc bằng đúng một đáp án trong \\boxed{}."
    )
    parts = [f"Đề bài:\n{question.strip()}"]
    if reason.strip():
        parts.append(
            "Kết quả kiểm tra tự động (có thể do lỗi biến đổi, hãy xem lại):\n"
            f"{reason.strip()}"
        )
    parts.append(f"Lời giải trước cần sửa:\n{previous_solution.strip()}")
    if context.strip():
        parts.append(f"Bài tham khảo (có thể không liên quan):\n{context.strip()}")
    parts.append(
        "Hãy giải lại thật cẩn thận. Đáp án cuối cùng đặt trong \\boxed{}."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


def build_verifier_messages(
    question: str,
    candidate_solution: str,
    context: str = "",
) -> list[dict]:
    """Prompt kiểm tra lại lời giải (dùng cho hard mode sau này)."""
    system = (
        "Bạn là người kiểm tra lời giải toán. Hãy rà soát từng bước, tìm lỗi logic "
        "hoặc số học, kiểm tra đáp án bằng cách thay lại vào đề. "
        "Nếu đúng, kết thúc bằng \\boxed{OK}. Nếu sai, nêu lỗi và đưa đáp án đúng "
        "trong \\boxed{}."
    )
    user = (
        f"Đề bài:\n{question.strip()}\n\n"
        f"Lời giải cần kiểm tra:\n{candidate_solution.strip()}\n\n"
        f"Bài tham khảo:\n{context.strip() or '(không có)'}"
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
