"""Builder cho nhóm giải tích: đạo hàm, tích phân, giới hạn."""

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

_DERIVATIVE_PATTERNS = (
    re.compile(
        r"đạo\s+hàm(?:\s+cấp\s+(\d+))?\s+(?:của\s+)?(?:hàm\s+số\s+)?(?:y\s*=\s*)?(.+?)(?:\s+tại\s+|\s+theo\s+|$)",
        re.IGNORECASE,
    ),
    re.compile(r"tính\s+dy\s*/\s*dx\s*(?:của\s+)?(.+)$", re.IGNORECASE),
)
_INTEGRAL_PATTERNS = (
    re.compile(
        r"tích\s+phân(?:\s+xác\s+định)?\s+(?:của\s+)?(?:hàm\s+số\s+)?(.+?)(?:\s+từ\s+|\s+dx\b|$)",
        re.IGNORECASE,
    ),
    re.compile(r"nguyên\s+hàm\s+(?:của\s+)?(.+?)(?:\s+dx\b|$)", re.IGNORECASE),
)
_LIMIT_PATTERNS = (
    re.compile(r"giới\s+hạn\s+(?:của\s+)?(.+?)\s+khi\s+", re.IGNORECASE),
    re.compile(r"lim\s*\(?\s*(.+?)\s*\)?\s*(?:khi|x\s*(?:→|->))", re.IGNORECASE),
)


def _var_for(expr: sp.Expr, question: str) -> sp.Symbol | None:
    match = re.search(r"(?:theo|biến)\s+([a-zA-Z])", question, flags=re.IGNORECASE)
    if match:
        symbol = sp.Symbol(match.group(1))
        return symbol if symbol in expr.free_symbols else None
    for name in ("x", "t", "y", "z"):
        symbol = sp.Symbol(name)
        if symbol in expr.free_symbols:
            return symbol
    if len(expr.free_symbols) == 1:
        return next(iter(expr.free_symbols))
    return None


def _extract(raw: str, patterns: tuple[re.Pattern, ...]) -> str:
    for pattern in patterns:
        match = pattern.search(raw)
        if match:
            return match.group(1).strip(" .;:?!")
    return ""


def _derivative(question: str) -> dict | None:
    text = normalize_text(question)
    match = None
    order = 1
    for pattern in _DERIVATIVE_PATTERNS:
        match = pattern.search(text)
        if match:
            groups = match.groups()
            if groups and groups[0] and groups[0].isdigit():
                order = int(groups[0])
            break
    if not match:
        return None
    raw = match.group(match.lastindex or 1).strip(" .;:?!")
    expr = parse_expr(raw)
    if expr is None:
        return None
    symbol = _var_for(expr, text)
    if symbol is None:
        return None
    result = sp.diff(expr, symbol, order)
    result = sp.simplify(result)
    order_label = f" cấp {order}" if order > 1 else ""
    if order > 1:
        derivative_symbol = f"f^{{({order})}}"
        derivative_operator = rf"\frac{{d^{{{order}}}}}{{d{latex(symbol)}^{{{order}}}}}"
    else:
        derivative_symbol = "f'"
        derivative_operator = rf"\frac{{d}}{{d{latex(symbol)}}}"
    return make_solution(
        topic="calculus",
        topic_label="Giải tích",
        title=f"Tính đạo hàm{order_label}",
        steps=[
            step(
                order=1,
                title="Xác định hàm số và biến",
                body=f"Lấy đạo hàm{order_label} của hàm số theo biến {latex(symbol)}.",
                math=[rf"f({latex(symbol)}) = {latex(expr)}"],
                concept="Đạo hàm",
                hints=["(xⁿ)' = n·xⁿ⁻¹", "(sin x)' = cos x", "(eˣ)' = eˣ"],
            ),
            step(
                order=2,
                title="Áp dụng quy tắc đạo hàm",
                body="Dùng các quy tắc tổng, tích, thương và hàm hợp.",
                math=[rf"{derivative_operator}\left({latex(expr)}\right)"],
                kind="derive",
            ),
            step(
                order=3,
                title="Rút gọn kết quả",
                body="Rút gọn biểu thức đạo hàm.",
                math=[rf"{derivative_symbol}({latex(symbol)}) = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Đạo hàm{order_label} của hàm số là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=rf"{derivative_symbol}({latex(symbol)}) = {latex(result)}.",
    )


def _integral(question: str) -> dict | None:
    text = normalize_text(question)
    raw = _extract(text, _INTEGRAL_PATTERNS)
    if not raw:
        return None
    expr = parse_expr(raw)
    if expr is None:
        return None
    symbol = _var_for(expr, text)
    if symbol is None:
        return None
    bounds = re.search(
        r"từ\s+(-?[\w./]+)\s+(?:đến|tới)\s+(-?[\w./]+)", text, flags=re.IGNORECASE
    )
    if bounds:
        low = parse_expr(bounds.group(1))
        high = parse_expr(bounds.group(2))
        if low is None or high is None:
            return None
        result = sp.integrate(expr, (symbol, low, high))
        antiderivative = sp.integrate(expr, symbol)
        return make_solution(
            topic="calculus",
            topic_label="Giải tích",
            title="Tính tích phân xác định",
            steps=[
                step(
                    order=1,
                    title="Xác định tích phân",
                    body="Xác định hàm số, biến và hai cận.",
                    math=[rf"\int_{{{latex(low)}}}^{{{latex(high)}}} {latex(expr)}\,d{latex(symbol)}"],
                    concept="Tích phân xác định",
                ),
                step(
                    order=2,
                    title="Tìm nguyên hàm",
                    body="Tìm một nguyên hàm của hàm số dưới dấu tích phân.",
                    math=[rf"\int {latex(expr)}\,d{latex(symbol)} = {latex(antiderivative)} + C"],
                    kind="derive",
                ),
                step(
                    order=3,
                    title="Thay cận",
                    body="Áp dụng công thức Newton–Leibniz: F(b) − F(a).",
                    math=[
                        rf"\left.{latex(antiderivative)}\right|_{{{latex(low)}}}^{{{latex(high)}}} = {latex(result)}"
                    ],
                    kind="calculate",
                ),
                step(
                    order=4,
                    title="Kết luận",
                    body=f"Giá trị tích phân là {nice_number(result)}.",
                    kind="conclusion",
                ),
            ],
            conclusion=rf"\int_{{{latex(low)}}}^{{{latex(high)}}} {latex(expr)}\,d{latex(symbol)} = {latex(result)}.",
        )
    antiderivative = sp.integrate(expr, symbol)
    return make_solution(
        topic="calculus",
        topic_label="Giải tích",
        title="Tìm nguyên hàm",
        steps=[
            step(
                order=1,
                title="Xác định nguyên hàm",
                body=f"Tìm nguyên hàm của hàm số theo biến {latex(symbol)}.",
                math=[rf"\int {latex(expr)}\,d{latex(symbol)}"],
                concept="Nguyên hàm",
            ),
            step(
                order=2,
                title="Áp dụng quy tắc nguyên hàm",
                body="Dùng các nguyên hàm cơ bản và tính chất tuyến tính.",
                math=[rf"\int {latex(expr)}\,d{latex(symbol)} = {latex(antiderivative)} + C"],
                kind="calculate",
            ),
            step(
                order=3,
                title="Kết luận",
                body="Đừng quên hằng số tích phân C.",
                math=[rf"F({latex(symbol)}) = {latex(antiderivative)} + C"],
                kind="conclusion",
            ),
        ],
        conclusion=rf"\int {latex(expr)}\,d{latex(symbol)} = {latex(antiderivative)} + C.",
    )


def _limit(question: str) -> dict | None:
    text = normalize_text(question)
    raw = _extract(text, _LIMIT_PATTERNS)
    if not raw:
        return None
    expr = parse_expr(raw)
    if expr is None:
        return None
    symbol = _var_for(expr, text)
    if symbol is None:
        return None
    point_match = re.search(
        r"(?:tiến\s+tới|dần\s+tới|→|->)\s*([^\s,.;]+)", text, flags=re.IGNORECASE
    )
    if not point_match:
        return None
    point = parse_expr(point_match.group(1))
    if point is None:
        return None
    try:
        result = sp.limit(expr, symbol, point)
    except Exception:  # noqa: BLE001
        return None
    return make_solution(
        topic="calculus",
        topic_label="Giải tích",
        title="Tính giới hạn",
        steps=[
            step(
                order=1,
                title="Xác định giới hạn",
                body=f"Tính giới hạn của biểu thức khi {latex(symbol)} tiến tới {latex(point)}.",
                math=[rf"\lim_{{{latex(symbol)} \to {latex(point)}}} {latex(expr)}"],
                concept="Giới hạn",
            ),
            step(
                order=2,
                title="Khử dạng không xác định (nếu có)",
                body=(
                    "Thay giá trị vào biểu thức. Nếu gặp dạng 0/0 hoặc ∞/∞, "
                    "rút gọn hoặc dùng quy tắc phù hợp trước khi kết luận."
                ),
                kind="derive",
            ),
            step(
                order=3,
                title="Kết luận",
                body=f"Giới hạn bằng {nice_number(result)}.",
                math=[rf"\lim_{{{latex(symbol)} \to {latex(point)}}} {latex(expr)} = {latex(result)}"],
                kind="conclusion",
            ),
        ],
        conclusion=f"Giới hạn cần tìm là {nice_number(result)}.",
    )


def build(question: str) -> dict | None:
    return _derivative(question) or _integral(question) or _limit(question)
