"""Chuẩn hoá đề bài và các tiện ích định dạng dùng chung cho step builder."""

from __future__ import annotations

import re
from typing import Any

import sympy as sp

# Ký tự Unicode thường gặp trong đề tiếng Việt / copy từ web.
_SUPERSCRIPT = {
    "⁰": "0",
    "¹": "1",
    "²": "2",
    "³": "3",
    "⁴": "4",
    "⁵": "5",
    "⁶": "6",
    "⁷": "7",
    "⁸": "8",
    "⁹": "9",
    "⁻": "-",
}
_SUBSCRIPT = {
    "₀": "0",
    "₁": "1",
    "₂": "2",
    "₃": "3",
    "₄": "4",
    "₅": "5",
    "₆": "6",
    "₇": "7",
    "₈": "8",
    "₉": "9",
}
_SYMBOL_MAP = {
    "−": "-",
    "–": "-",
    "—": "-",
    "×": "*",
    "·": "*",
    "⋅": "*",
    "÷": "/",
    "√": "sqrt",
    "∛": "cbrt",
    "π": "pi",
    "∞": "oo",
    "≤": "<=",
    "≥": ">=",
    "≠": "!=",
    "±": "+/-",
    "½": "1/2",
    "⅓": "1/3",
    "¼": "1/4",
    "¾": "3/4",
    "⅔": "2/3",
}


def normalize_text(text: str) -> str:
    """Chuẩn hoá Unicode nhưng giữ nguyên nội dung câu chữ."""
    value = str(text or "")
    for sup, digit in _SUPERSCRIPT.items():
        value = value.replace(sup, f"^{digit}")
    # x^2^3 hiếm gặp; gộp dấu ^ liên tiếp do superscript tạo ra.
    value = re.sub(r"\^(\d)\^", r"^\1", value)
    for sub, digit in _SUBSCRIPT.items():
        value = value.replace(sub, digit)
    for old, new in _SYMBOL_MAP.items():
        value = value.replace(old, new)
    value = value.replace("\u00a0", " ")
    return re.sub(r"\s+", " ", value).strip()


def strip_instruction(text: str) -> str:
    """Bỏ cụm yêu cầu để còn lại biểu thức/phương trình."""
    value = normalize_text(text)
    value = re.sub(
        r"^\s*(?:hãy\s+)?(?:giải|tìm\s+(?:tất\s+cả\s+)?(?:các\s+)?nghiệm)"
        r"(?:\s+(?:bất\s+)?phương\s+trình)?(?:\s+sau)?\s*[::]?\s*",
        "",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(
        r"^\s*(?:cho|cho\s+biết)\s+(?:bất\s+)?phương\s+trình\s*[::]?\s*",
        "",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(
        r"\s*(?:với\s+điều\s+kiện|trên\s+tập\s+số\s+thực|trên\s+ℝ|trên\s+R)\s*$",
        "",
        value,
        flags=re.IGNORECASE,
    )
    return value.strip(" .;:")


_MATH_CHARS = r"0-9A-Za-z_+\-*/^().,\s√π∞"


def extract_equations(text: str) -> list[str]:
    """Tách các phương trình dạng ``vế_trái = vế_phải`` khỏi đề bài.

    Chỉ nhận chuỗi ký tự toán học; trả list rỗng nếu không thấy dấu ``=``.
    """
    value = strip_instruction(text)
    # Chuẩn hoá dấu bằng trong LaTeX.
    value = value.replace("\\le", "<=").replace("\\ge", ">=")
    candidates: list[str] = []
    # Tìm từng cụm quanh dấu '='. Dùng ký tự toán để tránh nuốt cả câu chữ.
    pattern = re.compile(rf"([{_MATH_CHARS}]+?)\s*=\s*([{_MATH_CHARS}]+)")
    for match in pattern.finditer(value):
        left = match.group(1).strip()
        right = match.group(2).strip()
        # Cắt phần chữ dính ở đầu vế trái (ví dụ "phương trình x^2").
        left = re.sub(r"^[^0-9A-Za-z(√π]*", "", left)
        left = re.split(r"\s{2,}", left)[-1]
        # Bỏ các từ nối tiếng Việt còn sót.
        left = re.sub(
            r"^(?:của|và|hoặc|thì|ta|được|nghiệm)\s+", "", left, flags=re.IGNORECASE
        )
        left = re.sub(r"^[a-zA-ZÀ-ỹ]+\s+(?=[0-9(√π])", "", left)
        if not re.search(r"[0-9A-Za-z]", left) or not re.search(
            r"[0-9A-Za-z]", right
        ):
            continue
        candidates.append(f"{left} = {right}")
    # Loại trùng, giữ thứ tự.
    return list(dict.fromkeys(candidates))


def parse_expr(raw: str) -> sp.Expr | None:
    """Parse biểu thức an toàn; trả ``None`` khi không chắc chắn."""
    from ai_engine.math_tools.engine import safe_parse

    return safe_parse(normalize_text(raw))


def parse_equation(raw: str) -> tuple[sp.Expr, sp.Expr] | None:
    """Tách ``a = b`` thành hai biểu thức SymPy."""
    value = normalize_text(raw)
    if "=" not in value:
        return None
    left, right = value.split("=", 1)
    lhs = parse_expr(left)
    rhs = parse_expr(right)
    if lhs is None or rhs is None:
        return None
    return lhs, rhs


def latex(value: Any) -> str:
    """Chuyển giá trị SymPy sang LaTeX để frontend render bằng KaTeX."""
    try:
        text = sp.latex(value)
    except Exception:  # noqa: BLE001
        text = str(value)
    return (
        text.replace("\\left", "")
        .replace("\\right", "")
        .replace("\\cdot", "\\cdot ")
        .strip()
    )


def plain(value: Any) -> str:
    """Chuỗi dễ đọc cho phần kết luận (không phải LaTeX)."""
    try:
        text = sp.sstr(sp.simplify(value))
    except Exception:  # noqa: BLE001
        text = str(value)
    return text.replace("**", "^").replace("*", "·")


def nice_number(value: Any) -> str:
    """Số gọn: ưu tiên phân số chính xác, kèm số thập phân khi khác."""
    try:
        expr = sp.nsimplify(value)
    except Exception:  # noqa: BLE001
        expr = value
    if isinstance(expr, sp.Integer):
        return str(expr)
    # Bội số của π: hiển thị dạng 9π thay vì 28.2743.
    try:
        if expr.has(sp.pi):
            coefficient = sp.simplify(expr / sp.pi)
            if coefficient.is_rational and coefficient != 0:
                if coefficient == 1:
                    return "π"
                if coefficient == -1:
                    return "-π"
                return f"{sp.sstr(coefficient)}π"
    except Exception:  # noqa: BLE001
        pass
    try:
        if expr.is_rational and not isinstance(expr, sp.Integer):
            return sp.sstr(expr)
    except Exception:  # noqa: BLE001
        pass
    try:
        decimal = sp.N(expr, 6)
        return sp.sstr(decimal)
    except Exception:  # noqa: BLE001
        return sp.sstr(expr)


_STEP_PREFIX_RE = re.compile(
    r"^\s*(?:bước|step)\s*\d+\s*[:.)\-–]?\s*", re.IGNORECASE
)


def clean_step_title(title: str) -> str:
    """Bỏ tiền tố ``Bước N:`` để frontend không in lặp ``Bước N: Bước N``."""
    return _STEP_PREFIX_RE.sub("", str(title or "")).strip()


def step(
    *,
    order: int,
    title: str,
    body: str,
    math: list[str] | None = None,
    kind: str = "derive",
    concept: str = "",
    hints: list[str] | None = None,
    emphasis: list[str] | None = None,
) -> dict:
    """Tạo một bước theo hợp đồng ``solution.steps[]``.

    ``emphasis`` là các đoạn LaTeX cần tô đỏ để cảnh báo chỗ dễ sai
    (ví dụ ``(-5)^2``). Frontend tự chèn màu khi render KaTeX.
    """
    return {
        "id": f"s{order}",
        "order": order,
        "title": clean_step_title(title),
        "body": body,
        "math": list(math or []),
        "kind": kind,
        "concept": concept,
        "hints": list(hints or []),
        "emphasis": list(emphasis or []),
    }


def make_solution(
    *,
    topic: str,
    topic_label: str,
    title: str,
    steps: list[dict],
    conclusion: str,
    source: str = "sympy",
    graph: dict | None = None,
    shortcuts: list[str] | None = None,
    visualizations: list[dict] | None = None,
) -> dict:
    """Đóng gói lời giải theo hợp đồng thống nhất với frontend."""
    return {
        "topic": topic,
        "topic_label": topic_label,
        "title": title,
        "source": source,
        "steps": steps,
        "conclusion": conclusion,
        "graph": graph,
        "shortcuts": list(shortcuts or []),
        "visualizations": list(visualizations or []),
    }


def graph_payload(
    expr: sp.Expr,
    symbol: sp.Symbol,
    points: list[tuple[float, float, str]],
    x_range: tuple[float, float] | None = None,
) -> dict:
    """Đóng gói dữ liệu đồ thị cho ``GraphCanvas`` của frontend.

    ``points`` là các điểm cần đánh dấu (đỉnh, nghiệm...). Nếu không truyền
    ``x_range`` thì chọn khoảng bao quanh các điểm, tối thiểu 12 đơn vị.
    """
    if x_range is None:
        if points:
            xs = [point[0] for point in points]
            low, high = min(xs), max(xs)
            span = max(high - low, 6.0)
            center = (low + high) / 2
            x_range = (center - span, center + span)
        else:
            x_range = (-6.0, 6.0)
    left, right = float(x_range[0]), float(x_range[1])
    if not (left < right):
        left, right = -6.0, 6.0

    samples: list[list[float]] = []
    steps = 240
    for index in range(steps + 1):
        x_value = left + (right - left) * index / steps
        try:
            y_value = float(expr.subs(symbol, x_value))
        except Exception:  # noqa: BLE001
            continue
        if not (abs(y_value) < 1e6):
            continue
        samples.append([round(x_value, 4), round(y_value, 4)])

    finite = [point[1] for point in samples]
    if finite:
        low, high = min(finite), max(finite)
        padding = max((high - low) * 0.15, 1.0)
        y_range = [round(low - padding, 3), round(high + padding, 3)]
    else:
        y_range = [-10.0, 10.0]

    return {
        "expression": sp.sstr(expr).replace("**", "^"),
        "x_range": [round(left, 3), round(right, 3)],
        "y_range": y_range,
        "samples": samples,
        "points": [
            {"x": round(float(x_value), 4), "y": round(float(y_value), 4), "label": label}
            for x_value, y_value, label in points
        ],
    }
