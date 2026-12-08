"""Builder cho nhóm số học / tính giá trị biểu thức."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    parse_expr,
    step,
)

_PREFIX_RE = re.compile(
    r"^\s*(?:hãy\s+)?(?:tính|tính\s+giá\s+trị(?:\s+của)?|giá\s+trị(?:\s+của)?|"
    r"kết\s+quả(?:\s+của)?|thực\s+hiện\s+phép\s+tính)\s*[::]?\s*",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*%\s*(?:của|of)\s*(\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)
_SIMPLE_CHARS_RE = re.compile(r"^[0-9+\-*/^().,\s√πe]+$")


def _to_number(text: str) -> sp.Expr | None:
    return parse_expr(text.replace(",", "."))


def _percent_solution(question: str) -> dict | None:
    match = _PERCENT_RE.search(normalize_text(question))
    if not match:
        return None
    percent = _to_number(match.group(1))
    total = _to_number(match.group(2))
    if percent is None or total is None:
        return None
    value = sp.simplify(percent * total / 100)
    return make_solution(
        topic="arithmetic",
        topic_label="Số học",
        title="Tính phần trăm của một số",
        steps=[
            step(
                order=1,
                title="Xác định bài toán",
                body=(
                    f"Cần tính {nice_number(percent)}% của {nice_number(total)}. "
                    "Muốn vậy, lấy số phần trăm chia 100 rồi nhân với số đã cho."
                ),
                math=[rf"{latex(percent)}\%\times {latex(total)}"],
                concept="Phần trăm",
                hints=["p% của N = (p : 100) × N"],
            ),
            step(
                order=2,
                title="Thay số và tính",
                body="Chia 100 rồi nhân với giá trị ban đầu.",
                math=[
                    rf"\frac{{{latex(percent)}}}{{100}}\times {latex(total)} = {latex(value)}"
                ],
                kind="calculate",
            ),
            step(
                order=3,
                title="Kết luận",
                body=f"Vậy {nice_number(percent)}% của {nice_number(total)} bằng {nice_number(value)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"{nice_number(percent)}% của {nice_number(total)} = {nice_number(value)}.",
    )


def _arithmetic_solution(question: str) -> dict | None:
    text = normalize_text(question)
    text = _PREFIX_RE.sub("", text)
    text = re.sub(r"^(?:biểu\s+thức|phép\s+tính)\s*[::]?\s*", "", text, flags=re.I)
    text = text.strip(" .;:?!")
    if not text or "=" in text:
        return None
    if not _SIMPLE_CHARS_RE.match(text):
        return None
    if not re.search(r"\d", text):
        return None
    expr = parse_expr(text)
    if expr is None or expr.free_symbols:
        return None
    value = sp.simplify(expr)
    if not value.is_number:
        return None
    exact = nice_number(value)
    decimal = ""
    try:
        if not value.is_Integer and not value.is_Rational:
            decimal = sp.sstr(sp.N(value, 8))
    except Exception:  # noqa: BLE001
        decimal = ""
    math_lines = [latex(expr)]
    if decimal and decimal != exact:
        math_lines.append(rf"{latex(expr)} \approx {decimal}")
    return make_solution(
        topic="arithmetic",
        topic_label="Số học",
        title="Tính giá trị biểu thức",
        steps=[
            step(
                order=1,
                title="Biểu thức cần tính",
                body="Áp dụng thứ tự ưu tiên: ngoặc → luỹ thừa/căn → nhân/chia → cộng/trừ.",
                math=math_lines,
                concept="Thứ tự thực hiện phép tính",
                hints=["Tính trong ngoặc trước", "Nhân/chia trước, cộng/trừ sau"],
            ),
            step(
                order=2,
                title="Thực hiện phép tính",
                body="Rút gọn biểu thức bằng số học chính xác.",
                math=[rf"{latex(expr)} = {latex(value)}"],
                kind="calculate",
            ),
            step(
                order=3,
                title="Kết luận",
                body=f"Giá trị của biểu thức là {exact}"
                + (f" (≈ {decimal})" if decimal and decimal != exact else "")
                + ".",
                kind="conclusion",
            ),
        ],
        conclusion=f"Biểu thức có giá trị {exact}"
        + (f" ≈ {decimal}" if decimal and decimal != exact else "")
        + ".",
    )


def build(question: str) -> dict | None:
    return _percent_solution(question) or _arithmetic_solution(question)
