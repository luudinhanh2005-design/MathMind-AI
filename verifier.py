"""Kiểm chứng đáp án bằng SymPy.

Nguyên tắc: **thà báo ``unverified`` còn hơn báo ``failed`` sai**. Chỉ kết luận
``failed`` khi đã chắc chắn trích được phương trình, chắc chắn parse được đáp án
và phép thế cho kết quả khác 0 rõ ràng.

Ba trạng thái:

- ``verified``: đáp án thay vào phương trình/hệ đều thỏa mãn.
- ``failed``: đáp án chắc chắn không thỏa mãn (hoặc là nghiệm ngoại lai).
- ``unverified``: không đủ chắc chắn để kết luận (bài đếm, hình học, chứng minh,
  đề không phải dạng giải phương trình, đáp án có tham số, ...).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeoutError
from dataclasses import dataclass, field
from pathlib import Path

import sympy

from config import (
    BASE_DIR,
    VERIFY_ENABLED,
    VERIFY_MODE,
    VERIFY_TIMEOUT,
    VERIFY_WORKER,
)
from math_utils import answers_equivalent, normalize_answer

STATUS_VERIFIED = "verified"
STATUS_FAILED = "failed"
STATUS_UNVERIFIED = "unverified"

_SYMPY_LOCALS = {
    "sqrt": sympy.sqrt,
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "cot": sympy.cot,
    "sec": sympy.sec,
    "csc": sympy.csc,
    "log": sympy.log,
    "ln": sympy.log,
    "exp": sympy.exp,
    "Abs": sympy.Abs,
    "pi": sympy.pi,
    "oo": sympy.oo,
    "E": sympy.E,
}

_FUNCTION_NAMES = (
    "sqrt",
    "sin",
    "cos",
    "tan",
    "cot",
    "sec",
    "csc",
    "log",
    "ln",
    "exp",
    "Abs",
    "pi",
    "oo",
)

# Từ khóa chỉ dẫn hợp lệ trong một yêu cầu "giải phương trình" thuần túy.
_INSTRUCTION_WORDS = {
    "giải",
    "phương",
    "trình",
    "pt",
    "tìm",
    "nghiệm",
    "của",
    "là",
    "các",
    "và",
    "hoặc",
    "hãy",
    "sau",
    "đây",
    "cho",
    "biết",
    "rằng",
    "sao",
    "thực",
    "phân",
    "biệt",
    "kép",
    "tập",
    "hợp",
    "dưới",
    "dạng",
    "viết",
    "kết",
    "quả",
    "ra",
    "bậc",
    "nhất",
    "hai",
    "ba",
    "bốn",
    "năm",
    "số",
    "dương",
    "âm",
    "nguyên",
    "thỏa",
    "mãn",
    "điều",
    "kiện",
    "xác",
    "định",
    "miền",
    "cần",
    "tất",
    "cả",
    "vào",
    "ô",
    "trống",
    "chọn",
    "đáp",
    "án",
    "đúng",
    "giúp",
    "mình",
    "với",
    "nhé",
    "có",
    "không",
    "được",
    "bằng",
    "cách",
    "bạn",
    "đầy",
    "đủ",
    "rõ",
    "ràng",
    "từng",
    "bước",
    "câu",
    "hỏi",
    "bài",
    "toán",
    "đơn",
    "giản",
    "nhanh",
    "gọn",
    "chính",
    "hệ",
    "cặp",
    "thứ",
    "tự",
    "một",
    "ẩn",
    "gồm",
    "theo",
}

# Các cụm cho thấy đáp án là đại lượng suy ra, không phải nghiệm.
_DERIVED_PATTERNS = (
    r"\bsố\s+nghiệm\b",
    r"\bbao\s+nhiêu\s+nghiệm\b",
    r"\bcó\s+bao\s+nhiêu\b",
    r"\bđếm\b",
    r"\btổng\b",
    r"\btích\b",
    r"\bhiệu\b",
    r"\bkhác\s+biệt\b",
    r"\bchênh\s+lệch\b",
    r"\blớn\s+nhất\b",
    r"\bnhỏ\s+nhất\b",
    r"\btối\s+thiểu\b",
    r"\btối\s+đa\b",
    r"\bgiá\s+trị\s+của\b",
    r"\bbao\s+nhiêu\s+(?:số|số\s+nguyên|nghiệm|giá\s+trị)\b",
    r"\btính\b",
    r"\bchứng\s+minh\b",
    r"\bbiện\s+luận\b",
    r"\bso\s+sánh\b",
)

_NO_SOLUTION = {
    "vônghiệm",
    "vônghiệmthực",
    "khôngcónghiệm",
    "khôngcónghiệmthực",
    "nosolution",
    "nosolutions",
    "emptyset",
    "∅",
}

_ALL_SOLUTIONS = {
    "vôsốnghiệm",
    "mọix",
    "mọigiátrịcủax",
    "allsolutions",
    "infinitelymanysolutions",
}

_FRAGMENT_LETTERS = set("icnbhuvmgoatd")


@dataclass
class VerificationResult:
    status: str = STATUS_UNVERIFIED
    method: str = "none"
    detail: str = ""
    retried: bool = False
    constraint_results: list[dict] = field(default_factory=list)
    checklist: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        payload = {
            "status": self.status,
            "method": self.method,
            "detail": self.detail,
            "retried": self.retried,
        }
        if self.constraint_results:
            payload["constraint_results"] = list(self.constraint_results)
        if self.checklist:
            payload["checklist"] = list(self.checklist)
        return payload


@dataclass
class _Equation:
    expr: object
    symbols: frozenset


@dataclass
class _Inequality:
    expr: object  # lhs - rhs
    op: str  # ">", "<", ">=", "<="
    symbols: frozenset


# ---------------------------------------------------------------------------
# Làm sạch LaTeX -> biểu thức SymPy
# ---------------------------------------------------------------------------
def _strip_noise(text: str) -> str:
    text = str(text)
    text = text.replace("\\$", " ")
    text = text.replace("−", "-").replace("–", "-").replace("—", "-")
    text = text.replace("×", "*").replace("÷", "/")
    text = text.replace("²", "^2").replace("³", "^3")
    text = text.replace("\u00a0", " ")
    return text


def _remove_text_blocks(text: str) -> str:
    return re.sub(
        r"\\(?:text|textrm|mathrm|operatorname|mathbf|mathit|mathbb)"
        r"\s*\{[^{}]*\}",
        " ",
        text,
    )


def _read_latex_group(text: str, start: int) -> tuple[str, int] | None:
    """Đọc đối số LaTeX: nhóm ``{...}`` cân bằng hoặc một token đơn."""
    index = start
    while index < len(text) and text[index].isspace():
        index += 1
    if index >= len(text):
        return None
    if text[index] == "{":
        depth = 0
        for cursor in range(index, len(text)):
            char = text[cursor]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return text[index + 1 : cursor], cursor + 1
        return None
    if text[index].isalnum():
        return text[index], index + 1
    return None


def _replace_nth_root(expr: str) -> str:
    pattern = re.compile(r"\\sqrt\s*\[([^\]]*)\]\s*")
    while True:
        match = pattern.search(expr)
        if match is None:
            return expr
        group = _read_latex_group(expr, match.end())
        if group is None:
            expr = expr[: match.start()] + " " + expr[match.end() :]
            continue
        argument, cursor = group
        index = match.group(1).strip()
        expr = (
            expr[: match.start()]
            + f"(({argument})**(1/({index})))"
            + expr[cursor:]
        )


def _replace_sqrt(expr: str) -> str:
    pattern = re.compile(r"\\sqrt(?![A-Za-z])\s*")
    while True:
        match = pattern.search(expr)
        if match is None:
            return expr
        group = _read_latex_group(expr, match.end())
        if group is None:
            expr = expr[: match.start()] + " " + expr[match.end() :]
            continue
        argument, cursor = group
        expr = expr[: match.start()] + f"sqrt({argument})" + expr[cursor:]


def _replace_frac(expr: str) -> str:
    pattern = re.compile(r"\\(?:d|t)?frac(?![A-Za-z])\s*")
    while True:
        match = pattern.search(expr)
        if match is None:
            return expr
        numerator = _read_latex_group(expr, match.end())
        denominator = (
            _read_latex_group(expr, numerator[1]) if numerator is not None else None
        )
        if numerator is None or denominator is None:
            expr = expr[: match.start()] + " " + expr[match.end() :]
            continue
        num, _ = numerator
        den, cursor = denominator
        expr = expr[: match.start()] + f"(({num})/({den}))" + expr[cursor:]


def _latex_to_expr(text: str) -> str:
    """Chuyển một vế LaTeX thành chuỗi biểu thức an toàn cho SymPy."""
    expr = _strip_noise(text)
    expr = _remove_text_blocks(expr)
    expr = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle)", " ", expr
    )
    expr = expr.replace("\\left", "").replace("\\right", "")
    expr = re.sub(r"\\[,;:!>]", " ", expr)
    expr = re.sub(r"\\(?:quad|qquad)", " ", expr)
    expr = expr.replace("&", " ")

    # Xử lý lặp để đi được vào phân số / căn lồng nhau.
    for _ in range(12):
        before = expr
        expr = _replace_nth_root(expr)
        expr = _replace_sqrt(expr)
        expr = _replace_frac(expr)
        if expr == before:
            break

    expr = expr.replace("\\cdot", "*").replace("\\times", "*").replace("\\div", "/")
    expr = expr.replace("\\pi", " pi ").replace("\\infty", " oo ")
    expr = expr.replace("\\%", "/100")
    expr = re.sub(
        r"\\(sin|cos|tan|cot|sec|csc|log|ln|exp)\b",
        r" \1 ",
        expr,
    )
    # Bỏ mọi lệnh LaTeX còn lại (không đoán bừa).
    expr = re.sub(r"\\[a-zA-Z]+", " ", expr)

    expr = expr.replace("{", "(").replace("}", ")")
    expr = expr.replace("^", "**")

    # Bảo vệ tên hàm/const trước khi thêm phép nhân ngầm.
    # Token có dạng "@0#": ký tự '@' cho phép chèn '*' phía trước (2\sqrt -> 2*),
    # còn '#' ở cuối ngăn regex tách token thành "@0*@".
    placeholders: dict[str, str] = {}
    for index, name in enumerate(_FUNCTION_NAMES):
        token = f"@{index}#"
        pattern = rf"(?<![A-Za-z]){name}(?![A-Za-z])"
        if re.search(pattern, expr):
            expr = re.sub(pattern, token, expr)
            placeholders[token] = name

    expr = re.sub(r"(?<=[0-9)])\s*(?=[A-Za-z(@])", "*", expr)
    expr = re.sub(r"(?<=[A-Za-z)])\s*(?=[A-Za-z(@])", "*", expr)

    for token, name in placeholders.items():
        expr = expr.replace(token, name)

    expr = expr.strip()
    if not expr or len(expr) > 400:
        raise ValueError("biểu thức rỗng hoặc quá dài")
    if not re.fullmatch(r"[0-9A-Za-z+\-*/(). ]+", expr):
        raise ValueError(f"ký tự không hỗ trợ: {expr[:60]}")
    return expr


def _sympify_side(text: str):
    expr = _latex_to_expr(text)
    value = sympy.sympify(expr, locals=_SYMPY_LOCALS)
    if any(len(str(symbol)) != 1 for symbol in value.free_symbols):
        raise ValueError("có ký hiệu nhiều chữ cái")
    return value


def _parse_equation_text(raw: str) -> _Equation | None:
    cleaned = _remove_text_blocks(_strip_noise(raw)).strip()
    if cleaned.count("=") != 1:
        return None
    lhs, rhs = cleaned.split("=", 1)
    try:
        expr = sympy.expand(_sympify_side(lhs) - _sympify_side(rhs))
    except Exception:  # noqa: BLE001 - cú pháp lạ: bỏ qua
        return None
    if not expr.free_symbols:
        return None
    return _Equation(expr=expr, symbols=frozenset(expr.free_symbols))


def _remove_math_segments(text: str) -> str:
    for pattern in (
        r"\$\$(.+?)\$\$",
        r"\\\[(.+?)\\\]",
        r"\\\((.+?)\\\)",
        r"\$(.+?)\$",
    ):
        text = re.sub(pattern, " ", text, flags=re.S)
    return text


def _remove_environments(text: str) -> str:
    return re.sub(
        r"\\begin\{(align\*?|aligned|cases|array|gathered)\}(.+?)"
        r"\\end\{\1\}",
        " ",
        text,
        flags=re.S,
    )


def _trim_ascii_words(span: str) -> str:
    """Bỏ các mảnh chữ Việt bị cắt do dấu (ví dụ ``nh`` trong ``trình``)."""
    tokens = span.split()
    while tokens and re.fullmatch(r"[A-Za-z]{2,}", tokens[0]):
        tokens.pop(0)
    # Mảnh một chữ cái đứng trước một từ ASCII: "i x + 1 = 2".
    while (
        len(tokens) >= 2
        and re.fullmatch(r"[A-Za-z]", tokens[0])
        and re.fullmatch(r"[A-Za-z]{2,}", tokens[1])
    ):
        tokens.pop(0)
    # "c hai x^2..." -> bỏ "c" rồi bỏ "hai".
    while (
        len(tokens) >= 2
        and len(tokens[0]) == 1
        and tokens[0].lower() in _FRAGMENT_LETTERS
        and len(tokens[1]) == 1
    ):
        tokens.pop(0)
    while tokens and re.fullmatch(r"[A-Za-z]{2,}", tokens[-1]):
        tokens.pop()
    return " ".join(tokens)


def _extract_equations(question: str) -> list[_Equation]:
    text = _strip_noise(question)
    raw_candidates: list[str] = []

    # Hệ phương trình trong môi trường align/cases.
    for match in re.finditer(
        r"\\begin\{(align\*?|aligned|cases|array|gathered)\}(.+?)"
        r"\\end\{\1\}",
        text,
        flags=re.S,
    ):
        for row in re.split(r"\\\\", match.group(2)):
            row = row.replace("&", " ").strip().rstrip(",")
            if "=" in row:
                raw_candidates.append(row)

    # Đoạn công thức trong $...$, \[...\], \(...\).
    segments: list[str] = []
    plain = _remove_environments(text)
    for pattern in (
        r"\$\$(.+?)\$\$",
        r"\\\[(.+?)\\\]",
        r"\\\((.+?)\\\)",
        r"\$(.+?)\$",
    ):
        for match in re.finditer(pattern, plain, flags=re.S):
            segments.append(match.group(1))
        plain = re.sub(pattern, " ", plain, flags=re.S)

    for segment in segments:
        for row in re.split(r"\\\\", segment):
            if "=" in row and "\\begin" not in row:
                raw_candidates.append(row)

    # Fallback cho đề viết phương trình không có $...$.
    for match in re.finditer(r"[0-9A-Za-z\\{}()\[\]+\-*/^_.=<>|, ]+", plain):
        span = _trim_ascii_words(match.group().strip())
        if "=" in span:
            raw_candidates.append(span)

    equations: list[_Equation] = []
    seen: set[str] = set()
    for candidate in raw_candidates:
        parsed = _parse_equation_text(candidate)
        if parsed is None and any(sep in candidate for sep in (",", ";")):
            # Hệ inline "x + y = 5, x - y = 1": trích TẤT CẢ phần parse được,
            # không dừng ở phần đầu tiên.
            parsed_parts: list[_Equation] = []
            for part in re.split(r"[,;]", candidate):
                parsed_part = _parse_equation_text(part)
                if parsed_part is not None:
                    parsed_parts.append(parsed_part)
            for parsed_part in parsed_parts:
                key = str(parsed_part.expr)
                if key not in seen:
                    seen.add(key)
                    equations.append(parsed_part)
            continue
        if parsed is None:
            continue
        key = str(parsed.expr)
        if key in seen:
            continue
        seen.add(key)
        equations.append(parsed)
    return equations


# ---------------------------------------------------------------------------
# Trích xuất bất phương trình
# ---------------------------------------------------------------------------
def _is_inequality_request(question: str) -> bool:
    """Đề có thực sự yêu cầu giải bất phương trình/tìm tập nghiệm không.

    Dùng để tránh nhầm điều kiện phụ ("cho x > 0") thành bài toán cần kiểm.
    """
    lower = question.lower()
    return any(
        marker in lower
        for marker in (
            "bất phương trình",
            "bat phuong trinh",
            "tập nghiệm",
            "tap nghiem",
            "nghiệm của bất",
        )
    )


def _extract_inequalities(question: str) -> list[_Inequality]:
    """Trích xuất các bất phương trình từ câu hỏi."""
    text = _strip_noise(question)
    raw_candidates: list[str] = []

    # Đoạn công thức trong $...$, \[...\], \(...\).
    segments: list[str] = []
    plain = _remove_environments(text)
    for pattern in (
        r"\$\$(.+?)\$\$",
        r"\\\[(.+?)\\\]",
        r"\\\((.+?)\\\)",
        r"\$(.+?)\$",
    ):
        for match in re.finditer(pattern, plain, flags=re.S):
            segments.append(match.group(1))
        plain = re.sub(pattern, " ", plain, flags=re.S)

    for segment in segments:
        for row in re.split(r"\\\\", segment):
            # Kiểm tra có dấu bất phương trình
            if any(op in row for op in (">", "<", "≥", "≤", "\\ge", "\\le", "\\gt", "\\lt")):
                raw_candidates.append(row)

    # Fallback: đề viết chữ thường, không có $...$. Chỉ bật khi đề thật sự
    # yêu cầu giải bất phương trình, tránh bắt nhầm điều kiện phụ.
    if not raw_candidates and _is_inequality_request(question):
        for match in re.finditer(
            r"([0-9A-Za-z]+(?:\s*[\-+*/^()]\s*[0-9A-Za-z]+)*)\s*"
            r"(>=|<=|>|<)\s*"
            r"([0-9A-Za-z]+(?:\s*[\-+*/^()]\s*[0-9A-Za-z]+)*)",
            plain,
        ):
            raw_candidates.append(match.group(0))

    inequalities: list[_Inequality] = []
    seen: set[str] = set()
    for candidate in raw_candidates:
        parsed = _parse_inequality_text(candidate)
        if parsed is None:
            continue
        key = str(parsed.expr) + parsed.op
        if key in seen:
            continue
        seen.add(key)
        inequalities.append(parsed)
    return inequalities


def _parse_inequality_text(raw: str) -> _Inequality | None:
    """Parse một bất phương trình thành biểu thức SymPy."""
    cleaned = _remove_text_blocks(_strip_noise(raw)).strip()
    # Chuẩn hóa các ký hiệu bất phương trình LaTeX
    cleaned = cleaned.replace("\\ge", ">=").replace("\\leq", "<=").replace("\\le", "<=")
    cleaned = cleaned.replace("\\gt", ">").replace("\\lt", "<")

    # Tìm vị trí của dấu bất phương trình (ưu tiên >= và <= trước > và <)
    match = re.search(r"(>=|<=|>|<)", cleaned)
    if not match:
        return None

    op = match.group(1)
    pos = match.start()
    lhs = cleaned[:pos].strip()
    rhs = cleaned[pos + len(op):].strip()

    try:
        lhs_expr = _sympify_side(lhs)
        rhs_expr = _sympify_side(rhs)
    except Exception:
        return None

    if not lhs_expr.free_symbols:
        return None

    # Tạo biểu thức bất phương trình: lhs - rhs
    diff = sympy.expand(lhs_expr - rhs_expr)
    symbols = frozenset(diff.free_symbols)

    if len(symbols) != 1:
        return None

    return _Inequality(expr=diff, op=op, symbols=symbols)


# ---------------------------------------------------------------------------
# Nhận diện yêu cầu và đọc đáp án
# ---------------------------------------------------------------------------
def _compact(text: str) -> str:
    return normalize_answer(_strip_noise(text))


def _is_no_solution(answer: str) -> bool:
    return _compact(answer) in _NO_SOLUTION


def _is_all_solutions(answer: str) -> bool:
    return _compact(answer) in _ALL_SOLUTIONS


def _is_system_request(question: str) -> bool:
    text = question.lower()
    return "giải hệ" in text or re.search(
        r"\bcặp\s+thứ\s+tự\b.*\bhệ\b", text
    ) is not None


def _verify_vieta(
    question: str,
    equations: list[_Equation],
    answer: str,
) -> VerificationResult | None:
    """Kiểm "tổng/tích các nghiệm" qua hệ thức Vi-et (chỉ khi chắc chắn).

    Trả về ``None`` khi không chắc thuộc dạng này, để verifier tiếp tục
    các nhánh khác thay vì vô tình khẳng định sai.
    """
    text = question.lower()
    wants_sum = "tổng" in text
    wants_product = "tích" in text
    if not wants_sum and not wants_product:
        return None
    if len(equations) != 1:
        return None
    equation = equations[0]
    if len(equation.symbols) != 1:
        return None
    symbol = next(iter(equation.symbols))
    try:
        poly = sympy.Poly(equation.expr, symbol)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 2:
        return None
    coeffs = poly.all_coeffs()
    if len(coeffs) != 3:
        return None
    a, b, c = coeffs
    if a == 0:
        return None
    expected = -b / a if wants_sum else c / a
    try:
        answer_number = _parse_value(answer)
    except Exception:  # noqa: BLE001
        return None
    try:
        difference = sympy.simplify(answer_number - expected)
        if difference == 0:
            return VerificationResult(
                STATUS_VERIFIED,
                "sympy_vieta",
                "Tổng/tích các nghiệm đúng qua hệ thức Vi-et (bậc hai).",
            )
        try:
            if abs(float(difference)) > 1e-6:
                return VerificationResult(
                    STATUS_FAILED,
                    "sympy_vieta",
                    "Đáp án không khớp hệ thức Vi-et (bậc hai).",
                )
        except (TypeError, ValueError):
            pass
        return None
    except Exception:  # noqa: BLE001
        return None


def _verify_root_count(
    question: str,
    equations: list[_Equation],
    answer: str,
) -> VerificationResult | None:
    """Kiểm "có bao nhiêu nghiệm" của phương trình bậc hai qua biệt thức Δ.

    Trả ``verified``/``failed`` chỉ với Δ > 0 / = 0 / < 0 và đáp án là số nguyên.
    """
    text = question.lower()
    if not re.search(r"(số\s+nghiệm|bao\s+nhiêu\s+nghiệm)", text):
        return None
    if len(equations) != 1:
        return None
    equation = equations[0]
    if len(equation.symbols) != 1:
        return None
    symbol = next(iter(equation.symbols))
    try:
        poly = sympy.Poly(equation.expr, symbol)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 2:
        return None
    a, b, c = poly.all_coeffs()
    if a == 0:
        return None
    discriminant = b * b - 4 * a * c
    if discriminant > 0:
        expected = 2
    elif discriminant == 0:
        expected = 1
    else:
        expected = 0

    try:
        answer_number = _parse_value(answer)
    except Exception:  # noqa: BLE001
        return None
    if answer_number.free_symbols:
        return None
    try:
        if sympy.simplify(answer_number - expected) == 0:
            return VerificationResult(
                STATUS_VERIFIED,
                "sympy_discriminant",
                f"Δ = {sympy.sstr(discriminant)}: phương trình có {expected} nghiệm.",
            )
        return VerificationResult(
            STATUS_FAILED,
            "sympy_discriminant",
            f"Δ = {sympy.sstr(discriminant)}: phương trình có {expected} nghiệm, "
            f"không phải {sympy.sstr(answer_number)}.",
        )
    except Exception:  # noqa: BLE001
        return None


def _leftover_words(question: str) -> list[str]:
    text = _strip_noise(question)
    text = _remove_environments(text)
    text = _remove_math_segments(text)
    text = re.sub(r"\\[a-zA-Z]+", " ", text)
    leftovers: list[str] = []
    for word in re.findall(r"\w+", text.lower()):
        if len(word) <= 1 or any(char.isdigit() for char in word):
            continue
        if word in _INSTRUCTION_WORDS:
            continue
        leftovers.append(word)
    return leftovers


def _is_derived_quantity(question: str) -> bool:
    text = question.lower()
    return any(re.search(pattern, text) for pattern in _DERIVED_PATTERNS)


# Cụm cho thấy đáp án là **đại lượng suy ra** (tổng/hiệu/khoảng cách…),
# không phải giá trị của ẩn. Danh sách này hẹp và chỉ dùng để quyết định
# *bỏ qua*, khác `_DERIVED_PATTERNS` (dùng khi chấm điểm, nên rất rộng).
_DERIVED_ANSWER_PATTERNS = (
    r"\bsố\s+nghiệm\b",
    r"\bbao\s+nhiêu\s+nghiệm\b",
    r"\bđếm\b",
    r"\btổng\b(?!\s*quát)",
    # "diện tích", "thể tích", "phân tích" không phải phép nhân lấy tích.
    r"(?<!diện\s)(?<!thể\s)(?<!phân\s)\btích\b(?!\s+phân)",
    # "ký hiệu" trong đề hình học không phải phép trừ.
    r"(?<!ký\s)\bhiệu\b",
    r"\bkhác\s+biệt\b",
    r"khoảng\s+cách",
    r"chênh\s+lệch",
    r"cách\s+(?:điểm|đường\s+thẳng|gốc\s+toạ\s+độ|gốc\s+tọa\s+độ|nhau)",
    r"bao\s+nhiêu\s+đơn\s+vị",
    r"\bbao\s+nhiêu\s+số\b",
)

_ASKED_EXPRESSION_RE = re.compile(
    r"(?:giá\s+trị\s+của\s+\$?\s*(?P<first>[^$?]{1,40}?)\s*\$?\s+là"
    r"|\$\s*(?P<second>[^$]{1,40}?)\s*\$\s+là)\s+(?:bao\s+nhiêu|gì)\b"
    r"|tìm\s+giá\s+trị\s+của\s+\$?(?P<third>[^$?,]{1,40}?)\$?(?=[\s,?.]|$)",
    flags=re.IGNORECASE,
)

_MATH_OPERATOR_RE = re.compile(r"[+\-*/·×^]|\b(?:cộng|trừ|nhân|chia)\b")


# Số từ nội dung tối đa của một đề "thuần" phương trình/bất phương trình.
_THIN_QUESTION_MAX_WORDS = 12
_DISPLAY_MATH_RE = re.compile(r"\\\[|\$\$")


def is_thin_question(question: str, max_words: int = _THIN_QUESTION_MAX_WORDS) -> bool:
    """Đề có phải một bài ngắn, gần như chỉ có công thức?

    Đếm từ nội dung còn lại sau khi bỏ mệnh đề lệnh và khối công thức
    (`_leftover_words`). Đề có khối công thức lớn (`\\[ … \\]` hoặc `$$ … $$`)
    luôn bị coi là bài ghép, vì thường chứa nhiều ý trong một câu.

    Dùng để builder theo từ khoá (bậc hai, hàm số, xác suất) **bỏ qua** bài
    word problem dài, thay vì giải một mảnh nhỏ của bài.
    """
    text = str(question or "")
    if not text:
        return False
    if _DISPLAY_MATH_RE.search(text):
        return False
    return len(_leftover_words(question)) <= max_words


def asks_derived_quantity(question: str) -> bool:
    """Đề có hỏi đại lượng suy ra (tổng, hiệu, khoảng cách, biểu thức theo nghiệm)?

    Dùng để solver tất định **bỏ qua**, thay vì trả nghiệm hoặc giá trị trung
    gian cho một câu hỏi khác. Chỉ trả ``True`` khi dấu hiệu rõ ràng:
    "giá trị của $x$ là gì" không tính, vì đó là câu hỏi tìm ẩn bình thường.
    """
    text = str(question or "").lower()
    if not text:
        return False
    if any(re.search(pattern, text) for pattern in _DERIVED_ANSWER_PATTERNS):
        return True
    for match in _ASKED_EXPRESSION_RE.finditer(text):
        expression = (
            match.group("first")
            or match.group("second")
            or match.group("third")
            or ""
        ).strip()
        if not expression or "=" in expression:
            continue
        if _MATH_OPERATOR_RE.search(expression) and re.search(r"[a-z]", expression):
            return True
    return False


_INEQUALITY_MARKERS = (">", "<", "≥", "≤", "\\ge", "\\le", "\\gt", "\\lt")


def _looks_like_inequality_answer(answer: str) -> bool:
    """Đáp án tự nó là bất phương trình hoặc khoảng nghiệm.

    Dùng để phân biệt "nghiệm của bất phương trình" với một con số là đại lượng
    suy ra (đếm, tổng, giá trị biểu thức...).
    """
    text = str(answer or "")
    if any(marker in text for marker in _INEQUALITY_MARKERS):
        return True
    return _parse_interval(text) is not None


def _is_solve_request(question: str) -> bool:
    if _is_derived_quantity(question):
        return False
    if not re.search(r"\b(?:giải|tìm|solve)\b", question.lower()):
        return False
    return not _leftover_words(question)


def _split_top_level(text: str, separators: str = ",;") -> list[str]:
    depth = 0
    parts: list[str] = []
    current: list[str] = []
    for char in text:
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        if char in separators and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return [part for part in (item.strip() for item in parts) if part]


def _parse_value(text: str):
    value = _sympify_side(text)
    if value.free_symbols:
        raise ValueError("đáp án còn ký hiệu")
    return value


def _parse_values(answer: str):
    """Trả về danh sách giá trị số, hoặc None nếu không chắc chắn."""
    text = _strip_noise(answer)
    # "x=2 \text{hoặc} x=3" -> "x=2 , x=3" TRƯỚC khi xoá text block.
    text = re.sub(
        r"\\text\s*\{\s*(?:hoặc|hoac|or|và|va|and)\s*\}",
        ",",
        text,
        flags=re.IGNORECASE,
    )
    text = _remove_text_blocks(text)
    text = text.replace("$", "")
    text = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle)", " ", text
    )
    text = re.sub(r"\\[,;:! ]", " ", text)
    text = re.sub(r"\b(?:hoặc|or|và|and)\b", ",", text)
    # Bỏ tiền tố gán: x=..., (x,y)=...
    text = re.sub(
        r"^\(?[A-Za-z](?:\s*,\s*[A-Za-z])*\)?\s*=\s*",
        "",
        text.strip(),
    )
    text = re.sub(r"^[A-Za-z]\s*\\in\s*", "", text.strip())

    if r"\pm" in text:
        before, after = text.split(r"\pm", 1)
        text = f"{before}+{after},{before}-{after}"

    text = text.replace("\\{", "{").replace("\\}", "}")
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    if text.startswith("(") and text.endswith(")") and text.count(",") == 1:
        # Cặp giá trị: chỉ dùng cho hệ phương trình.
        return None
    if not text:
        return None

    values = []
    try:
        for part in _split_top_level(text):
            part = part.strip().strip("{}()")
            # Mỗi nghiệm có thể lặp tiền tố: "x=2, x=3".
            part = re.sub(
                r"^\(?[A-Za-z](?:\s*,\s*[A-Za-z])*\)?\s*=\s*",
                "",
                part,
            )
            if not part:
                continue
            values.append(_parse_value(part))
    except Exception:  # noqa: BLE001 - đáp án chữ/LaTeX lạ
        return None
    return values or None


def _parse_pair(answer: str):
    text = _strip_noise(answer)
    text = re.sub(
        r"\\text\s*\{\s*(?:hoặc|hoac|or|và|va|and)\s*\}",
        ",",
        text,
        flags=re.IGNORECASE,
    )
    text = _remove_text_blocks(text)
    text = text.replace("$", "")
    text = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle)", " ", text
    )
    text = re.sub(r"\b(?:hoặc|or|và|and)\b", ",", text)
    text = re.sub(
        r"^\(?[A-Za-z](?:\s*,\s*[A-Za-z])*\)?\s*=\s*",
        "",
        text.strip(),
    )
    text = text.strip().strip("{}")
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    parts = _split_top_level(text)
    if len(parts) != 2:
        return None
    try:
        pair = [_parse_value(part.strip("(){} ")) for part in parts]
    except Exception:  # noqa: BLE001
        return None
    if any(value.free_symbols for value in pair):
        return None
    return pair


# ---------------------------------------------------------------------------
# Kiểm tra bằng phép thế
# ---------------------------------------------------------------------------
def _evaluate(expr, substitutions: dict):
    """Trả về (is_zero, detail) với is_zero ∈ {True, False, None}."""
    try:
        value = expr.subs(substitutions)
        if value.free_symbols:
            return None, "còn ký hiệu chưa biết"
        if value.has(sympy.nan, sympy.zoo, sympy.oo, -sympy.oo):
            return False, "mẫu số bằng 0 hoặc không xác định"
        if value == 0:
            return True, ""
        if value.is_zero is True:
            return True, ""
        if value.is_number:
            try:
                numeric = complex(value.evalf(20))
            except (TypeError, ValueError, OverflowError):
                return None, "không tính được giá trị số"
            if abs(numeric) < 1e-9:
                return True, ""
            return False, f"được {sympy.sstr(value)} ≠ 0"
        simplified = sympy.simplify(value)
        if simplified == 0 or simplified.is_zero is True:
            return True, ""
        if simplified.is_number:
            numeric = complex(simplified.evalf(20))
            return abs(numeric) < 1e-9, f"được {sympy.sstr(simplified)} ≠ 0"
        return None, "không rút gọn được"
    except Exception:  # noqa: BLE001
        return None, "không thay được giá trị"


def _verify_equation(equation: _Equation, values) -> VerificationResult:
    variable = next(iter(equation.symbols))
    satisfied = []
    failed = []
    inconclusive = []
    for value in values:
        is_zero, detail = _evaluate(equation.expr, {variable: value})
        if is_zero is True:
            satisfied.append(value)
        elif is_zero is False:
            failed.append(f"{variable}={sympy.sstr(value)} ({detail})")
        else:
            inconclusive.append(f"{variable}={sympy.sstr(value)}: {detail}")

    if inconclusive:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "sympy_equation",
            "Không kiểm tra chắc chắn được: " + "; ".join(inconclusive),
        )
    if failed:
        return VerificationResult(
            STATUS_FAILED,
            "sympy_equation",
            "Thay vào phương trình thấy không thỏa mãn: " + "; ".join(failed),
        )
    if satisfied:
        rendered = ", ".join(sympy.sstr(value) for value in satisfied)
        return VerificationResult(
            STATUS_VERIFIED,
            "sympy_equation",
            f"Thay {variable} = {rendered} vào phương trình đều thỏa mãn.",
        )
    return VerificationResult(
        STATUS_UNVERIFIED, "sympy_equation", "Không có giá trị nào để kiểm tra."
    )


def _verify_system(equations: list[_Equation], answer: str) -> VerificationResult:
    symbols = set()
    for equation in equations:
        symbols |= set(equation.symbols)
    if len(symbols) != 2:
        return VerificationResult(
            STATUS_UNVERIFIED, "sympy_system", "Hệ không đúng 2 ẩn."
        )
    if len(equations) < 2:
        return VerificationResult(
            STATUS_UNVERIFIED, "sympy_system", "Không trích đủ 2 phương trình."
        )
    pair = _parse_pair(answer)
    if pair is None:
        return VerificationResult(
            STATUS_UNVERIFIED, "sympy_system", "Không đọc chắc chắn được cặp nghiệm."
        )

    first, second = sorted(symbols, key=lambda symbol: str(symbol))
    inconclusive = False
    any_order_ok = False
    for order in ((pair[0], pair[1]), (pair[1], pair[0])):
        substituted = {first: order[0], second: order[1]}
        all_zero = True
        for equation in equations:
            is_zero, detail = _evaluate(equation.expr, substituted)
            if is_zero is None:
                inconclusive = True
                all_zero = False
                break
            if is_zero is False:
                all_zero = False
                break
        if all_zero:
            any_order_ok = True
            break

    if any_order_ok:
        return VerificationResult(
            STATUS_VERIFIED,
            "sympy_system",
            f"Cặp ({sympy.sstr(pair[0])}, {sympy.sstr(pair[1])}) thỏa mãn hệ.",
        )
    if inconclusive:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "sympy_system",
            "Không kiểm tra chắc chắn được cặp nghiệm.",
        )
    return VerificationResult(
        STATUS_FAILED,
        "sympy_system",
        "Cặp giá trị không thỏa mãn ít nhất một phương trình của hệ.",
    )


# ---------------------------------------------------------------------------
# Kiểm tra bất phương trình
# ---------------------------------------------------------------------------
def _parse_interval(answer: str) -> tuple | None:
    """Parse khoảng cách từ đáp án như (1, 5), [1, 5), x ∈ (1, 5).

    Trả về (left, right, left_inclusive, right_inclusive) hoặc None.
    """
    text = _strip_noise(answer).strip()
    # Bỏ tiền tố "x ∈", "x ∈ ", etc.
    text = re.sub(r"^[a-zA-Z]\s*[∈]\s*", "", text)
    text = re.sub(r"^[a-zA-Z]\s*:\s*", "", text)

    match = re.match(r"^([\(\[])\s*(.+?)\s*,\s*(.+?)\s*([\)\]])$", text)
    if not match:
        return None

    left_bracket = match.group(1)
    left_val_str = match.group(2).strip()
    right_val_str = match.group(3).strip()
    right_bracket = match.group(4)

    left_inclusive = left_bracket == "["
    right_inclusive = right_bracket == "]"

    try:
        left_val = _sympify_side(left_val_str)
        right_val = _sympify_side(right_val_str)
    except Exception:
        return None

    return (left_val, right_val, left_inclusive, right_inclusive)


def _verify_inequality(ineq: _Inequality, answer: str) -> VerificationResult:
    """Kiểm tra xem đáp án có thỏa mãn bất phương trình không."""
    variable = next(iter(ineq.symbols))

    # Thử parse đáp án thành giá trị số
    values = _parse_values(answer)
    if values:
        satisfied = []
        failed = []
        inconclusive = []
        for value in values:
            try:
                result = ineq.expr.subs({variable: value})
                if result.has(sympy.nan, sympy.zoo, sympy.oo, -sympy.oo):
                    inconclusive.append(f"{variable}={sympy.sstr(value)} (không xác định)")
                    continue
                if ineq.op == ">":
                    ok = bool(result > 0)
                elif ineq.op == "<":
                    ok = bool(result < 0)
                elif ineq.op == ">=":
                    ok = bool(result >= 0)
                elif ineq.op == "<=":
                    ok = bool(result <= 0)
                else:
                    ok = None

                if ok is True:
                    satisfied.append(value)
                elif ok is False:
                    failed.append(f"{variable}={sympy.sstr(value)}")
                else:
                    inconclusive.append(f"{variable}={sympy.sstr(value)} (không kiểm tra được)")
            except Exception:
                failed.append(f"{variable}={sympy.sstr(value)} (lỗi tính toán)")

        if inconclusive and not satisfied and not failed:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_inequality",
                "Không kiểm tra chắc chắn được: " + "; ".join(inconclusive),
            )
        if failed:
            return VerificationResult(
                STATUS_FAILED,
                "sympy_inequality",
                f"Giá trị không thỏa mãn bất phương trình: {'; '.join(failed)}",
            )
        if satisfied:
            rendered = ", ".join(sympy.sstr(v) for v in satisfied)
            return VerificationResult(
                STATUS_VERIFIED,
                "sympy_inequality",
                f"Giá trị {variable} = {rendered} thỏa mãn bất phương trình.",
            )

    # Thử parse đáp án thành khoảng cách
    interval = _parse_interval(answer)
    if interval:
        left_val, right_val, left_inc, right_inc = interval
        try:
            # Kiểm tra xem khoảng có hợp lệ không (left < right)
            diff = right_val - left_val
            if diff.is_number and float(diff) <= 0:
                return VerificationResult(
                    STATUS_FAILED,
                    "sympy_inequality",
                    "Khoảng nghiệm không hợp lệ (v trái nhỏ hơn hoặc bằng v phải).",
                )
        except Exception:
            pass

        # Thử dùng solveset để tính tập giải thực tế
        try:
            if ineq.op == ">":
                solution_set = sympy.solveset(ineq.expr > 0, variable, domain=sympy.S.Reals)
            elif ineq.op == "<":
                solution_set = sympy.solveset(ineq.expr < 0, variable, domain=sympy.S.Reals)
            elif ineq.op == ">=":
                solution_set = sympy.solveset(ineq.expr >= 0, variable, domain=sympy.S.Reals)
            elif ineq.op == "<=":
                solution_set = sympy.solveset(ineq.expr <= 0, variable, domain=sympy.S.Reals)
            else:
                return VerificationResult(
                    STATUS_UNVERIFIED,
                    "sympy_inequality",
                    "Độ bất phương trình không hỗ trợ.",
                )
        except Exception:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_inequality",
                "SymPy không giải được bất phương trình.",
            )

        # Kiểm tra xem khoảng đáp án có khớp với tập giải không
        # Dùng cách đơn giản: kiểm tra xem các điểm đầu/cuối của khoảng đáp án
        # có thuộc tập giải không
        test_points = [left_val, right_val]
        mid = (left_val + right_val) / 2
        test_points.append(mid)

        all_in = True
        any_in = False
        for pt in test_points:
            try:
                in_set = pt in solution_set
                if in_set:
                    any_in = True
                else:
                    all_in = False
            except Exception:
                all_in = False

        if all_in and any_in:
            return VerificationResult(
                STATUS_VERIFIED,
                "sympy_inequality",
                f"Khoảng nghiệm {answer} khớp với tập giải {sympy.sstr(solution_set)}.",
            )
        if any_in:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_inequality",
                f"Một phần khoảng nghiệm khớp tập giải {sympy.sstr(solution_set)}.",
            )

    # Thử dùng solveset để tính tập giải và so sánh với đáp án chuỗi
    try:
        if ineq.op == ">":
            solution_set = sympy.solveset(ineq.expr > 0, variable, domain=sympy.S.Reals)
        elif ineq.op == "<":
            solution_set = sympy.solveset(ineq.expr < 0, variable, domain=sympy.S.Reals)
        elif ineq.op == ">=":
            solution_set = sympy.solveset(ineq.expr >= 0, variable, domain=sympy.S.Reals)
        elif ineq.op == "<=":
            solution_set = sympy.solveset(ineq.expr <= 0, variable, domain=sympy.S.Reals)
        else:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_inequality",
                "Độ bất phương trình không hỗ trợ.",
            )
    except Exception:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "sympy_inequality",
            "SymPy không giải được bất phương trình.",
        )

    answer_compact = _compact(answer).replace(" ", "")
    solution_str = str(solution_set).replace(" ", "").lower()
    if answer_compact and (answer_compact in solution_str or solution_str in answer_compact):
        return VerificationResult(
            STATUS_VERIFIED,
            "sympy_inequality",
            f"Tập giải {sympy.sstr(solution_set)} khớp đáp án.",
        )

    # Đáp án cũng là một bất phương trình cùng biến (ví dụ "x > 3"):
    # so sánh tập nghiệm. Chỉ kết luận verified khi hai tập bằng nhau.
    answer_ineq = _parse_inequality_text(answer)
    if answer_ineq is not None and answer_ineq.symbols == ineq.symbols:
        try:
            if answer_ineq.op == ">":
                answer_set = sympy.solveset(
                    answer_ineq.expr > 0, variable, domain=sympy.S.Reals
                )
            elif answer_ineq.op == "<":
                answer_set = sympy.solveset(
                    answer_ineq.expr < 0, variable, domain=sympy.S.Reals
                )
            elif answer_ineq.op == ">=":
                answer_set = sympy.solveset(
                    answer_ineq.expr >= 0, variable, domain=sympy.S.Reals
                )
            else:
                answer_set = sympy.solveset(
                    answer_ineq.expr <= 0, variable, domain=sympy.S.Reals
                )
            if answer_set == solution_set:
                return VerificationResult(
                    STATUS_VERIFIED,
                    "sympy_inequality",
                    f"Tập nghiệm {sympy.sstr(answer_set)} trùng với tập giải.",
                )
        except Exception:  # noqa: BLE001 - không kết luận khi không chắc
            pass

    return VerificationResult(
        STATUS_UNVERIFIED,
        "sympy_inequality",
        "Không kiểm tra chắc chắn được đáp án bất phương trình.",
    )


def _verify_expression(question: str, answer: str) -> VerificationResult:
    """Kiểm tra xem đáp án có đúng giá trị của biểu thức trong đề không."""
    # Tìm các biểu thức toán học trong câu hỏi
    text = _strip_noise(question)
    segments: list[str] = []
    plain = _remove_environments(text)
    for pattern in (
        r"\$\$(.+?)\$\$",
        r"\\\[(.+?)\\\]",
        r"\\\((.+?)\\\)",
        r"\$(.+?)\$",
    ):
        for match in re.finditer(pattern, plain, flags=re.S):
            segments.append(match.group(1))
        plain = re.sub(pattern, " ", plain, flags=re.S)

    # Tìm các chuỗi có dạng "tính ...", "giá trị của ..."
    calc_patterns = [
        r"tính\s+(.+?)(?:[.!?]|$)",
        r"giá\s+trị\s+của\s+(.+?)(?:[.!?]|$)",
        r"tính\s+giá\s+trị\s+(.+?)(?:[.!?]|$)",
    ]
    for pattern in calc_patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            expr_str = match.group(1).strip()
            if not expr_str:
                continue
            try:
                expr_value = _sympify_side(expr_str)
                answer_value = _sympify_side(answer)
                if expr_value.free_symbols or answer_value.free_symbols:
                    continue
                difference = sympy.simplify(expr_value - answer_value)
                if difference == 0:
                    return VerificationResult(
                        STATUS_VERIFIED,
                        "sympy_expression",
                        f"Biểu thức {expr_str} = {sympy.sstr(answer_value)}.",
                    )
            except Exception:
                continue

    return VerificationResult(
        STATUS_UNVERIFIED,
        "none",
        "Không tìm thấy biểu thức để kiểm chứng.",
    )


def _values_equal(first, second) -> bool:
    """So sánh hai giá trị SymPy (số, căn, bội của pi...)."""
    try:
        difference = sympy.simplify(first - second)
        if difference == 0:
            return True
        if difference.is_number:
            return abs(complex(difference.evalf(20))) < 1e-9
    except Exception:  # noqa: BLE001 - không so sánh được thì coi như không khớp
        return False
    return False


def _verify_geometry(question: str, answer: str) -> VerificationResult:
    """Kiểm chứng một số dạng hình học 2D có công thức rõ ràng.

    Chỉ trả ``verified`` khi đáp án khớp giá trị tính được. Mọi trường hợp khác
    (thiếu dữ kiện, đề mơ hồ, đáp án không khớp) đều là ``unverified`` — tuyệt
    đối không kết luận ``failed`` để tránh false negative.
    """
    try:
        from geometry_verify import expected_value, supports
    except Exception:  # noqa: BLE001 - thiếu module vẫn phải chạy được
        return VerificationResult(
            STATUS_UNVERIFIED, "geometry", "Không tải được bộ kiểm hình học."
        )
    if not supports(question):
        return VerificationResult(
            STATUS_UNVERIFIED, "geometry", "Không phải bài hình học được hỗ trợ."
        )
    expected = expected_value(question)
    if expected is None:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "geometry",
            "Không đủ dữ kiện để tính giá trị kỳ vọng.",
        )
    # Chuẩn hoá ký hiệu góc để đọc được "70", "70^\circ", "70°", "70 độ".
    normalized = answer.replace("π", "\\pi")
    normalized = re.sub(r"\^?\s*\\?circ|°", "", normalized)
    normalized = re.sub(r"\bđộ\b", "", normalized)
    values = _parse_values(normalized)
    if not values:
        return VerificationResult(
            STATUS_UNVERIFIED,
            f"geometry_{expected.kind}",
            "Không đọc chắc chắn được đáp án số.",
        )
    for value in values:
        if _values_equal(expected.value, value):
            return VerificationResult(
                STATUS_VERIFIED, f"geometry_{expected.kind}", expected.detail
            )
    return VerificationResult(
        STATUS_UNVERIFIED,
        f"geometry_{expected.kind}",
        "Đáp án không khớp giá trị tính được; giữ unverified thay vì kết luận sai.",
    )


def _verify_no_solution(equation: _Equation, all_solutions: bool) -> VerificationResult:
    variable = next(iter(equation.symbols))
    try:
        solution = sympy.solveset(equation.expr, variable, domain=sympy.S.Reals)
    except Exception:  # noqa: BLE001
        return VerificationResult(
            STATUS_UNVERIFIED, "sympy_solveset", "SymPy không giải được phương trình."
        )

    if all_solutions:
        try:
            if sympy.simplify(equation.expr) == 0:
                return VerificationResult(
                    STATUS_VERIFIED,
                    "sympy_solveset",
                    "Phương trình đúng với mọi giá trị (đồng nhất thức).",
                )
        except Exception:  # noqa: BLE001
            pass
        return VerificationResult(
            STATUS_UNVERIFIED,
            "sympy_solveset",
            "Chưa chắc chắn phương trình có vô số nghiệm.",
        )

    is_empty = getattr(solution, "is_empty", None)
    if solution == sympy.S.EmptySet or is_empty is True:
        return VerificationResult(
            STATUS_VERIFIED, "sympy_solveset", "Phương trình vô nghiệm thực."
        )
    if is_empty is False:
        return VerificationResult(
            STATUS_FAILED,
            "sympy_solveset",
            f"Phương trình có nghiệm: {sympy.sstr(solution)}.",
        )
    return VerificationResult(
        STATUS_UNVERIFIED,
        "sympy_solveset",
        "Không kết luận chắc chắn được về số nghiệm.",
    )


# ---------------------------------------------------------------------------
# API chính
# ---------------------------------------------------------------------------
def _verify_core(question: str, final_answer: str) -> VerificationResult:
    answer = _strip_noise(final_answer).strip()
    if not answer:
        return VerificationResult(
            STATUS_UNVERIFIED, "none", "Không trích được đáp án cuối cùng."
        )

    equations = _extract_equations(question)

    # "Tổng/tích các nghiệm" của phương trình bậc hai: kiểm bằng Vi-et.
    vieta_result = _verify_vieta(question, equations, answer)
    if vieta_result is not None:
        return vieta_result

    # "Có bao nhiêu nghiệm" của phương trình bậc hai: kiểm bằng biệt thức Δ.
    count_result = _verify_root_count(question, equations, answer)
    if count_result is not None:
        return count_result

    if _is_no_solution(answer) or _is_all_solutions(answer):
        if _is_derived_quantity(question) or not equations:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_solveset",
                "Không đủ dữ kiện để kiểm chứng kết luận về nghiệm.",
            )
        if len(equations) != 1 or len(equations[0].symbols) != 1:
            return VerificationResult(
                STATUS_UNVERIFIED,
                "sympy_solveset",
                "Không trích được đúng một phương trình một ẩn.",
            )
        return _verify_no_solution(equations[0], _is_all_solutions(answer))

    if _is_system_request(question):
        return _verify_system(equations, answer)

    # Hình học 2D: chỉ nâng lên verified khi chắc chắn, không bao giờ failed.
    # Đặt trước nhánh bất phương trình để điều kiện hình học ("góc A > 0")
    # không bị hiểu nhầm là bài giải bất phương trình.
    geometry_result = _verify_geometry(question, answer)
    if geometry_result.status == STATUS_VERIFIED:
        return geometry_result

    # Kiểm tra bất phương trình nếu đề có dấu bất phương trình.
    #
    # Cẩn thận: dấu bất phương trình trong đề có thể chỉ là điều kiện phụ
    # ("cho p > 1") hoặc ràng buộc của bài đếm ("bao nhiêu số nguyên n thỏa
    # mãn ... < 25"). Chỉ kiểm chứng khi đề thực sự hỏi giải bất phương trình,
    # hoặc khi đáp án tự nó là bất phương trình/khoảng nghiệm. Nếu không, bỏ
    # qua để giữ unverified thay vì kết luận sai.
    inequalities = _extract_inequalities(question)
    if inequalities:
        wants_inequality = _is_inequality_request(question)
        inequality_answer = _looks_like_inequality_answer(answer)
        if not (wants_inequality or inequality_answer):
            inequalities = []
        elif _is_derived_quantity(question) and not inequality_answer:
            # Đáp án là đại lượng suy ra (số nghiệm, tổng, phép đếm...),
            # không phải một giá trị của biến trong bất phương trình.
            inequalities = []
    if inequalities:
        if len(inequalities) == 1:
            return _verify_inequality(inequalities[0], answer)
        # Nhiều bất phương trình: kiểm tra từng cái, tất cả phải thỏa mãn
        all_ok = True
        any_fail = False
        for ineq in inequalities:
            result = _verify_inequality(ineq, answer)
            if result.status == STATUS_FAILED:
                any_fail = True
            elif result.status != STATUS_VERIFIED:
                all_ok = False
        if any_fail:
            return VerificationResult(
                STATUS_FAILED,
                "sympy_inequality",
                "Một số giá trị không thỏa mãn bất phương trình.",
            )
        if all_ok:
            return VerificationResult(
                STATUS_VERIFIED,
                "sympy_inequality",
                "Tất cả giá trị thỏa mãn các bất phương trình.",
            )
        return VerificationResult(
            STATUS_UNVERIFIED,
            "sympy_inequality",
            "Không kiểm tra chắc chắn được tất cả các bất phương trình.",
        )

    if not _is_solve_request(question):
        # Thử kiểm tra dạng tính giá trị biểu thức
        return _verify_expression(question, answer)

    if len(equations) != 1:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            f"Trích được {len(equations)} phương trình, cần đúng 1.",
        )
    if len(equations[0].symbols) != 1:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            "Phương trình có nhiều hơn một ẩn/ký hiệu.",
        )

    values = _parse_values(answer)
    if not values:
        return VerificationResult(
            STATUS_UNVERIFIED, "none", "Không đọc chắc chắn được đáp án số."
        )
    return _verify_equation(equations[0], values)


def _run_inline(question: str, final_answer: str) -> VerificationResult:
    return _verify_core(question, final_answer)


# ---------------------------------------------------------------------------
# Worker thường trú: tránh chi phí spawn Python + import SymPy cho mỗi lần
# kiểm chứng. Worker là một process duy nhất; khi timeout/hỏng sẽ được bỏ đi.
# ---------------------------------------------------------------------------
_POOL: ProcessPoolExecutor | None = None
_POOL_LOCK = threading.Lock()


def _worker_verify(question: str, final_answer: str) -> dict:
    """Chạy trong process con: trả về dict để pickle đơn giản và ổn định."""
    return _verify_core(question, final_answer).to_dict()


def _get_pool() -> ProcessPoolExecutor:
    global _POOL
    with _POOL_LOCK:
        if _POOL is None:
            _POOL = ProcessPoolExecutor(max_workers=1)
        return _POOL


def _reset_pool() -> None:
    global _POOL
    with _POOL_LOCK:
        if _POOL is not None:
            try:
                _POOL.shutdown(wait=False, cancel_futures=True)
            except Exception:  # noqa: BLE001 - process có thể đã chết
                pass
            _POOL = None


def _run_pool(question: str, final_answer: str) -> VerificationResult:
    pool = _get_pool()
    try:
        data = pool.submit(_worker_verify, question, final_answer).result(
            timeout=VERIFY_TIMEOUT + 2
        )
        return VerificationResult(
            status=data.get("status", STATUS_UNVERIFIED),
            method=data.get("method", "none"),
            detail=data.get("detail", ""),
        )
    except FutureTimeoutError:
        _reset_pool()
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            f"Kiểm chứng quá {VERIFY_TIMEOUT:g}s, bỏ qua để không treo.",
        )
    except Exception as error:  # noqa: BLE001 - worker hỏng: thử xử lý lại một lần
        _reset_pool()
        try:
            pool = _get_pool()
            data = pool.submit(_worker_verify, question, final_answer).result(
                timeout=VERIFY_TIMEOUT + 2
            )
            return VerificationResult(
                status=data.get("status", STATUS_UNVERIFIED),
                method=data.get("method", "none"),
                detail=data.get("detail", ""),
            )
        except Exception:  # noqa: BLE001
            _reset_pool()
            raise RuntimeError(f"verifier worker lỗi: {error}") from error


def _run_child(question: str, final_answer: str) -> VerificationResult:
    payload = json.dumps(
        {"question": question, "final_answer": final_answer}, ensure_ascii=False
    )
    environment = dict(os.environ)
    environment["MATHMIND_VERIFY_CHILD"] = "1"
    process = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--stdin"],
        input=payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=VERIFY_TIMEOUT + 2,
        cwd=str(BASE_DIR),
        env=environment,
    )
    if process.returncode != 0:
        raise RuntimeError((process.stderr or "").strip()[-500:])
    line = (process.stdout or "").strip().splitlines()[-1]
    data = json.loads(line)
    return VerificationResult(
        status=data.get("status", STATUS_UNVERIFIED),
        method=data.get("method", "none"),
        detail=data.get("detail", ""),
    )


def _steps_enabled() -> bool:
    """Có bật kiểm tra tương đương từng bước (STEP-01..04) không?

    Mặc định bật; đặt ``MATH_CONSTRAINTS_STEPS=0`` để tắt (ví dụ khi muốn
    giữ hành vi cũ hoàn toàn).
    """

    value = os.environ.get("MATH_CONSTRAINTS_STEPS", "1").strip().lower()
    return value in {"1", "true", "yes", "on"}


def _apply_constraint_checks(
    question: str,
    final_answer: str,
    result: VerificationResult,
    solution: str = "",
) -> VerificationResult:
    """Áp lớp ràng buộc deterministic lên đáp án cuối cùng.

    ``solution`` (tuỳ chọn): lời giải từng bước; khi có, chạy thêm kiểm tra
    tương đương giữa các bước (STEP-01..04).

    Chỉ nâng thành ``failed`` khi có vi phạm chắc chắn; mọi trường hợp không
    chắc chắn đều giữ nguyên kết quả verifier cũ.
    """

    already_failed = result.status == STATUS_FAILED
    try:
        from math_constraints import check_answer
        from math_constraints.status import Status
    except Exception:  # noqa: BLE001 - thiếu package thì bỏ qua
        return result

    has_solution = _steps_enabled() and bool(str(solution or "").strip())

    # Pipeline mới (mặc định tắt): một lần chạy gom pre-solve + CMP + roots +
    # steps + domain/units + trig; FAIL ở bất kỳ bước nào cũng nâng thành failed.
    try:
        from math_constraints.pipeline import evaluate_answer, is_pipeline_enabled

        if is_pipeline_enabled() and not already_failed:
            pipeline_report = evaluate_answer(
                question,
                final_answer,
                solution=str(solution) if has_solution else None,
            )
            result.constraint_results = [
                {
                    "rule_id": item.rule_id,
                    "status": item.status.value,
                    "message": item.message,
                }
                for item in pipeline_report.results
            ]
            failures = pipeline_report.get_failure_reasons()
            if failures:
                detail = "; ".join(failures)
                result.status = STATUS_FAILED
                result.method = (
                    f"{result.method}+constraints"
                    if result.method
                    else "constraints"
                )
                result.detail = f"{result.detail} | {detail}".strip(" |")
            _attach_checklist(result, question, final_answer, str(solution) if has_solution else "")
            return result
    except Exception:  # noqa: BLE001 - lỗi pipeline thì rơi về check_answer cũ
        pass

    try:
        report = check_answer(question, final_answer)
    except Exception:  # noqa: BLE001 - lỗi kiểm tra không được làm hỏng request
        return result

    result.constraint_results = [
        {
            "rule_id": item.rule_id,
            "status": item.status.value,
            "message": item.message,
        }
        for item in report.results
    ]

    # Làn B (tùy chọn): chỉ ghi nhận tư vấn, không bao giờ đổi trạng thái.
    try:
        from math_constraints import ADVISORY_ENABLED, check_advisory

        if ADVISORY_ENABLED:
            advisory_report = check_advisory(question, final_answer)
            for item in advisory_report.results:
                result.constraint_results.append(
                    {
                        "rule_id": item.rule_id,
                        "status": item.status.value,
                        "message": item.message,
                        "source": item.source or "advisory",
                    }
                )
    except Exception:  # noqa: BLE001
        pass

    failures = [
        f"[{item.rule_id}] {item.message}"
        for item in report.results
        if item.status is Status.FAIL
    ]

    # Kiểm tra từng bước (STEP-01..04) ngay cả khi pipeline mới đang tắt.
    # Chạy trong sandbox để lời giải dài/expr xấu không treo request.
    if has_solution:
        try:
            from math_constraints import sandbox as constraints_sandbox

            data = constraints_sandbox.run_with_budget(
                "steps",
                {"solution": str(solution), "variable": None},
                timeout=1.5,
            )
            for item in data or []:
                if not isinstance(item, dict):
                    continue
                status = str(item.get("status", "UNKNOWN")).upper()
                rule_id = str(item.get("rule_id", ""))
                message = str(item.get("message", ""))
                result.constraint_results.append(
                    {"rule_id": rule_id, "status": status, "message": message}
                )
                if status == "FAIL":
                    failures.append(f"[{rule_id}] {message}")
        except Exception:  # noqa: BLE001 - lỗi/vượt ngân sách không làm hỏng request
            pass

    # Solution Consistency Checker (P1): chặn mâu thuẫn giữa kết luận lời giải
    # và đáp án cuối cùng. Chỉ chạy khi có lời giải và đáp án cuối.
    if has_solution and str(final_answer or "").strip():
        try:
            from math_constraints import check_solution_consistency
            from math_constraints.status import Status

            cons_report = check_solution_consistency(
                question, str(solution), str(final_answer)
            )
            for item in cons_report.results:
                result.constraint_results.append(
                    {
                        "rule_id": item.rule_id,
                        "status": item.status.value,
                        "message": item.message,
                        "source": item.source or "consistency",
                    }
                )
                if item.status is Status.FAIL:
                    failures.append(f"[{item.rule_id}] {item.message}")
        except Exception:  # noqa: BLE001 - lỗi consistency không làm hỏng request
            pass

    _attach_checklist(result, question, final_answer, str(solution) if has_solution else "")
    # Gom lại từ kết quả cuối để tính cả bằng chứng checklist vừa bổ sung (DOM/EXO).
    failures = [
        f"[{item.get('rule_id', '')}] {item.get('message', '')}"
        for item in result.constraint_results
        if str(item.get("status", "")).lower() == "fail"
    ]
    if failures and not already_failed:
        detail = "; ".join(failures)
        result.status = STATUS_FAILED
        result.method = (
            f"{result.method}+constraints" if result.method else "constraints"
        )
        result.detail = f"{result.detail} | {detail}".strip(" |")
    return result


def _attach_checklist(
    result: VerificationResult,
    question: str,
    final_answer: str,
    solution_text: str,
) -> None:
    """Gắn checklist 4 nhóm vào kết quả kiểm chứng (kể cả khi đã FAIL sẵn)."""

    try:
        from math_constraints.checklist import ensure_verification_checklist

        payload = {"constraint_results": list(result.constraint_results)}
        ensure_verification_checklist(
            payload,
            question=question,
            answer=final_answer,
            solution=solution_text,
        )
        merged = payload.get("constraint_results")
        if isinstance(merged, list):
            result.constraint_results = merged
        checklist = payload.get("checklist")
        if isinstance(checklist, list):
            result.checklist = checklist
    except Exception:  # noqa: BLE001 - checklist lỗi không được làm hỏng kiểm chứng
        pass


def verify_answer(
    question: str, solution: str, final_answer: str
) -> VerificationResult:
    """Kiểm chứng ``final_answer`` của lời giải bằng SymPy và ràng buộc.

    ``solution`` là toàn văn lời giải; khi bật ``MATH_CONSTRAINTS_STEPS``
    (mặc định), verifier so tập nghiệm giữa các bước liên tiếp.
    """

    if not VERIFY_ENABLED or VERIFY_MODE == "off":
        return VerificationResult(
            STATUS_UNVERIFIED, "none", "Verifier đang tắt trong cấu hình."
        )

    if os.environ.get("MATHMIND_VERIFY_CHILD") == "1" or VERIFY_TIMEOUT <= 0:
        return _run_inline(question, final_answer)

    worker = str(VERIFY_WORKER or "inline").strip().lower()

    # Pre-filter: với bài chứng minh / word problem / hình học, không có
    # phương trình để thay số -> bỏ qua SymPy, trả unverified ngay.
    text_lower = str(question).lower()
    if "chứng minh" in text_lower or "chứng tỏ" in text_lower:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            "Bài chứng minh: không tự động kiểm được.",
        )
    has_equation = bool(re.search(r"[=<>≤≥]", question)) or (
        "\\begin" in question and "cases" in question
    )
    has_calculation = re.search(
        r"\b(?:tính|giá\s+trị)\b", text_lower
    ) is not None
    has_geometry = re.search(
        r"(diện\s+tích|bán\s+kính|đường\s+tròn|tam\s+giác|đường\s+cao|"
        r"phân\s+giác|tiếp\s+tuyến|chu\s+vi|góc)",
        text_lower,
    ) is not None
    if not has_equation and not has_calculation and not has_geometry:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            "Không có phương trình/biểu thức để kiểm chứng.",
        )

    result: VerificationResult
    try:
        if worker == "inline":
            result = _run_inline(question, final_answer)
        elif worker == "subprocess":
            result = _run_child(question, final_answer)
        else:
            result = _run_pool(question, final_answer)
    except subprocess.TimeoutExpired:
        return VerificationResult(
            STATUS_UNVERIFIED,
            "none",
            f"Kiểm chứng quá {VERIFY_TIMEOUT:g}s, bỏ qua để không treo CLI.",
        )
    except Exception as error:  # noqa: BLE001 - lỗi hạ tầng: chạy trực tiếp
        try:
            result = _run_inline(question, final_answer)
        except Exception:  # noqa: BLE001
            return VerificationResult(
                STATUS_UNVERIFIED, "none", f"Không chạy được verifier: {error}"
            )

    return _apply_constraint_checks(question, final_answer, result, solution or "")


def main() -> None:
    from config import setup_utf8

    setup_utf8()
    if len(sys.argv) > 1 and sys.argv[1] == "--stdin":
        payload = json.loads(sys.stdin.read())
        result = _verify_core(payload["question"], payload["final_answer"])
        print(json.dumps(result.to_dict(), ensure_ascii=False))
        return

    if len(sys.argv) < 2:
        print('Dùng: python verifier.py "đề bài" ["đáp án"]')
        return
    question = sys.argv[1]
    answer = sys.argv[2] if len(sys.argv) > 2 else ""
    result = verify_answer(question, "", answer)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
