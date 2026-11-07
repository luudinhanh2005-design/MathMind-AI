"""Tiện ích toán học dùng chung: trích và chuẩn hoá đáp án."""

from __future__ import annotations

import re


def extract_boxed(text: str) -> str:
    """Trích nội dung trong ``\\boxed{...}`` **cuối cùng**.

    Model đôi khi lỡ đóng khung cả kết quả trung gian; đáp án cuối cùng nằm ở
    lần xuất hiện sau cùng. Hỗ trợ ngoặc lồng nhau. Trả về chuỗi rỗng nếu
    không tìm thấy.
    """
    if not text:
        return ""
    raw = str(text)
    for match in reversed(list(re.finditer(r"\\boxed\s*\{", raw))):
        start = match.end()
        depth = 1
        index = start
        while index < len(raw) and depth > 0:
            char = raw[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            index += 1
        if depth == 0:
            return raw[start : index - 1].strip()
    return ""


def _to_sympy(text: str):
    """Chuyển đáp án đã chuẩn hoá sang biểu thức sympy (best effort)."""
    import sympy

    expr = text
    expr = re.sub(r"\\text\{[^{}]*\}", "", expr)
    expr = expr.replace("\\cdot", "*").replace("\\times", "*")
    expr = expr.replace("\\sqrt", "sqrt").replace("\\pi", "pi")
    expr = expr.replace("\\infty", "oo").replace("\\%", "/100")
    expr = expr.replace("^", "**")
    expr = re.sub(r"(?<=\d),(?=\d{3}\b)", "", expr)
    return sympy.sympify(expr)


def _strip_trailing_units(text: str) -> str:
    """Bỏ hậu tố đơn vị dạng ``\\text{...}`` ở cuối đáp án.

    Ví dụ: ``65 \\text{ vé trẻ em }`` -> ``65``;
    ``2500\\ \\text{ft}^{2}`` -> ``2500``.
    """
    stripped = re.sub(
        r"\\text\s*\{[^{}]*\}\s*(?:\^\s*\{?[^{}]*\}?)?\s*$",
        "",
        str(text).strip(),
    )
    return stripped.rstrip("\\ \t\n")


def answers_equivalent(answer_a: str, answer_b: str) -> bool:
    """So sánh đáp án: khớp chuỗi chuẩn hoá hoặc tương đương đại số."""
    left = normalize_answer(_strip_trailing_units(answer_a))
    right = normalize_answer(_strip_trailing_units(answer_b))
    if not left or not right:
        return False
    if left == right:
        return True

    # Chấp nhận "x=3", "(a,b)=(2,12)" khi vế còn lại chỉ là giá trị.
    assignment = re.sub(
        r"^\(?[a-zA-Z](?:\s*,\s*[a-zA-Z])*\)?\s*=\s*",
        "",
        left,
    )
    if assignment != left and assignment == right:
        return True

    try:
        import sympy

        difference = sympy.simplify(_to_sympy(left) - _to_sympy(right))
        return bool(difference == 0)
    except Exception:  # noqa: BLE001 - đáp án chữ/LaTeX lạ: bỏ qua
        return False


def normalize_answer(answer: str) -> str:
    """Chuẩn hoá đáp án để so sánh thô (không thay thế sympy)."""
    text = str(answer).strip()
    text = re.sub(r"\\boxed\s*\{", "{", text)
    text = text.replace("\\$", "").replace("$", "")
    text = text.replace("\\left", "").replace("\\right", "")
    text = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle)", "", text
    )
    # \dfrac/\tfrac -> \frac để xử lý chung cùng quy tắc dưới đây
    text = text.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    # \frac{a}{b} -> a/b, lặp để xử lý phân số lồng nhau.
    for _ in range(3):
        text = re.sub(
            r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
            r"\1/\2",
            text,
        )
    # TeX cho phép \frac83 thay vì \frac{8}{3}.
    text = re.sub(
        r"\\(?:d|t)?frac\s*([0-9a-zA-Z])\s*([0-9a-zA-Z])",
        r"\1/\2",
        text,
    )
    # \sqrt[n]{x} -> (x)**(1/n)
    text = re.sub(
        r"\\sqrt\s*\[([^\]]*)\]\s*\{([^{}]*)\}",
        r"(\2)**(1/(\1))",
        text,
    )
    # \sqrt{x} -> sqrt(x), lặp để xử lý căn lồng nhau
    for _ in range(3):
        text = re.sub(
            r"\\sqrt\s*\{([^{}]*)\}",
            r"sqrt(\1)",
            text,
        )
    # \sqrt7 -> sqrt(7) (viết tắt không dùng ngoặc nhọn)
    text = re.sub(
        r"\\sqrt\s*([0-9a-zA-Z])",
        r"sqrt(\1)",
        text,
    )
    # Bỏ điều kiện miền kèm theo ở cuối, ví dụ "b-1\;(b\neq 1)".
    # Điều kiện không làm thay đổi đáp án, chỉ bổ sung ràng buộc.
    text = re.sub(
        r"\(\s*[^()]*(?:\\(?:neq|ne|geq|leq|ge|le|gt|lt)|[<>]=?)[^()]*\)\s*$",
        "",
        text,
    )
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\\[,;:! ]", "", text)
    text = re.sub(r"\s+", "", text)
    text = text.strip(".")
    return text.lower()
