"""Kiểm tra bước tính trong bài hình học không gian (STEP-10).

Phạm vi hiện tại (chỉ nhận khi đề nêu đủ dữ kiện; thiếu thì bỏ qua, không
bao giờ báo sai oan):

- Hình chóp ``S.ABC`` có đáy ``ABC`` là tam giác đều cạnh ``a`` (hoặc ``k·a``).
- ``SA`` vuông góc với mặt phẳng đáy ``(ABC)``.
- Góc giữa ``SB`` và mặt phẳng đáy bằng ``θ°`` (hoặc góc ``SBA = θ°``).

Từ đề suy ra bằng SymPy: ``SA = AB·tan θ`` và ``V = (1/3)·S_ABC·SA``.
Nếu bài làm ghi giá trị cuối cùng của ``SA`` hoặc ``V`` khác giá trị đúng
thì trả ``FAIL`` kèm bằng chứng. Mẫu lỗi: đề cho góc 60° nên ``SA = a√3``
nhưng bài làm ghi ``SA = 3a``.

Đây là luật bổ sung của bộ chấm bài (``STEP-10``), không tự sửa đáp án.
"""

from __future__ import annotations

import re
from typing import Any

import sympy as sp

from .context import normalize_text
from .parser import parse_expression
from .status import ConstraintResult, fail_result, pass_result

RULE_ID = "STEP-10"
RULE_ID_VOLUME = "STEP-11"
RULE_ID_CONE = "STEP-12"

_STOP_COMMANDS = (
    "\\quad",
    "\\qquad",
    "\\longrightarrow",
    "\\rightarrow",
    "\\Rightarrow",
    "\\Leftarrow",
    "\\Leftrightarrow",
    "\\to",
    "\\text",
    "\\mbox",
    "\\hspace",
)

_SA_RE = re.compile(r"(?<![A-Za-z\\])SA\s*=")
_V_RE = re.compile(
    r"(?<![A-Za-z\\])V(?:_\{[^{}]{0,16}\}|_[A-Za-z.]{1,10})?\s*="
)

# Từ nối đứng ngay trước một vế trái ("ta có SA = ...", "nên SA = ...").
_CONNECTOR_WORDS = {
    "nen",
    "ta",
    "co",
    "suy",
    "ra",
    "thi",
    "vay",
    "la",
    "ma",
    "do",
    "khi",
    "voi",
    "va",
    "hay",
    "hoac",
    "duoc",
    "neu",
    "trong",
    "tinh",
    "the",
    "luan",
}


def _is_lhs_start(text: str, start: int) -> bool:
    """True khi vị trí ``start`` là đầu một vế trái, không nằm trong tích.

    Tránh nhận nhầm ``SA =`` trong chuỗi ``... \\cdot S_{ABC} \\cdot SA = ...``.
    """

    index = start - 1
    while index >= 0 and text[index] in " \t":
        index -= 1
    if index < 0:
        return True
    char = text[index]
    if char in "$.;,:!?(\n\r":
        return True
    if char.isalpha():
        word_start = index
        while word_start >= 0 and (
            text[word_start].isalpha() or text[word_start] == "\\"
        ):
            word_start -= 1
        word = normalize_text(text[word_start + 1 : index + 1]).strip()
        return word in _CONNECTOR_WORDS
    return False

_DEGREE_SUFFIX = r"(?:\^\s*\{?\s*(?:circ|o|0)\s*\}?|°|do\b)"

_ANGLE_RE = re.compile(
    r"goc\s+giua[^.;]{0,80}?\bsb\b[^.;]{0,80}?\bbang\s+\$?\s*"
    r"(\d+(?:[.,]\d+)?)\s*" + _DEGREE_SUFFIX,
)
_SBA_ANGLE_RE = re.compile(
    r"\bsba\b[^.;]{0,20}?(\d+(?:[.,]\d+)?)\s*" + _DEGREE_SUFFIX
)

# Dấu vết của bước tính thể tích: diện tích đáy S_ABC hoặc hệ số 1/3.
_VOLUME_WORK_RE = re.compile(
    r"(?:S_\{?(?:ABC|abc)\}?|S_(?:day|đáy)|dien\s*tich|diện\s*tích|"
    r"\\[dt]?frac\s*\{?\s*1\s*\}?\s*\{?\s*3\s*\}?|1\s*/\s*3)"
)


def _angle_degrees(norm: str) -> str | None:
    for pattern in (_ANGLE_RE, _SBA_ANGLE_RE):
        match = pattern.search(norm)
        if match is not None:
            return match.group(1).replace(",", ".")
    return None


def _extract_spec(question: str) -> dict[str, Any] | None:
    """Đọc dữ kiện hình chóp từ đề. Trả ``None`` nếu không đủ chắc chắn."""

    norm = normalize_text(str(question or ""))
    if "hinh chop" not in norm:
        return None
    if not re.search(r"\bs\.?abc\b", norm):
        return None
    # Nhận cả chữ ("SA vuông góc") lẫn ký hiệu ("SA ⊥", "SA \\perp", "SA \\bot").
    if not re.search(
        r"\bsa\b[^.;]{0,25}(?:vuong\s+goc|\u22a5|\bperp\b|\bbot\b)", norm
    ):
        return None
    if "day" not in norm and "(abc)" not in norm:
        return None
    if "tam giac deu" not in norm:
        return None
    side_match = re.search(
        r"\bcanh\s+\$?\s*(?:(\d+)\s*)?([a-z])\$?(?![a-z0-9])", norm
    )
    if side_match is None:
        return None
    angle_text = _angle_degrees(norm)
    if angle_text is None:
        return None
    try:
        angle = sp.Rational(angle_text)
        degrees = float(angle)
    except (TypeError, ValueError):
        return None
    if not (0 < degrees < 90):
        return None

    symbol = sp.Symbol(side_match.group(2), positive=True)
    side = sp.Integer(side_match.group(1) or 1) * symbol
    theta = angle * sp.pi / 180
    sa_true = sp.simplify(side * sp.tan(theta))
    area = sp.sqrt(3) / 4 * side**2
    volume_true = sp.simplify(sp.Rational(1, 3) * area * sa_true)
    return {
        "symbol": symbol,
        "side": side,
        "angle_text": angle_text,
        "sa": sa_true,
        "volume": volume_true,
    }


def _prepare(raw: str) -> str:
    """Chuẩn hoá nhẹ để ``parse_expression`` đọc được các dạng LaTeX phổ biến."""

    text = raw.strip().strip("$").strip()
    text = re.sub(r"\\(?:left|right|,|;|!|:)", "", text)
    text = text.replace("\\cdot", "*").replace("\\times", "*").replace("\\,", " ")
    text = text.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    text = text.replace("−", "-").replace("·", "*").replace("√", "\\sqrt")
    text = re.sub(r"\\sqrt\s*([0-9A-Za-z])", r"\\sqrt{\1}", text)
    # a\sqrt{3} / a√3 -> a*\sqrt{3}: parser tách "asqrt" thành các chữ cái rời.
    text = re.sub(r"(?<=[0-9A-Za-z}])\s*\\sqrt", r"*\\sqrt", text)
    return text.strip()


def _read_chain(text: str, start: int) -> list[tuple[str, int]]:
    """Đọc các vế phải nối bằng dấu ``=`` kể từ sau một dấu ``=``.

    Trả ``[(biểu thức thô, vị trí bắt đầu)]``. Dừng chuỗi khi gặp ``$``,
    xuống dòng, dấu chấm câu hoặc lệnh LaTeX chuyển ý (``\\quad``,
    ``\\longrightarrow``, ``\\text``...).
    """

    values: list[tuple[str, int]] = []
    length = len(text)
    index = start
    while index < length:
        while index < length and text[index] in " \t":
            index += 1
        if index >= length:
            break
        seg_start = index
        depth = 0
        while index < length:
            char = text[index]
            if char in "{(":
                depth += 1
            elif char in "})":
                depth = max(0, depth - 1)
            if depth == 0:
                if char in "\n;$=,":
                    break
                if char == "\\":
                    rest = text[index:]
                    if any(rest.startswith(token) for token in _STOP_COMMANDS):
                        break
                if char == "." and (
                    index + 1 >= length or text[index + 1] in " \t\n$"
                ):
                    break
            index += 1
        raw = text[seg_start:index].strip()
        if raw:
            values.append((raw, seg_start))
        if index < length and text[index] == "=":
            index += 1
            continue
        break
    return values


def _to_expr(raw: str, symbol: sp.Symbol) -> sp.Expr | None:
    expr = parse_expression(_prepare(raw))
    if expr is None or not isinstance(expr, sp.Expr):
        return None
    # Chỉ nhận biểu thức chỉ chứa đúng biến cạnh của đề (vd "a");
    # công thức còn ký hiệu khác (AB, S_{ABC}...) bị bỏ qua.
    if {item.name for item in expr.free_symbols} - {symbol.name}:
        return None
    # Dùng cùng một đối tượng SymPy với giá trị kỳ vọng để so sánh.
    return expr.xreplace(
        {item: symbol for item in expr.free_symbols if item.name == symbol.name}
    )


def _equal(expr: sp.Expr, expected: sp.Expr) -> bool:
    try:
        return bool(sp.simplify(expr - expected) == 0)
    except Exception:  # noqa: BLE001
        return False


def _pretty(expr: sp.Expr) -> str:
    text = sp.sstr(expr)
    return (
        text.replace("sqrt(3)", "√3")
        .replace("**", "^")
        .replace("*", "·")
    )


def _last_value(
    solution: str, pattern: re.Pattern[str], symbol: sp.Symbol
) -> tuple[str, sp.Expr, int] | None:
    chosen: tuple[str, sp.Expr, int] | None = None
    for match in pattern.finditer(solution):
        if not _is_lhs_start(solution, match.start()):
            continue
        for raw, position in _read_chain(solution, match.end()):
            expr = _to_expr(raw, symbol)
            if expr is not None:
                chosen = (raw, expr, position)
    return chosen


def _message(name: str, raw: str, expected: sp.Expr, spec: dict[str, Any]) -> str:
    if name == "SA":
        return (
            f"Bước tính SA sai: bài làm ghi SA = {raw}, nhưng từ đề "
            f"SA = AB·tan {spec['angle_text']}° = {_pretty(expected)}."
        )
    if name == "V_thieu_buoc":
        return (
            f"Thiếu bước tính thể tích: bài làm đi thẳng tới kết luận V = {raw} "
            f"mà không tính diện tích đáy S_ABC và không thay vào công thức "
            f"V = (1/3)·S_ABC·SA."
        )
    return (
        f"Bước tính thể tích sai: bài làm ghi V = {raw}, nhưng từ đề "
        f"V = (1/3)·S_đáy·SA = {_pretty(expected)}."
    )


def _check_pyramid_steps(question: str, solution: str) -> list[ConstraintResult]:
    """So giá trị ``SA``/``V`` học sinh ghi với giá trị SymPy tính từ đề."""

    spec = _extract_spec(question)
    if spec is None:
        return []
    solution_text = str(solution or "")
    if not solution_text.strip():
        return []

    symbol: sp.Symbol = spec["symbol"]
    checked: list[str] = []
    targets = (
        ("SA", _SA_RE, spec["sa"]),
        ("V", _V_RE, spec["volume"]),
    )
    for name, pattern, expected in targets:
        chosen = _last_value(solution_text, pattern, symbol)
        if chosen is None:
            continue
        raw, expr, _position = chosen
        checked.append(name)
        if _equal(expr, expected):
            continue
        return [
            fail_result(
                RULE_ID,
                _message(name, raw, expected, spec),
                offending_value=raw,
                source="solid_steps",
            )
        ]
    if checked:
        if "V" in checked and not _VOLUME_WORK_RE.search(solution_text):
            chosen = _last_value(solution_text, _V_RE, symbol)
            raw = chosen[0] if chosen is not None else ""
            return [
                fail_result(
                    RULE_ID_VOLUME,
                    _message("V_thieu_buoc", raw, spec["volume"], spec),
                    offending_value=raw,
                    source="solid_steps",
                )
            ]
        return [
            pass_result(
                RULE_ID,
                f"Kiểm tra bước tính {', '.join(checked)} theo đề: khớp.",
                source="solid_steps",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# STEP-12: bước tính hình nón (đường sinh, diện tích xung quanh)
# ---------------------------------------------------------------------------

_CONE_RADIUS_RE = re.compile(
    r"\bban\s*kinh\s*(?:(?:cua\s+)?hinh\s+(?:non|tru|cau)\s+)?(?:(?:day|duong\s+tron\s+day)\s*)?"
    r"(?:\$?\s*\(?[a-z]\)?\s*\$?\s*)?"
    r"(?:=\s*|bang\s+|la\s+)?\$?\s*(\d+(?:[.,]\d+)?)"
)
_CONE_DIAMETER_RE = re.compile(
    r"\bduong\s*kinh\s*(?:(?:cua\s+)?hinh\s+(?:non|tru|cau)\s+)?(?:(?:day|duong\s+tron\s+day)\s*)?"
    r"(?:\$?\s*\(?[a-z]\)?\s*\$?\s*)?"
    r"(?:=\s*|bang\s+|la\s+)?\$?\s*(\d+(?:[.,]\d+)?)"
)
_CONE_APEX_RE = re.compile(
    r"\b(?:nua\s+)?goc\s*(?:o\s*)?dinh\b[^.;]{0,60}?(\d+(?:[.,]\d+)?)\s*"
    + _DEGREE_SUFFIX
)
_CONE_UNIT_RE = re.compile(
    r"\\text\s*\{[^{}]*\}|\\mathrm\s*\{[^{}]*\}|\\mbox\s*\{[^{}]*\}"
    r"|\(\s*(?:cm|dm|mm|m)\s*(?:\^?\s*\{?\s*[23]\s*\}?)?\s*\)"
    r"|\b(?:cm|dm|mm)\s*(?:\^?\s*\{?\s*[23]\s*\}?)?",
    re.IGNORECASE,
)
_CONE_PATTERNS = {
    "S_xq": re.compile(
        r"(?<![A-Za-z\\])(?:S\s*_\s*\{?\s*xq\s*\}?|Sxq)\s*=", re.IGNORECASE
    ),
    "S_tp": re.compile(
        r"(?<![A-Za-z\\])(?:S\s*_\s*\{?\s*tp\s*\}?|Stp)\s*=", re.IGNORECASE
    ),
    "V": _V_RE,
    "l": re.compile(r"(?<![A-Za-z\\])(?:l|SA)\s*="),
}
_CONE_SPEC_KEYS = {
    "S_xq": "s_xq",
    "S_tp": "s_tp",
    "V": "volume",
    "l": "slant",
}
_CONE_TARGETS = {
    "S_xq": ("diện tích xung quanh", "S_xq", "S_xq = πrl"),
    "S_tp": ("diện tích toàn phần", "S_tp", "S_tp = πr(r + l)"),
    "V": ("thể tích", "V", "V = (1/3)·πr²·h"),
    "l": ("đường sinh", "l", "l = r / sin(góc ở đỉnh / 2)"),
}


def _pretty_cone(expr: sp.Expr) -> str:
    text = sp.sstr(expr)
    text = (
        text.replace("sqrt(3)", "√3")
        .replace("**", "^")
        .replace("*pi", "π")
        .replace("pi", "π")
    )
    return text.replace("*", "·")


def _cone_expr(raw: str) -> sp.Expr | None:
    text = _CONE_UNIT_RE.sub(" ", raw)
    expr = parse_expression(_prepare(text))
    if expr is None or not isinstance(expr, sp.Expr):
        return None
    if expr.free_symbols:
        return None
    try:
        if not expr.is_number:
            return None
    except Exception:  # noqa: BLE001
        return None
    return expr


def _cone_last_value(
    solution: str, pattern: re.Pattern[str]
) -> tuple[str, sp.Expr, int] | None:
    chosen: tuple[str, sp.Expr, int] | None = None
    for match in pattern.finditer(solution):
        if not _is_lhs_start(solution, match.start()):
            continue
        for raw, position in _read_chain(solution, match.end()):
            expr = _cone_expr(raw)
            if expr is not None:
                chosen = (raw, expr, position)
    return chosen


def _extract_cone_spec(question: str) -> dict[str, Any] | None:
    """Đọc bán kính đáy và góc ở đỉnh của hình nón. Thiếu chắc chắn → ``None``."""

    norm = normalize_text(str(question or ""))
    if "hinh non" not in norm:
        return None
    radius_text: str | None = None
    radius_match = _CONE_RADIUS_RE.search(norm)
    if radius_match is not None:
        radius_text = radius_match.group(1).replace(",", ".")
        radius = sp.Rational(radius_text)
    else:
        diameter_match = _CONE_DIAMETER_RE.search(norm)
        if diameter_match is None:
            return None
        radius = sp.Rational(diameter_match.group(1).replace(",", ".")) / 2
        radius_text = sp.sstr(radius)
    apex_match = _CONE_APEX_RE.search(norm)
    if apex_match is not None:
        angle_text = apex_match.group(1).replace(",", ".")
        angle = sp.Rational(angle_text)
        if "nua goc" in norm:
            angle *= 2
    elif "thiet dien qua truc" in norm and "tam giac deu" in norm:
        angle = sp.Integer(60)
        angle_text = "60"
    else:
        return None
    try:
        degrees = float(angle)
    except (TypeError, ValueError):
        return None
    if not (0 < degrees < 180) or radius <= 0:
        return None
    half = angle * sp.pi / 360
    try:
        slant = sp.simplify(radius / sp.sin(half))
        height = sp.simplify(radius / sp.tan(half))
        s_xq = sp.simplify(sp.pi * radius * slant)
        s_tp = sp.simplify(sp.pi * radius * (radius + slant))
        volume = sp.simplify(sp.Rational(1, 3) * sp.pi * radius**2 * height)
    except Exception:  # noqa: BLE001
        return None
    return {
        "radius_text": radius_text,
        "angle_text": angle_text,
        "slant": slant,
        "height": height,
        "s_xq": s_xq,
        "s_tp": s_tp,
        "volume": volume,
    }


def _cone_targets(norm_question: str) -> tuple[str, ...]:
    if "dien tich xung quanh" in norm_question or "dien tich xq" in norm_question:
        return ("S_xq",)
    if "dien tich toan phan" in norm_question or "dien tich tp" in norm_question:
        return ("S_tp",)
    if "the tich" in norm_question:
        return ("V",)
    if "duong sinh" in norm_question:
        return ("l",)
    return ("S_xq", "S_tp", "V", "l")


def check_cone_steps(question: str, solution: str) -> list[ConstraintResult]:
    """So kết quả hình nón (l, S_xq, S_tp, V) học sinh ghi với giá trị SymPy."""

    spec = _extract_cone_spec(question)
    if spec is None:
        return []
    solution_text = str(solution or "")
    if not solution_text.strip():
        return []
    targets = _cone_targets(normalize_text(question))
    checked: list[str] = []
    for name in targets:
        chosen = _cone_last_value(solution_text, _CONE_PATTERNS[name])
        if chosen is None:
            continue
        raw, expr, _position = chosen
        expected = spec[_CONE_SPEC_KEYS[name]]
        checked.append(name)
        if _equal(expr, expected):
            continue
        label, symbol, formula = _CONE_TARGETS[name]
        return [
            fail_result(
                RULE_ID_CONE,
                f"Bước tính {label} sai: bài làm ghi {symbol} = {raw}, nhưng từ đề "
                f"r = {spec['radius_text']} cm, góc ở đỉnh {spec['angle_text']}° "
                f"nên {formula} = {_pretty_cone(expected)}.",
                offending_value=raw,
                source="cone_steps",
            )
        ]
    if checked:
        return [
            pass_result(
                RULE_ID_CONE,
                f"Kiểm tra bước tính {', '.join(checked)} của hình nón theo đề: khớp.",
                source="cone_steps",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# STEP-13: hình trụ, STEP-14: hình cầu, STEP-15: hàm số
# ---------------------------------------------------------------------------

RULE_ID_CYLINDER = "STEP-13"
RULE_ID_SPHERE = "STEP-14"
RULE_ID_FUNCTION = "STEP-15"

_HEIGHT_RE = re.compile(
    r"\bchieu\s*cao\s*(?:(?:cua\s+)?hinh\s+tru\s*)?"
    r"(?:\$?\s*\(?[a-z]\)?\s*\$?\s*)?"
    r"(?:=\s*|bang\s+|la\s+)?\$?\s*(\d+(?:[.,]\d+)?)"
)
_SPHERE_SURFACE_RE = re.compile(
    r"(?<![A-Za-z\\])(?:S\s*_\s*\{?\s*(?:mc|cau|mat\s*cau)\s*\}?|Smc|Scau|S)\s*=",
    re.IGNORECASE,
)
_CYL_TARGETS = {
    "S_xq": ("diện tích xung quanh", "S_xq", "S_xq = 2πrh"),
    "S_tp": ("diện tích toàn phần", "S_tp", "S_tp = 2πr(r + h)"),
    "V": ("thể tích", "V", "V = πr²h"),
}
_SPHERE_TARGETS = {
    "S": ("diện tích mặt cầu", "S", "S = 4πr²"),
    "V": ("thể tích", "V", "V = (4/3)πr³"),
}
_SPHERE_PATTERNS = {"S": _SPHERE_SURFACE_RE, "V": _V_RE}
_TARGET_KEYS = {
    "S_xq": "s_xq",
    "S_tp": "s_tp",
    "V": "volume",
    "l": "slant",
    "S": "surface",
}


def _radius_from_question(norm: str) -> tuple[sp.Rational | None, str | None]:
    """Đọc bán kính hoặc đường kính đáy từ đề. Thiếu → ``(None, None)``."""

    match = _CONE_RADIUS_RE.search(norm)
    if match is not None:
        text = match.group(1).replace(",", ".")
        return sp.Rational(text), text
    match = _CONE_DIAMETER_RE.search(norm)
    if match is not None:
        text = match.group(1).replace(",", ".")
        radius = sp.Rational(text) / 2
        return radius, sp.sstr(radius)
    return None, None


def _targets_for(norm_question: str, available: tuple[str, ...]) -> tuple[str, ...]:
    """Chọn đại lượng đề hỏi (S_xq/S_tp/V/l/S); không rõ thì kiểm tất cả."""

    if "dien tich xung quanh" in norm_question or "dien tich xq" in norm_question:
        return ("S_xq",) if "S_xq" in available else available
    if "dien tich toan phan" in norm_question or "dien tich tp" in norm_question:
        return ("S_tp",) if "S_tp" in available else available
    if "the tich" in norm_question:
        return ("V",) if "V" in available else available
    if "duong sinh" in norm_question:
        return ("l",) if "l" in available else available
    if "dien tich" in norm_question:
        for name in ("S", "S_xq", "S_tp"):
            if name in available:
                return (name,)
    return available


def _extract_cylinder_spec(question: str) -> dict[str, Any] | None:
    norm = normalize_text(str(question or ""))
    if "hinh tru" not in norm:
        return None
    radius, radius_text = _radius_from_question(norm)
    if radius is None or radius <= 0:
        return None
    height_match = _HEIGHT_RE.search(norm)
    if height_match is None:
        return None
    height_text = height_match.group(1).replace(",", ".")
    height = sp.Rational(height_text)
    if height <= 0:
        return None
    return {
        "radius_text": radius_text,
        "height_text": height_text,
        "s_xq": sp.simplify(2 * sp.pi * radius * height),
        "s_tp": sp.simplify(2 * sp.pi * radius * (radius + height)),
        "volume": sp.simplify(sp.pi * radius**2 * height),
    }


def _extract_sphere_spec(question: str) -> dict[str, Any] | None:
    norm = normalize_text(str(question or ""))
    if "hinh cau" not in norm and "mat cau" not in norm:
        return None
    radius, radius_text = _radius_from_question(norm)
    if radius is None or radius <= 0:
        return None
    return {
        "radius_text": radius_text,
        "surface": sp.simplify(4 * sp.pi * radius**2),
        "volume": sp.simplify(sp.Rational(4, 3) * sp.pi * radius**3),
    }


def _check_numeric_targets(
    question: str,
    solution: str,
    spec: dict[str, Any],
    targets: tuple[str, ...],
    patterns: dict[str, re.Pattern[str]],
    labels: dict[str, tuple[str, str, str]],
    *,
    rule_id: str,
    source: str,
    context: str,
) -> list[ConstraintResult]:
    solution_text = str(solution or "")
    if not solution_text.strip():
        return []
    checked: list[str] = []
    for name in targets:
        chosen = _cone_last_value(solution_text, patterns[name])
        if chosen is None:
            continue
        raw, expr, _position = chosen
        checked.append(name)
        expected = spec[_TARGET_KEYS[name]]
        if _equal(expr, expected):
            continue
        label, symbol, formula = labels[name]
        return [
            fail_result(
                rule_id,
                f"Bước tính {label} sai: bài làm ghi {symbol} = {raw}, {context} "
                f"nên {formula} = {_pretty_cone(expected)}.",
                offending_value=raw,
                source=source,
            )
        ]
    if checked:
        return [
            pass_result(
                rule_id,
                f"Kiểm tra bước tính {', '.join(checked)} theo đề: khớp.",
                source=source,
            )
        ]
    return []


def check_cylinder_steps(question: str, solution: str) -> list[ConstraintResult]:
    """So kết quả hình trụ (S_xq, S_tp, V) học sinh ghi với giá trị SymPy."""

    spec = _extract_cylinder_spec(question)
    if spec is None:
        return []
    norm_question = normalize_text(question)
    targets = _targets_for(norm_question, ("S_xq", "S_tp", "V"))
    context = (
        f"nhưng từ đề r = {spec['radius_text']} cm, h = {spec['height_text']} cm"
    )
    return _check_numeric_targets(
        question,
        solution,
        spec,
        targets,
        _CONE_PATTERNS,
        _CYL_TARGETS,
        rule_id=RULE_ID_CYLINDER,
        source="cylinder_steps",
        context=context,
    )


def check_sphere_steps(question: str, solution: str) -> list[ConstraintResult]:
    """So diện tích mặt cầu / thể tích khối cầu học sinh ghi với giá trị SymPy."""

    spec = _extract_sphere_spec(question)
    if spec is None:
        return []
    norm_question = normalize_text(question)
    targets = _targets_for(norm_question, ("S", "V"))
    context = f"nhưng từ đề bán kính r = {spec['radius_text']} cm"
    return _check_numeric_targets(
        question,
        solution,
        spec,
        targets,
        _SPHERE_PATTERNS,
        _SPHERE_TARGETS,
        rule_id=RULE_ID_SPHERE,
        source="sphere_steps",
        context=context,
    )


# ---------------------------------------------------------------------------
# STEP-15: hàm số (giá trị hàm số tại x0, giá trị lớn nhất/nhỏ nhất)
# ---------------------------------------------------------------------------

_FUNC_DEF_RE = re.compile(
    r"(?:y\s*=|f\s*\(\s*x\s*\)\s*=)\s*\$?\s*([^.;$\n]+)"
)
_FUNC_DEF_INNER_RE = re.compile(r"^\s*f\s*\(\s*x\s*\)\s*=\s*")
_FUNC_X0_RE = re.compile(r"\bf\s*\(\s*(-?\d+(?:[.,]\d+)?)\s*\)")
_FUNC_AT_X_RE = re.compile(r"\btai\s+x\s*=\s*(-?\d+(?:[.,]\d+)?)")
_FUNC_EXTREME_RE = re.compile(
    r"(?<![A-Za-z\\])(?:gtln|gtnn|max|min|y)\s*=", re.IGNORECASE
)


def _extract_function_spec(question: str) -> dict[str, Any] | None:
    norm = normalize_text(str(question or ""))
    if "ham so" not in norm:
        return None
    match = _FUNC_DEF_RE.search(norm)
    if match is None:
        return None
    raw = match.group(1).strip()
    raw = _FUNC_DEF_INNER_RE.sub("", raw)
    raw = re.split(
        r"\b(?:tai|va|co|tinh|la|cua|tren)\b", raw, maxsplit=1
    )[0].strip()
    if not raw:
        return None
    expr = parse_expression(_prepare(raw))
    if expr is None or not isinstance(expr, sp.Expr):
        return None
    if {item.name for item in expr.free_symbols} - {"x"}:
        return None
    x_symbol = sp.Symbol("x")
    spec: dict[str, Any] = {"expr": expr, "raw": raw, "kind": None}
    for pattern in (_FUNC_X0_RE, _FUNC_AT_X_RE):
        x0_match = pattern.search(norm)
        if x0_match is not None:
            text = x0_match.group(1).replace(",", ".")
            x0 = sp.Rational(text)
            spec["kind"] = "value"
            spec["x0_text"] = text
            spec["x0"] = x0
            spec["value"] = sp.simplify(
                expr.xreplace({item: x0 for item in expr.free_symbols if item.name == "x"})
            )
            return spec
    wants_max = "gia tri lon nhat" in norm or "gtln" in norm
    wants_min = "gia tri nho nhat" in norm or "gtnn" in norm
    if wants_max or wants_min:
        try:
            poly = sp.Poly(expr, x_symbol)
        except Exception:  # noqa: BLE001
            return None
        if poly.degree() != 2:
            return None
        a_coef, b_coef, c_coef = poly.all_coeffs()
        if a_coef == 0:
            return None
        if wants_max and a_coef > 0:
            return None
        if wants_min and a_coef < 0:
            return None
        spec["kind"] = "extreme"
        spec["value"] = sp.simplify(c_coef - b_coef**2 / (4 * a_coef))
        return spec
    return None


def check_function_steps(question: str, solution: str) -> list[ConstraintResult]:
    """So giá trị hàm số tại x0 hoặc giá trị lớn nhất/nhỏ nhất với SymPy."""

    spec = _extract_function_spec(question)
    if spec is None:
        return []
    solution_text = str(solution or "")
    if not solution_text.strip():
        return []
    if spec["kind"] == "value":
        x0_text = spec["x0_text"]
        pattern = re.compile(
            r"(?<![A-Za-z\\])(?:f\s*\(\s*"
            + re.escape(x0_text)
            + r"\s*\)|y)\s*="
        )
        target_text = f"f({x0_text})"
    else:
        pattern = _FUNC_EXTREME_RE
        target_text = "giá trị lớn nhất/nhỏ nhất của hàm số"
    chosen = _cone_last_value(solution_text, pattern)
    if chosen is None:
        return []
    raw, expr, _position = chosen
    expected = spec["value"]
    if _equal(expr, expected):
        return [
            pass_result(
                RULE_ID_FUNCTION,
                f"Kiểm tra {target_text} theo đề: khớp.",
                source="function_steps",
            )
        ]
    return [
        fail_result(
            RULE_ID_FUNCTION,
            f"Bước tính {target_text} sai: bài làm ghi {raw}, nhưng từ đề "
            f"y = {spec['raw']} nên {target_text} = {_pretty_cone(expected)}.",
            offending_value=raw,
            source="function_steps",
        )
    ]


def check_solid_steps(question: str, solution: str) -> list[ConstraintResult]:
    """Gộp luật chấm bước: chóp, nón, trụ, cầu và hàm số."""

    results = _check_pyramid_steps(question, solution)
    results.extend(check_cone_steps(question, solution))
    results.extend(check_cylinder_steps(question, solution))
    results.extend(check_sphere_steps(question, solution))
    results.extend(check_function_steps(question, solution))
    return results
