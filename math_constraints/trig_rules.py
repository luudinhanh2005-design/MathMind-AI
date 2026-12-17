"""TRG-01/02: miền giá trị lượng giác và nhập nhằng độ/radian.

Nguyên tắc an toàn:

- ``TRG-01`` chỉ FAIL khi một khẳng định ``sin u = k`` / ``cos u = k`` có
  ``|k| > 1`` (vô nghiệm thực). Mọi trường hợp khác trả ``None`` hoặc PASS.
- ``TRG-02`` chỉ trả ``UNKNOWN`` khi đề không nêu đơn vị góc mà đáp án lại
  dùng góc trần, khiến hai cách hiểu (độ/radian) cho kết quả khác nhau.
  Không bao giờ FAIL vì lý do này.
"""

from __future__ import annotations

import re

import sympy as sp

from .context import detect_angle_unit
from .parser import parse_expression, to_float
from .status import ConstraintResult, Status, fail_result, pass_result, unknown_result

_DEGREE_MARKER_RE = re.compile(
    r"°|\^\s*\{?\s*\\(?:circ|degree)\b|\\degree\b|\bdegrees?\b|\bdeg\b|\bđộ\b",
    re.IGNORECASE,
)
_RADIAN_MARKER_RE = re.compile(r"\\pi\b|\bpi\b|π|\bradians?\b|\brad\b", re.IGNORECASE)

_BARE_TRIG_ANGLE_RE = re.compile(
    r"(?<![A-Za-z])(?:sin|cos|tan|cot)\s*\(?\s*[+-]?\d+(?:[.,]\d+)?\s*\)?",
    re.IGNORECASE,
)

_TOL = 1e-7


def explicit_angle_unit(text: str) -> str:
    """``"deg"`` / ``"rad"`` nếu chuỗi nêu rõ đơn vị góc, ngược lại ``""``."""

    if not isinstance(text, str) or not text.strip():
        return ""
    if _DEGREE_MARKER_RE.search(text):
        return "deg"
    if _RADIAN_MARKER_RE.search(text):
        return "rad"
    return ""


def parse_angle(text: str, assume: str = "") -> sp.Expr | None:
    """Parse một góc về **radian**.

    - Có ký hiệu độ sẵn → ``parse_expression`` đã đổi sang radian.
    - Góc trần + ``assume="deg"`` → nhân ``pi/180``.
    - Góc trần + ``assume="rad"``/rỗng → giữ nguyên.
    """

    value = parse_expression(text)
    if value is None:
        return None
    if explicit_angle_unit(text) == "deg":
        return value
    if assume == "deg":
        return value * sp.pi / 180
    return value


def _compare(left: sp.Expr, right: sp.Expr) -> Status:
    try:
        difference = sp.simplify(left - right)
        if difference == 0:
            return Status.PASS
        number = to_float(difference)
    except Exception:  # noqa: BLE001
        return Status.UNKNOWN
    if number is None:
        return Status.UNKNOWN
    scale = max(1.0, abs(number))
    if abs(number) <= _TOL * scale:
        return Status.PASS
    if abs(number) > 100 * _TOL * scale:
        return Status.FAIL
    return Status.UNKNOWN


def angles_equivalent(a: str, b: str, question: str = "") -> Status:
    """So hai giá trị góc, có xét đơn vị độ/radian.

    - Cả hai nêu rõ đơn vị, hoặc cả hai đều trần → so trực tiếp.
    - Một bên nêu rõ, bên kia trần: dùng đơn vị trong ``question`` nếu có.
    - Không có manh mối → thử cả hai cách hiểu; chỉ kết luận khi chúng thống
      nhất, ngược lại ``UNKNOWN``.
    """

    left = parse_expression(a)
    right = parse_expression(b)
    if left is None or right is None:
        return Status.UNKNOWN

    unit_a = explicit_angle_unit(a)
    unit_b = explicit_angle_unit(b)
    question_unit = detect_angle_unit(question)

    if bool(unit_a) == bool(unit_b):
        # Cùng rõ hoặc cùng trần: cùng thang đo.
        return _compare(left, right)

    if unit_a:
        # a rõ, b trần.
        if question_unit:
            assumed = parse_angle(b, question_unit)
            return Status.UNKNOWN if assumed is None else _compare(left, assumed)
        as_rad = parse_angle(b, "rad")
        as_deg = parse_angle(b, "deg")
        if as_rad is None or as_deg is None:
            return Status.UNKNOWN
        first = _compare(left, as_rad)
        second = _compare(left, as_deg)
        return first if first is second else Status.UNKNOWN

    # b rõ, a trần.
    if question_unit:
        assumed = parse_angle(a, question_unit)
        return Status.UNKNOWN if assumed is None else _compare(assumed, right)
    as_rad = parse_angle(a, "rad")
    as_deg = parse_angle(a, "deg")
    if as_rad is None or as_deg is None:
        return Status.UNKNOWN
    first = _compare(as_rad, right)
    second = _compare(as_deg, right)
    return first if first is second else Status.UNKNOWN


def check_trig_range(text: str) -> ConstraintResult | None:
    """``TRG-01``: khẳng định ``sin u = k`` / ``cos u = k`` với ``|k| > 1``.

    Chỉ nhận phương trình có **một** vế trái đúng dạng ``c·sin(u)`` hoặc
    ``c·cos(u)`` với ``c`` là hằng số; mọi trường hợp khác (hệ số là biến,
    nhiều hàm lượng giác, bình phương, tham số) đều trả ``None``.
    """

    if not isinstance(text, str) or not text.strip():
        return None

    from .parser import extract_equations

    equations = extract_equations(text)
    if len(equations) != 1:
        return None
    left, right = equations[0]
    if right.free_symbols:
        return None

    atoms = list(left.atoms(sp.sin, sp.cos))
    if len(atoms) != 1:
        return None
    atom = atoms[0]
    if not isinstance(atom, (sp.sin, sp.cos)):
        return None

    try:
        coefficient = sp.simplify(left / atom)
    except Exception:  # noqa: BLE001
        return None
    if coefficient.free_symbols:
        return None
    coefficient_value = to_float(coefficient)
    rhs_value = to_float(right)
    if coefficient_value is None or rhs_value is None or coefficient_value == 0:
        return None

    ratio = rhs_value / coefficient_value
    func = atom.func.__name__
    if abs(ratio) > 1 + 1e-9:
        return fail_result(
            "TRG-01",
            f"{func} không thể nhận giá trị {sp.sstr(right)} (ngoài đoạn [-1; 1]).",
            offending_value=sp.sstr(right),
        )
    return pass_result("TRG-01", f"{func} nhận giá trị trong đoạn [-1; 1].")


def check_angle_ambiguity(question: str, answer: str) -> ConstraintResult | None:
    """``TRG-02``: cảnh báo nhập nhằng độ/radian, chỉ trả ``UNKNOWN``."""

    if not isinstance(answer, str) or not answer.strip():
        return None
    if detect_angle_unit(question) or explicit_angle_unit(answer):
        return None
    if not _BARE_TRIG_ANGLE_RE.search(answer):
        return None
    return unknown_result(
        "TRG-02",
        "Đề không nêu đơn vị góc và đáp án dùng góc trần: không phân biệt được độ/radian.",
    )
