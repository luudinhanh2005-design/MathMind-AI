"""Chuẩn hoá LaTeX, parse biểu thức/phương trình và trích nghiệm.

Đây là lớp nền của package ``math_constraints``. Mọi rule khác đều đi qua các
hàm ở đây, nên nguyên tắc là:

- Chấp nhận nhiều dạng ký hiệu (LaTeX, ``^``, ``²``, dấu phẩy thập phân...).
- Nếu không chắc chắn parse được thì trả ``None``/rỗng, **không đoán bừa**.
- Không ném exception ra ngoài: rule phía trên sẽ tự hạ xuống ``UNKNOWN``.
"""

from __future__ import annotations

import math
import re
import time
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

# ---------------------------------------------------------------------------
# Từ vựng tiếng Việt thường lẫn trong đề bài
# ---------------------------------------------------------------------------

_VIET_STOPWORDS = {
    "cho", "he", "phuong", "trinh", "giai", "tim", "tinh", "ket", "luan",
    "cua", "co", "la", "va", "hoac", "nghiem", "thoa", "man", "dieu", "kien",
    "xac", "dinh", "tap", "so", "thuc", "duong", "am", "phan", "biet", "vo",
    "huu", "ti", "bao", "nhieu", "cach", "chon", "bi", "de", "khi", "thi",
    "trong", "ngoai", "tren", "duoi", "giua", "bai", "toan", "cau", "hoi",
    "viet", "rut", "gon", "bieu", "thuc", "gia", "tri", "lon", "nhat", "nho",
    "nguyen", "tu", "nhien", "chu", "hang", "dau", "tien", "thuoc", "voi",
    "hay", "chung", "minh", "xet", "dang", "duoc", "kep", "tich", "tong",
    "hieu", "the", "dien", "chieu", "dai", "rong", "cao", "canh", "ban",
    "kinh", "vi", "quang", "van", "toc", "thoi", "gian", "khoi", "luong",
    "nong", "do", "mat", "cong", "suat", "tro", "khong", "ro", "muon",
    "tinh", "thay", "biet", "sau", "truoc", "moi", "cac", "nhung", "mot",
    "hai", "ba", "bon", "nam", "sau", "bay", "tam", "chin", "muoi",
}

_SUPERSCRIPT_MAP = {
    "⁰": "^0", "¹": "^1", "²": "^2", "³": "^3", "⁴": "^4",
    "⁵": "^5", "⁶": "^6", "⁷": "^7", "⁸": "^8", "⁹": "^9",
    "⁺": "^+", "⁻": "^-",
}

_SUBSCRIPT_MAP = {
    "₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4",
    "₅": "5", "₆": "6", "₇": "7", "₈": "8", "₉": "9",
    "₊": "+", "₋": "-",
}

_UNICODE_MATH_MAP = {
    "−": "-", "–": "-", "×": "*", "÷": "/", "·": "*", "∙": "*",
    "π": "pi", "√": "\\sqrt ", "∞": "oo", "≤": "<=", "≥": ">=",
    "≠": "!=",
}

_TRIG_FUNCTIONS = {
    "sin", "cos", "tan", "cot", "sec", "csc", "asin", "acos", "atan",
    "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "exp",
}

_KNOWN_FUNCTIONS = _TRIG_FUNCTIONS | {"sqrt", "log", "ln", "abs"}

_MATH_TOKEN_RE = re.compile(r"[0-9A-Za-z\\{}^_+\-*/()=.<>|,]+")


# ---------------------------------------------------------------------------
# Chuẩn hoá chuỗi
# ---------------------------------------------------------------------------


def _normalize_unicode_math(text: str) -> str:
    for source, target in _SUPERSCRIPT_MAP.items():
        text = text.replace(source, target)
    for source, target in _SUBSCRIPT_MAP.items():
        text = text.replace(source, target)
    for source, target in _UNICODE_MATH_MAP.items():
        text = text.replace(source, target)
    # Dấu phẩy thập phân: 1,5 -> 1.5 (không đụng dấu phân cách danh sách).
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    return text


def _strip_math_delimiters(text: str) -> str:
    text = re.sub(r"\\[()\[\]]", "", text)  # \( \) \[ \]
    text = text.replace("$$", " ").replace("$", " ")
    return text


def _skip_spaces(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def _extract_group(text: str, index: int) -> tuple[str, int]:
    """Lấy nội dung một nhóm ``{...}`` hoặc ``(...)`` bắt đầu tại ``index``."""

    if index >= len(text) or text[index] not in "{(":
        return "", index
    open_char = text[index]
    close_char = "}" if open_char == "{" else ")"
    depth = 0
    for position in range(index, len(text)):
        char = text[position]
        if char == open_char:
            depth += 1
        elif char == close_char:
            depth -= 1
            if depth == 0:
                return text[index + 1:position], position + 1
    return text[index + 1:], len(text)


def _next_atom(text: str, index: int) -> tuple[str, int]:
    """Lấy một nguyên tử đơn (biến/số) sau một hàm, ví dụ ``\\sin x``."""

    index = _skip_spaces(text, index)
    if index >= len(text):
        return "", index
    if text[index] in "{(":
        return _extract_group(text, index)
    match = re.match(r"-?[A-Za-z0-9_.]+", text[index:])
    if not match:
        return "", index
    value = match.group(0)
    return value, index + len(value)


def latex_to_sympy(text: str) -> str:
    """Chuyển chuỗi LaTeX/toán thông thường sang cú pháp SymPy."""

    if not isinstance(text, str):
        return ""
    source = _normalize_unicode_math(_strip_math_delimiters(text))
    # Giá trị tuyệt đối: |...| / \left|...\right| -> Abs(...)
    source = re.sub(r"\\left\|(.+?)\\right\|", r"Abs(\1)", source)
    source = re.sub(r"\|([^|]+?)\|", r"Abs(\1)", source)
    # log2(...) / log_2(...) / ln(...) -> dạng lệnh có cơ số cho parser.
    source = re.sub(
        r"(?<!\\)\blog\s*_?\s*\{?\s*(\d+)\s*\}?\s*\(",
        r"\\log_{\1}(",
        source,
    )
    source = re.sub(r"(?<!\\)\bln\s*\(", r"\\log(", source)
    # "60 độ" / "60 độ" (đã bỏ dấu) đi kèm số: hiểu là độ.
    source = re.sub(r"(\d+(?:[.,]\d+)?)\s*độ\b", r"\1°", source, flags=re.IGNORECASE)
    # "30 degrees" / "30 deg" tương đương ký hiệu độ.
    source = re.sub(
        r"(\d+(?:[.,]\d+)?)\s*(?:degrees?|deg)\b",
        r"\1°",
        source,
        flags=re.IGNORECASE,
    )
    # "2 rad" / "2 radians": bỏ hậu tố, giá trị đã là radian.
    source = re.sub(
        r"(\d+(?:[.,]\d+)?)\s*(?:radians?|rad)\b",
        r"\1",
        source,
        flags=re.IGNORECASE,
    )
    output: list[str] = []
    index = 0
    length = len(source)

    while index < length:
        char = source[index]

        if char == "\\":
            command_match = re.match(r"\\([A-Za-z]+)", source[index:])
            if command_match:
                command = command_match.group(1)
                index += command_match.end()
                index = _skip_spaces(source, index)

                if command in ("frac", "dfrac", "tfrac", "cfrac"):
                    numerator, index = _next_atom(source, index)
                    denominator, index = _next_atom(source, index)
                    output.append(
                        f"((({latex_to_sympy(numerator)}))"
                        f"/(({latex_to_sympy(denominator)})))"
                    )
                    continue

                if command == "sqrt":
                    root = ""
                    index = _skip_spaces(source, index)
                    if index < length and source[index] == "[":
                        close = source.find("]", index)
                        if close != -1:
                            root = source[index + 1:close]
                            index = _skip_spaces(source, close + 1)
                    argument, index = _next_atom(source, index)
                    if root:
                        output.append(
                            f"(({latex_to_sympy(argument)})"
                            f"**(1/({latex_to_sympy(root)})))"
                        )
                    else:
                        output.append(f"sqrt({latex_to_sympy(argument)})")
                    continue

                if command in ("text", "mathrm", "mathbf", "mathit", "mathsf",
                               "operatorname", "mbox"):
                    if index < length and source[index] == "{":
                        _, index = _extract_group(source, index)
                    continue

                if command in ("left", "right", "big", "Big", "bigg", "Bigg",
                               "displaystyle", "limits", "nolimits"):
                    continue

                if command in ("cdot", "times", "ast"):
                    output.append("*")
                    continue
                if command == "div":
                    output.append("/")
                    continue
                if command == "pi":
                    # Thêm khoảng trắng để "\\pi\\sqrt{3}" không dính thành
                    # "pisqrt(3)" (bị hiểu nhầm thành tích các chữ cái).
                    output.append("pi ")
                    continue
                if command in ("circ", "degree"):
                    output.append("*(pi/180)")
                    continue
                if command in ("infty", "infinity"):
                    output.append("oo")
                    continue
                if command in ("le", "leq"):
                    output.append("<=")
                    continue
                if command in ("ge", "geq"):
                    output.append(">=")
                    continue
                if command in ("ne", "neq"):
                    output.append("!=")
                    continue
                if command in ("pm", "mp"):
                    output.append("+-")
                    continue
                if command == "ln":
                    output.append("log")
                    continue

                if command == "log":
                    base = ""
                    if index < length and source[index] == "_":
                        index = _skip_spaces(source, index + 1)
                        if index < length and source[index] == "{":
                            base, index = _extract_group(source, index)
                        elif index < length:
                            base = source[index]
                            index += 1
                    elif index < length and source[index].isdigit():
                        digit_match = re.match(r"\d+", source[index:])
                        if digit_match:
                            base = digit_match.group(0)
                            index += digit_match.end()
                    index = _skip_spaces(source, index)
                    if index < length and source[index] in "{(":
                        argument, index = _extract_group(source, index)
                    else:
                        argument, index = _next_atom(source, index)
                    if base:
                        output.append(
                            f"log(({latex_to_sympy(argument)}),"
                            f"({latex_to_sympy(base)}))"
                        )
                    else:
                        output.append(f"log(({latex_to_sympy(argument)}))")
                    continue

                if command in _TRIG_FUNCTIONS:
                    output.append(command + " ")
                    continue

                # Lệnh lạ: bỏ lệnh, giữ nguyên phần còn lại.
                continue

            # Ký tự escape: \{ \} \% \, ...
            escaped = source[index + 1:index + 2]
            if escaped in "{}%$#&_":
                output.append(escaped)
            index += 2
            continue

        if char == "{":
            inner, index = _extract_group(source, index)
            output.append(f"({latex_to_sympy(inner)})")
            continue
        if char == "}":
            index += 1
            continue

        if char == "^":
            index = _skip_spaces(source, index + 1)
            if index < length and source[index] in "{(":
                inner, index = _extract_group(source, index)
                if inner.strip() in ("\\circ", "\\degree"):
                    output.append("*(pi/180)")
                else:
                    output.append(f"**({latex_to_sympy(inner)})")
            elif index < length and (
                source.startswith("\\circ", index)
                or source.startswith("\\degree", index)
            ):
                index += 5 if source.startswith("\\circ", index) else 7
                output.append("*(pi/180)")
            else:
                start = index
                if index < length and source[index] in "+-":
                    index += 1
                while index < length and (source[index].isalnum() or source[index] == "."):
                    index += 1
                output.append(f"**({latex_to_sympy(source[start:index])})")
            continue

        if char == "_":
            index = _skip_spaces(source, index + 1)
            if index < length and source[index] == "{":
                inner, index = _extract_group(source, index)
                output.append(f"_{latex_to_sympy(inner)}")
            elif index < length:
                output.append(f"_{source[index]}")
                index += 1
            continue

        if char == "°":
            output.append("*(pi/180)")
            index += 1
            continue
        if char == "%":
            output.append("/100")
            index += 1
            continue

        output.append(char)
        index += 1

    return "".join(output)


def normalize_math(text: str) -> str:
    """Chuẩn hoá chuỗi toán về cú pháp SymPy (alias công khai của converter)."""

    return latex_to_sympy(text or "")


# ---------------------------------------------------------------------------
# Parse biểu thức
# ---------------------------------------------------------------------------


def _looks_like_text(value: str) -> bool:
    """True nếu chuỗi còn chữ tiếng Việt/không phải ký hiệu toán."""

    if re.search(r"[^\x00-\x7f]", value):
        return True
    for word in re.findall(r"[A-Za-z]{2,}", value):
        lowered = word.lower()
        if lowered in _VIET_STOPWORDS and lowered not in _KNOWN_FUNCTIONS:
            return True
    return False


_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
)


def parse_expression(text: str) -> sp.Expr | None:
    """Parse một chuỗi biểu thức (LaTeX hoặc thường) thành SymPy."""

    if not isinstance(text, str):
        return None
    value = text.strip().strip("$").strip()
    if not value:
        return None
    if value.count("=") or re.search(r"[<>]", value):
        return None
    converted = latex_to_sympy(value).strip()
    if not converted:
        return None
    normalized = _normalize_unicode_math(converted)
    if _looks_like_text(normalized):
        return None
    try:
        expression = parse_expr(
            normalized,
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except Exception:  # noqa: BLE001
        try:
            expression = sp.sympify(normalized.replace("^", "**"))
        except Exception:  # noqa: BLE001
            return None
    if expression is None:
        return None
    if isinstance(expression, sp.Basic) and expression.is_comparable is False:
        # Quan hệ (Relational) không phải biểu thức.
        if isinstance(expression, sp.Rel):
            return None
    return expression


def parse_equation(text: str) -> tuple[sp.Expr, sp.Expr] | None:
    """Parse ``ve_trai = ve_phai``; ``None`` nếu không đúng một dấu ``=``."""

    if not isinstance(text, str):
        return None
    value = text.strip()
    if value.count("=") != 1:
        return None
    left_text, right_text = value.split("=", 1)
    left = parse_expression(left_text)
    right = parse_expression(right_text)
    if left is None or right is None:
        return None
    return left, right


def to_float(value: Any) -> float | None:
    """Đổi giá trị SymPy/số sang float hữu hạn; ``None`` nếu không chắc."""

    if value is None:
        return None
    try:
        if isinstance(value, sp.Expr):
            if value in (sp.zoo, sp.nan, sp.oo, -sp.oo):
                return None
            if value.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
                return None
            if value.has(sp.I):
                return None
            number = float(sp.N(value, 15))
        else:
            number = float(value)
    except Exception:  # noqa: BLE001
        return None
    if not math.isfinite(number):
        return None
    return number


# ---------------------------------------------------------------------------
# Trích đoạn toán và phương trình từ đề bài
# ---------------------------------------------------------------------------


def extract_math_segments(text: str) -> list[str]:
    """Trích nội dung các đoạn ``$...$`` / ``$$...$$``."""

    if not isinstance(text, str):
        return []
    cleaned: list[str] = []
    for match in re.finditer(r"\$\$(.+?)\$\$|\$([^$\n]+?)\$", text, flags=re.S):
        value = (match.group(1) or match.group(2) or "").strip()
        if value:
            cleaned.append(value)
    return cleaned


def _split_into_clauses(text: str) -> list[str]:
    """Tách đề thành các mệnh đề nhỏ để mỗi mệnh đề chứa tối đa một ``=``."""

    value = _strip_math_delimiters(text or "")
    parts = re.split(
        r"[;\n]|\.(?=\s|$)|\b(?:và|va|hoặc|hoac|and|or)\b",
        value,
        flags=re.IGNORECASE,
    )
    clauses: list[str] = []
    for part in parts:
        # Dấu phẩy + khoảng trắng cũng thường tách các phương trình trong hệ.
        clauses.extend(re.split(r",\s+", part))
    return clauses


def _strip_inequality_clauses(text: str) -> str:
    """Bỏ mệnh đề bất đẳng thức khi mệnh đề còn lại chứa phương trình."""

    if not re.search(r"[<>]", text):
        return text
    parts = re.split(r"<=|>=|<|>", text)
    with_equation = [part for part in parts if "=" in part]
    if len(with_equation) == 1:
        return with_equation[0]
    return ""


def _filter_math_tokens(text: str) -> str:
    """Giữ lại token trông giống toán, bỏ từ tiếng Việt."""

    kept: list[str] = []
    for raw_token in text.split():
        token = raw_token.strip(".,;:?!'\"")
        if not token:
            continue
        if not _MATH_TOKEN_RE.fullmatch(token):
            continue
        if any(ord(char) > 0x7F for char in token):
            continue
        if (
            re.fullmatch(r"[A-Za-z]+", token)
            and len(token) >= 2
            and token.lower() in _VIET_STOPWORDS
        ):
            continue
        kept.append(token)
    return " ".join(kept)


def _equation_from_clause(clause: str) -> tuple[sp.Expr, sp.Expr] | None:
    candidate = _strip_inequality_clauses(_normalize_unicode_math(clause))
    if not candidate or "=" not in candidate:
        return None
    filtered = _filter_math_tokens(candidate)
    if not filtered or filtered.count("=") != 1:
        return None
    parsed = parse_equation(filtered)
    if parsed is None:
        return None
    left, right = parsed
    if _has_long_symbol(left) or _has_long_symbol(right):
        return None
    return parsed


def extract_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:
    """Trích các phương trình ``=`` từ đề; bỏ bất đẳng thức và văn bản Việt."""

    results: list[tuple[sp.Expr, sp.Expr]] = []
    seen: set[tuple[str, str]] = set()

    for clause in _split_into_clauses(question or ""):
        parsed = _equation_from_clause(clause)
        if parsed is None:
            continue
        left, right = parsed
        key = (sp.sstr(left), sp.sstr(right))
        if key in seen:
            continue
        seen.add(key)
        results.append(parsed)
    return results


_INEQUALITY_OPERATORS = {"<": sp.Lt, "<=": sp.Le, ">": sp.Gt, ">=": sp.Ge}


def extract_inequalities(question: str) -> list[sp.Rel]:
    """Trích các bất đẳng thức đơn giản (một dấu so sánh mỗi mệnh đề)."""

    results: list[sp.Rel] = []
    seen: set[str] = set()
    for clause in _split_into_clauses(question or ""):
        filtered = _filter_math_tokens(_normalize_unicode_math(clause))
        operators = re.findall(r"<=|>=|<|>", filtered)
        if len(operators) != 1:
            continue
        operator = operators[0]
        match = re.search(r"<=|>=|<|>", filtered)
        if match is None:
            continue
        left = parse_expression(filtered[:match.start()])
        right = parse_expression(filtered[match.end():])
        if left is None or right is None:
            continue
        relation = _INEQUALITY_OPERATORS[operator](left, right)
        key = sp.sstr(relation)
        if key in seen:
            continue
        seen.add(key)
        results.append(relation)
    return results


# ---------------------------------------------------------------------------
# Nghiệm và an toàn tính toán
# ---------------------------------------------------------------------------


def parse_root(expr: Any) -> sp.Expr | None:
    """Parse một nghiệm (chuỗi/số/biểu thức SymPy); ``None`` nếu không rõ."""

    if expr is None:
        return None
    if isinstance(expr, sp.Basic):
        return expr
    if isinstance(expr, (int, float)):
        try:
            return sp.sympify(expr)
        except Exception:  # noqa: BLE001
            return None
    if not isinstance(expr, str):
        return None
    value = expr.strip().strip("$").strip()
    if not value:
        return None
    if value.lower() in {"i", "+i"}:
        return sp.I
    if value.lower() == "-i":
        return -sp.I
    if re.fullmatch(r"[A-Za-z]", value) and value not in ("e", "E"):
        return sp.Symbol(value)
    return parse_expression(value)


def safe_simplify(expr: sp.Expr, budget: "TimeBudget | None" = None) -> sp.Expr:
    """Rút gọn an toàn; tôn trọng ``TimeBudget`` nếu được truyền."""

    try:
        if budget is not None and not budget.check():
            return expr
        simplified = sp.simplify(expr)
        if budget is not None and not budget.check():
            return expr
        return simplified
    except Exception:  # noqa: BLE001
        return expr


def extract_variable(expressions: list[sp.Expr]) -> sp.Symbol | None:
    for expression in expressions:
        symbols = sorted(expression.free_symbols, key=lambda symbol: symbol.name)
        if symbols:
            return symbols[0]
    return None


def has_complex(expr: sp.Expr) -> bool:
    try:
        return bool(expr.has(sp.I))
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------
# Đáp án
# ---------------------------------------------------------------------------


def _find_closing_brace(text: str, start_index: int) -> int:
    depth = 1
    index = start_index + 1
    while index < len(text) and depth > 0:
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
        index += 1
    return index - 1 if depth == 0 else -1


def extract_boxed_answers(text: str) -> list[str]:
    """Trích nội dung các ``\\boxed{...}`` (cho phép ``\\\\boxed``)."""

    if not isinstance(text, str):
        return []
    results: list[str] = []
    for match in re.finditer(r"\\{1,2}boxed\s*\{", text):
        brace_start = match.end() - 1
        close_index = _find_closing_brace(text, brace_start)
        if close_index != -1:
            content = text[brace_start + 1:close_index]
            if content not in results:
                results.append(content)
    return results


_PLAIN_NUMBER_RE = re.compile(
    r"[+-]?(?:\d+(?:\.\d+)?(?:\s*/\s*\d+)?|\d+\.\d+)"
)


def _plain_candidate(text: str) -> sp.Expr | None:
    """Thử parse đáp án không có ``\\boxed``."""

    value = text.strip().strip("$").strip()
    if not value:
        return None
    if "=" in value:
        value = value.rsplit("=", 1)[1].strip()
    value = value.rstrip(".。")
    direct = parse_expression(value)
    if direct is not None:
        return direct
    # Câu trả lời dài: lấy biểu thức số cuối cùng.
    for match in reversed(list(_PLAIN_NUMBER_RE.finditer(value))):
        parsed = parse_expression(match.group(0))
        if parsed is not None:
            return parsed
    return None


def parse_answer_candidates(text: str) -> list[sp.Expr]:
    """Trích các ứng viên đáp án: ưu tiên ``\\boxed{}``, sau đó cả chuỗi."""

    if not isinstance(text, str):
        return []
    candidates: list[sp.Expr] = []
    for content in extract_boxed_answers(text):
        expression = parse_expression(content)
        if expression is not None and expression not in candidates:
            candidates.append(expression)
    if candidates:
        return candidates
    plain = _plain_candidate(text)
    if plain is not None:
        candidates.append(plain)
    return candidates


# ---------------------------------------------------------------------------
# Tiện ích khác
# ---------------------------------------------------------------------------


def normalize_latex(text: str) -> str:
    """Bỏ dấu ``$`` và lệnh LaTeX để so khớp từ khoá ở lớp văn bản."""

    if not isinstance(text, str):
        return ""
    value = text.replace("$$", "").replace("$", "")
    value = re.sub(r"\\(left|right|big|Big|bigg|Bigg)\b", "", value)
    value = re.sub(r"\\[,;!: ]", " ", value)
    value = re.sub(r"\\", "", value)
    return value.strip()


def _is_stopword(token: str) -> bool:
    return token.lower().strip() in _VIET_STOPWORDS


def _has_long_symbol(expr: sp.Expr) -> bool:
    for symbol in getattr(expr, "free_symbols", set()):
        if isinstance(symbol, sp.Symbol) and len(symbol.name) > 2:
            return True
    return False


def viet_stopwords_init() -> set[str]:
    return set(_VIET_STOPWORDS)


class TimeBudget:
    def __init__(self, max_seconds: float = 30.0):
        self.max_seconds = max_seconds
        self.start_time = time.time()

    def check(self) -> bool:
        return time.time() - self.start_time < self.max_seconds

    def reset(self) -> None:
        self.start_time = time.time()
