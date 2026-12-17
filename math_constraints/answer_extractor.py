"""LLM Output Extractor - Trích xuất và chuẩn hoá đáp án từ đầu ra của mô hình.

Mục tiêu: xử lý các format phức tạp mà LLM thường sinh ra:

- ``\\boxed{x = 2 \\text{ (thoả mãn)}}`` -> ``[2]``
- ``x \\in \\{1; 2\\}`` -> ``[1, 2]``
- ``S = \\{1, 2\\}`` -> ``[1, 2]``
- ``x_1 = 1, x_2 = 2`` -> ``[1, 2]``
- ``\\boxed{\\frac{1}{2}}`` -> ``[0.5]``
- ``<think>...</think>\\boxed{42}`` -> ``[42]``

Module **không** import SymPy/numpy để có thể chạy độc lập (kể cả khi môi
trường thiếu dependency nặng). Giá trị trả về là ``int``/``float``/``str``;
giá trị tượng trưng (ví dụ ``sqrt(2)``) được giữ dạng chuỗi để lớp kiểm tra
phía trên tự parse.
"""

from __future__ import annotations

import ast
import math
import re

_BOXED_RE = re.compile(r"\\{1,2}boxed\s*\{")

_LLM_MARKERS_RE = re.compile(
    r"\\boxed|<think|\\in\b|∈|\\text\b|\\frac|"
    r"[A-Za-z]_\{?\d|(?:^|[^A-Za-z])S\s*=\s*\\?\{"
)

_TEXT_COMMANDS = (
    "text", "mathrm", "mathbf", "mathit", "mathsf", "operatorname", "mbox",
    "textbf", "textit", "textrm", "hbox",
)

# Từ khoá được phép xuất hiện trong biểu thức tượng trưng; từ lạ (văn xuôi,
# "khong ro", "khongbiet"...) bị coi là không trích xuất được.
_SYMBOLIC_WHITELIST = {
    "pi", "e", "i", "sqrt", "sin", "cos", "tan", "cot", "sec", "csc",
    "asin", "acos", "atan", "arcsin", "arccos", "arctan", "log", "ln",
    "abs", "exp", "oo", "inf",
}


# ---------------------------------------------------------------------------
# Tiện ích chuỗi
# ---------------------------------------------------------------------------


def _find_closing_brace(text: str, start_index: int) -> int:
    """Trả index của ``}`` khớp với ``{`` tại ``start_index`` (hỗ trợ lồng)."""

    depth = 1
    index = start_index + 1
    while index < len(text) and depth > 0:
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
        index += 1
    return index - 1 if depth == 0 else -1


def extract_boxed_contents(text: str) -> list[str]:
    """Trích nội dung mọi ``\\boxed{...}`` (kể cả ``\\\\boxed``, brace lồng)."""

    if not isinstance(text, str):
        return []
    contents: list[str] = []
    for match in _BOXED_RE.finditer(text):
        brace_start = match.end() - 1
        close_index = _find_closing_brace(text, brace_start)
        if close_index == -1:
            continue
        content = text[brace_start + 1:close_index]
        if content not in contents:
            contents.append(content)
    return contents


def _strip_think(text: str) -> str:
    """Bỏ khối ``<think>...</think>`` (kể cả khối chưa đóng)."""

    text = re.sub(r"(?is)<think\b[^>]*>.*?</think\s*>", " ", text)
    text = re.sub(r"(?is)<think\b[^>]*>.*$", " ", text)
    return text


def _strip_text_commands(content: str) -> str:
    """Bỏ ``\\text{...}``/``\\mathrm{...}`` (giữ nguyên phần toán)."""

    for command in _TEXT_COMMANDS:
        pattern = re.compile(r"\\" + command + r"\s*\{")
        while True:
            match = pattern.search(content)
            if match is None:
                break
            brace_start = match.end() - 1
            close_index = _find_closing_brace(content, brace_start)
            if close_index == -1:
                content = content[:match.start()]
                break
            inner = content[brace_start + 1:close_index]
            # "\text{ hoặc }" nối hai nghiệm: giữ lại dấu phân cách thay vì
            # xoá cả cụm (nếu xoá sẽ mất một nghiệm).
            if re.fullmatch(
                r"\s*(?:hoặc|hoac|và|va|and|or)\s*", inner, re.IGNORECASE
            ):
                replacement = ","
            else:
                replacement = " "
            content = content[:match.start()] + replacement + content[close_index + 1:]
    return content


def _clean_content(content: str) -> str:
    """Chuẩn hoá LaTeX trong nội dung đáp án."""

    value = _strip_text_commands(content or "")
    value = re.sub(r"\\(?:left|right|big|Big|bigg|Bigg|displaystyle)\b", "", value)
    value = re.sub(r"\\[,;:!]", " ", value)
    value = re.sub(r"\\quad|\\qquad", " ", value)
    # \{ \} -> { } ; nhưng \left\{ đã bị bỏ lệnh ở trên.
    value = value.replace("\\{", "{").replace("\\}", "}")
    value = value.replace("\\%", "%")
    value = value.replace("\\pm", "±").replace("\\mp", "∓")
    value = re.sub(r"\\(?:text|mathrm|mathbf)\b", "", value)
    value = value.replace("$", "").replace("−", "-").replace("–", "-")
    value = value.replace("×", "*").replace("÷", "/").replace("·", "*")
    value = value.replace("≤", "<=").replace("≥", ">=")
    # Khoảng trắng thừa.
    value = re.sub(r"\s+", " ", value).strip()
    # Bỏ dấu câu cuối câu.
    value = value.strip().rstrip(".;").strip()
    return value


# ---------------------------------------------------------------------------
# Chuyển token thành giá trị
# ---------------------------------------------------------------------------


def _apply_frac(value: str) -> str:
    """Đổi ``\\frac{a}{b}`` (lồng nhau) thành ``(a)/(b)``."""

    pattern = re.compile(r"\\(?:d|t)?frac\s*\{")
    for _ in range(20):
        match = pattern.search(value)
        if match is None:
            return value
        open_num = match.end() - 1
        close_num = _find_closing_brace(value, open_num)
        if close_num == -1:
            return value
        numerator = value[open_num + 1:close_num]
        rest = value[close_num + 1:]
        stripped = rest.lstrip()
        offset = len(rest) - len(stripped)
        if not stripped.startswith("{"):
            return value
        open_den = close_num + 1 + offset
        close_den = _find_closing_brace(value, open_den)
        if close_den == -1:
            return value
        denominator = value[open_den + 1:close_den]
        value = (
            value[:match.start()]
            + f"(({_apply_frac(numerator)})/({_apply_frac(denominator)}))"
            + value[close_den + 1:]
        )
    return value


def _apply_sqrt(value: str) -> str:
    """Đổi ``\\sqrt{a}`` thành ``sqrt(a)`` (``\\sqrt[n]{a}`` bỏ qua chỉ số)."""

    pattern = re.compile(r"\\sqrt\s*(?:\[[^\]]*\])?\s*\{")
    for _ in range(20):
        match = pattern.search(value)
        if match is None:
            return value
        open_arg = match.end() - 1
        close_arg = _find_closing_brace(value, open_arg)
        if close_arg == -1:
            return value
        argument = _apply_sqrt(value[open_arg + 1:close_arg])
        value = value[:match.start()] + f"sqrt({argument})" + value[close_arg + 1:]
    return value


def _safe_eval(value: str):
    """Tính biểu thức số đóng (chỉ +,-,*,/,**,sqrt,pi,e); lỗi -> ``None``."""

    if not value or "pm" in value or "±" in value:
        return None
    try:
        tree = ast.parse(value, mode="eval")
    except (SyntaxError, ValueError):
        return None

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = _eval(node.operand)
            return operand if isinstance(node.op, ast.UAdd) else -operand
        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Pow):
                if abs(right) > 100:
                    raise ValueError("số mũ quá lớn")
                return left ** right
            raise ValueError("toán tử không hỗ trợ")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "sqrt" and len(node.args) == 1 and not node.keywords:
                return math.sqrt(_eval(node.args[0]))
            raise ValueError("hàm không hỗ trợ")
        if isinstance(node, ast.Name):
            if node.id == "pi":
                return math.pi
            if node.id == "e":
                return math.e
            raise ValueError("biến không hỗ trợ")
        raise ValueError("cú pháp không hỗ trợ")

    try:
        result = _eval(tree)
    except Exception:  # noqa: BLE001 - biểu thức không đóng thì để lớp sau xử lý
        return None
    if isinstance(result, bool) or not isinstance(result, (int, float)):
        return None
    if not math.isfinite(result):
        return None
    if isinstance(result, float) and result.is_integer() and abs(result) < 1e15:
        return int(result)
    # Giữ giá trị chính xác: sqrt(2) không nên bị làm tròn thành 1.414...
    if "sqrt" in value and isinstance(result, float):
        return None
    return result


def _to_value(token: str):
    """Chuyển một token đáp án thành ``int``/``float``/``str``/``None``."""

    if token is None:
        return None
    value = str(token).strip()
    value = _strip_text_commands(value)
    value = value.strip().strip("$").strip()
    value = _unwrap_set(value)
    value = value.rstrip(".,;:").strip()
    if not value:
        return None
    if value in {"-", "+", "="}:
        return None

    value = _apply_frac(value)
    value = _apply_sqrt(value)
    value = value.replace("\\cdot", "*").replace("\\times", "*")
    value = value.replace("^", "**")
    value = value.replace(" ", "")

    # Bỏ tiền tố kiểu "x = ..." nếu còn sót.
    if "=" in value:
        value = value.rsplit("=", 1)[1]

    # Cặp toạ độ/nghiệm: "(1,2)" -> (1, 2).
    tuple_match = re.fullmatch(r"\(([^()]+)\)", value)
    if tuple_match is not None and "," in tuple_match.group(1):
        components = []
        for part in tuple_match.group(1).split(","):
            component = _to_value(part)
            if component is None:
                return None
            components.append(component)
        return tuple(components)

    # Biểu thức số đóng hoàn toàn: ((1)/(2)), sqrt(16), 2**3...
    evaluated = _safe_eval(value)
    if evaluated is not None:
        return evaluated

    # Phần trăm.
    if value.endswith("%"):
        number = _to_value(value[:-1])
        if isinstance(number, (int, float)):
            return number / 100
        return None

    # Số nguyên/thập phân.
    plain = re.fullmatch(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", value)
    if plain:
        text = value
        if text.startswith("+"):
            text = text[1:]
        if "." in text:
            try:
                number = float(text)
            except ValueError:
                return None
            if not math.isfinite(number):
                return None
            return int(number) if number.is_integer() and abs(number) < 1e15 else number
        try:
            return int(text)
        except ValueError:
            return None

    # Phân số đơn giản a/b.
    fraction = re.fullmatch(r"([+-]?\d+)/(\d+)", value)
    if fraction:
        numerator, denominator = int(fraction.group(1)), int(fraction.group(2))
        if denominator == 0:
            return None
        if numerator % denominator == 0:
            return numerator // denominator
        return numerator / denominator

    # Biểu thức tượng trưng: giữ chuỗi đã chuẩn hoá (bỏ ** về ^ cho quen thuộc).
    if re.fullmatch(r"[A-Za-z0-9_+\-*/().]+", value):
        for word in re.findall(r"[A-Za-z]{1,}", value):
            if word.lower() not in _SYMBOLIC_WHITELIST and len(word) > 1:
                return None
        symbolic = value.replace("**", "^")
        # sqrt(4) -> 2 nếu là số chính phương.
        root = re.fullmatch(r"sqrt\((\d+(?:\.\d+)?)\)", symbolic)
        if root:
            try:
                number = float(root.group(1))
            except ValueError:
                return symbolic
            square = math.sqrt(number)
            if square.is_integer():
                return int(square)
            # Giữ chính xác: sqrt(2) thay vì 1.4142135...
            return symbolic
        return symbolic
    return None


# ---------------------------------------------------------------------------
# Tách danh sách giá trị
# ---------------------------------------------------------------------------


def _split_top_level(text: str, separators: str = ",;") -> list[str]:
    """Tách theo dấu phân cách nhưng bỏ qua phần trong ``{}``/``()``."""

    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for char in text:
        if char in "{(":
            depth += 1
        elif char in "})":
            depth = max(depth - 1, 0)
        if depth == 0 and char in separators:
            parts.append("".join(current))
            current = []
            continue
        current.append(char)
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def _strip_assignment_prefix(text: str) -> str:
    """Bỏ tiền tố ``S =`` / ``x \\in`` / ``x =`` ở đầu chuỗi."""

    value = text.strip()
    # x \in {...} / x ∈ {...}
    in_match = re.search(r"(?:\\in|∈)\s*", value)
    if in_match is not None:
        value = value[in_match.end():]
    # S = {...} hoặc x = ... (chỉ một chữ cái/tên ngắn trước dấu =)
    assignment = re.match(r"^[A-Za-z](?:_\{?[A-Za-z0-9]+\}?)?\s*=\s*(?![=<>])", value)
    if assignment is not None:
        value = value[assignment.end():]
    return value.strip()


def _unwrap_set(text: str) -> str:
    value = text.strip()
    while value.startswith("{") and value.endswith("}"):
        close = _find_closing_brace(value, 0)
        if close != len(value) - 1:
            break
        value = value[1:-1].strip()
    return value


def _expand_pm(value: str) -> list[str]:
    """Mở rộng ``±2`` / ``1 ± sqrt(2)`` thành hai nghiệm."""

    if "±" in value:
        marker, plus, minus = "±", "+", "-"
    elif "∓" in value:
        marker, plus, minus = "∓", "-", "+"
    else:
        return [value]
    index = value.index(marker)
    left = value[:index].rstrip()
    right = value[index + len(marker):].lstrip()
    return [f"{left}{plus}{right}", f"{left}{minus}{right}"]


def _split_values(content: str) -> list[str]:
    """Tách nội dung đáp án thành các token giá trị."""

    value = _clean_content(content)
    if not value:
        return []

    # Số thập phân kiểu Việt Nam viết dính: "0,5" (không có dấu cách).
    if re.fullmatch(r"[+-]?\d+,\d+", value):
        return [value.replace(",", ".")]

    # Nhiều phép gán: x_1 = 1, x_2 = 2 hoặc x = 2, y = -1.
    assignments = re.findall(
        r"[A-Za-z](?:_\{?[A-Za-z0-9]+\}?)?\s*=\s*([^,;]+?)"
        r"(?=(?:\s*[,;]\s*[A-Za-z](?:_\{?[A-Za-z0-9]+\}?)?\s*=)|$)",
        value,
    )
    if len(assignments) >= 2:
        tokens: list[str] = []
        for item in assignments:
            tokens.extend(_expand_item(item))
        return tokens

    value = _strip_assignment_prefix(value)
    # "and"/"hoặc"/"và" nối các nghiệm.
    value = re.sub(r"\s+(?:and|or|và|va|hoặc|hoac)\s+", ",", value)
    value = _unwrap_set(value)

    # Nghiệm dạng ±a: tách thành hai giá trị.
    pm_variants = _expand_pm(value)
    if len(pm_variants) > 1:
        tokens: list[str] = []
        for variant in pm_variants:
            tokens.extend(_expand_item(variant))
        return tokens

    # Nếu còn nhiều dấu "=" (mỗi nghiệm một dấu), lấy vế phải từng phần.
    if value.count("=") >= 1:
        parts = _split_top_level(value)
        if len(parts) > 1 and all("=" in part for part in parts):
            return [
                token
                for part in parts
                for token in _expand_item(part.rsplit("=", 1)[1])
            ]
        value = value.rsplit("=", 1)[1]

    return _expand_item(value)


def _expand_item(item: str) -> list[str]:
    """Tách một mục thành nhiều giá trị nếu là tập/danh sách."""

    value = _unwrap_set(item.strip())
    if not value:
        return []
    parts = _split_top_level(value)
    if len(parts) <= 1:
        return [value]
    tokens: list[str] = []
    for part in parts:
        tokens.extend(_expand_item(part))
    return tokens


# ---------------------------------------------------------------------------
# API công khai
# ---------------------------------------------------------------------------


def render_answer(normalized) -> str:
    """Kết xuất list giá trị thành chuỗi mà ``check_answer`` hiểu được."""

    if isinstance(normalized, dict):
        values = normalized.get("answer") or []
    elif isinstance(normalized, (list, tuple)):
        values = list(normalized)
    else:
        values = [normalized]
    return ", ".join(_format_value(value) for value in values)


def _format_value(value) -> str:
    if isinstance(value, tuple):
        return "(" + ", ".join(_format_value(item) for item in value) + ")"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def needs_extraction(text: str) -> bool:
    """Chuỗi có dấu hiệu là đầu ra thô của LLM (boxed/LaTeX/think) không?"""

    if not isinstance(text, str) or not text:
        return False
    return bool(_LLM_MARKERS_RE.search(text))


def normalize_answer(raw_output: str) -> dict:
    """Chuẩn hoá mọi format đầu ra LLM về cấu trúc thống nhất.

    Trả về dict::

        {
            "success": True/False,
            "answer": [giá trị, ...] hoặc None,
            "format": "boxed" | "set_notation" | "set_declaration"
                      | "assignment_list" | "plain" | "failed",
            "raw_extracted": "nội dung đã trích xuất",
            "normalized": "1, 2",
        }
    """

    raw = raw_output if isinstance(raw_output, str) else str(raw_output or "")
    text = _strip_think(raw)

    candidates: list[tuple[str, str]] = []
    boxed = extract_boxed_contents(text)
    if boxed:
        content = boxed[-1].strip()
        # \boxed{x \in (1; 2)} / \boxed{x ∈ [1; 2)} -> interval (không phải boxed số).
        in_match = re.search(
            r"(?:\\in|∈)\s*([\[(][^\[\]()]*[\)\]])", content
        )
        if in_match is not None:
            interval = in_match.group(1).strip()
            return {
                "success": True,
                "answer": [interval],
                "format": "interval",
                "raw_extracted": content[:200],
                "normalized": interval,
            }
        candidates.append(("boxed", content))
    else:
        in_match = re.search(
            r"(?:\\in|∈)\s*([\[(][^\[\]()]*[\)\]])", text
        )
        if in_match is not None:
            interval = in_match.group(1).strip()
            return {
                "success": True,
                "answer": [interval],
                "format": "interval",
                "raw_extracted": interval[:200],
                "normalized": interval,
            }
        in_match = re.search(
            r"(?:\\in|∈)\s*\\?(\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\})", text
        )
        if in_match is not None:
            candidates.append(("set_notation", in_match.group(1)))
        set_match = re.search(r"(?:^|[^A-Za-z])S\s*=\s*\\?(\{[^{}]*\})", text)
        if set_match is not None:
            candidates.append(("set_declaration", set_match.group(1)))
        subscript_match = re.search(
            r"[A-Za-z]_\{?[A-Za-z0-9]+\}?\s*=\s*[^,;]+[,;]\s*[A-Za-z]_\{?",
            text,
        )
        if subscript_match is not None:
            candidates.append(("assignment_list", subscript_match.group(0)))
        if not candidates:
            candidates.append(("plain", text))

    for fmt, content in candidates:
        values = []
        for token in _split_values(content):
            value = _to_value(token)
            if value is not None and value not in values:
                values.append(value)
        if values:
            result = {
                "success": True,
                "answer": values,
                "format": fmt,
                "raw_extracted": content.strip()[:200],
                "normalized": render_answer(values),
            }
            return result

    return {
        "success": False,
        "answer": None,
        "format": "failed",
        "raw_extracted": text.strip()[:200],
        "normalized": "",
    }


def try_check_answer(question: str, raw_answer: str):
    """Chuẩn hoá rồi kiểm tra bằng ``math_constraints``.

    Trả dict ``{is_valid, mc_status, detail}`` hoặc ``None`` nếu không import
    được package (thiếu dependency nặng).
    """

    normalized = normalize_answer(raw_answer)
    if not normalized["success"]:
        return None
    try:
        from math_constraints.domain import check_answer
    except Exception:  # noqa: BLE001
        try:
            from .domain import check_answer  # type: ignore
        except Exception:  # noqa: BLE001
            return None
    report = check_answer(question, normalized["normalized"])
    return {
        "is_valid": report.overall_status.name == "PASS",
        "mc_status": report.overall_status.name,
        "detail": f"Format: {normalized['format']}, Status: {report.overall_status.name}",
    }
