"""Rule hình không gian (SOLID-01..03).

Chỉ nhận dữ liệu có cấu trúc: vectơ chỉ phương/pháp tuyến, bán kính, chiều
cao. Thiếu dữ kiện → ``UNKNOWN``; không suy đoán từ văn bản.
"""

from __future__ import annotations

import math
import re
from typing import Sequence

from .context import normalize_text
from .status import ConstraintResult, fail_result, pass_result, unknown_result

_TOL = 1e-6


def _num(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _vector(values: Sequence[float], size: int) -> list[float] | None:
    if len(values) != size:
        return None
    numbers = [_num(value) for value in values]
    if any(value is None for value in numbers):
        return None
    return numbers  # type: ignore[return-value]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _norm(a: Sequence[float]) -> float:
    return math.sqrt(_dot(a, a))


# ---------------------------------------------------------------------------
# SOLID-01: quan hệ đường – mặt
# ---------------------------------------------------------------------------


def check_line_plane_relation(
    direction: Sequence[float],
    normal: Sequence[float],
    relation: str,
) -> ConstraintResult:
    """SOLID-01: đường thẳng song song/vuông góc với mặt phẳng.

    - ``parallel``: ``d · n = 0``;
    - ``perpendicular``: ``d`` cùng phương ``n`` (tích có hướng bằng 0).
    """

    d = _vector(direction, 3)
    n = _vector(normal, 3)
    if d is None or n is None:
        return unknown_result("SOLID-01", "Cần vectơ chỉ phương và pháp tuyến 3 chiều.")
    if _norm(d) == 0 or _norm(n) == 0:
        return fail_result(
            "SOLID-01",
            "Vectơ chỉ phương/pháp tuyến phải khác 0.",
            offending_value={"direction": d, "normal": n},
        )
    key = str(relation or "").strip().lower()
    if key in {"parallel", "song_song"}:
        if abs(_dot(d, n)) > _TOL * _norm(d) * _norm(n):
            return fail_result(
                "SOLID-01",
                "Đường thẳng không song song với mặt phẳng (d·n ≠ 0).",
                offending_value={"dot": _dot(d, n)},
            )
        return pass_result("SOLID-01", "Đường thẳng song song với mặt phẳng.")
    if key in {"perpendicular", "vuong_goc"}:
        cross = (
            d[1] * n[2] - d[2] * n[1],
            d[2] * n[0] - d[0] * n[2],
            d[0] * n[1] - d[1] * n[0],
        )
        if _norm(cross) > _TOL * _norm(d) * _norm(n):
            return fail_result(
                "SOLID-01",
                "Đường thẳng không vuông góc với mặt phẳng (d không cùng phương n).",
                offending_value={"cross": cross},
            )
        return pass_result("SOLID-01", "Đường thẳng vuông góc với mặt phẳng.")
    return unknown_result("SOLID-01", "Chưa xác định được quan hệ cần kiểm tra.")


# ---------------------------------------------------------------------------
# SOLID-02: thiết diện
# ---------------------------------------------------------------------------


def check_section_points_in_plane(
    points: Sequence[Sequence[float]],
    plane: Sequence[float],
) -> ConstraintResult:
    """SOLID-02: mọi đỉnh thiết diện phải nằm trên mặt phẳng cắt."""

    if len(plane) != 4:
        return unknown_result("SOLID-02", "Mặt phẳng cần dạng ax+by+cz+d=0.")
    coefficients = _vector(plane, 4)
    if coefficients is None:
        return unknown_result("SOLID-02", "Không đọc được hệ số mặt phẳng.")
    if not points:
        return unknown_result("SOLID-02", "Không có điểm thiết diện.")
    a, b, c, d = coefficients
    for point in points:
        coordinates = _vector(point, 3)
        if coordinates is None:
            return unknown_result("SOLID-02", "Điểm thiết diện phải có 3 toạ độ.")
        residual = a * coordinates[0] + b * coordinates[1] + c * coordinates[2] + d
        if abs(residual) > 1e-4 * max(1.0, _norm(coordinates)):
            return fail_result(
                "SOLID-02",
                "Có đỉnh thiết diện không nằm trên mặt phẳng cắt.",
                offending_value={"point": coordinates, "residual": residual},
            )
    return pass_result("SOLID-02", "Các đỉnh thiết diện nằm trên mặt phẳng cắt.")


# ---------------------------------------------------------------------------
# SOLID-03: mặt cầu nội/ngoại tiếp khối trụ
# ---------------------------------------------------------------------------


def check_sphere_inscribed_cylinder(
    sphere_radius: float,
    cylinder_radius: float,
    cylinder_height: float,
) -> ConstraintResult:
    """SOLID-03: mặt cầu nội tiếp hình trụ có ``r = R`` và ``h = 2R``."""

    values = [
        _num(sphere_radius),
        _num(cylinder_radius),
        _num(cylinder_height),
    ]
    if any(value is None for value in values):
        return unknown_result("SOLID-03", "Không đọc được bán kính/chiều cao.")
    r, cap_r, height = values  # type: ignore[misc]
    if r <= 0 or cap_r <= 0 or height <= 0:
        return fail_result(
            "SOLID-03",
            "Bán kính và chiều cao phải dương.",
            offending_value={"r": r, "R": cap_r, "h": height},
        )
    if abs(r - cap_r) > 1e-6 or abs(height - 2 * r) > 1e-6:
        return fail_result(
            "SOLID-03",
            "Mặt cầu nội tiếp hình trụ cần r = R và h = 2R.",
            offending_value={"r": r, "R": cap_r, "h": height},
        )
    return pass_result("SOLID-03", "Mặt cầu nội tiếp hình trụ hợp lệ.")


def check_sphere_circumscribed_cylinder(
    sphere_radius: float,
    cylinder_radius: float,
    cylinder_height: float,
) -> ConstraintResult:
    """SOLID-03: mặt cầu ngoại tiếp hình trụ: ``R² = r² + (h/2)²``."""

    values = [
        _num(sphere_radius),
        _num(cylinder_radius),
        _num(cylinder_height),
    ]
    if any(value is None for value in values):
        return unknown_result("SOLID-03", "Không đọc được bán kính/chiều cao.")
    big_r, r, height = values  # type: ignore[misc]
    if big_r <= 0 or r <= 0 or height <= 0:
        return fail_result(
            "SOLID-03",
            "Bán kính và chiều cao phải dương.",
            offending_value={"R": big_r, "r": r, "h": height},
        )
    expected = r * r + (height / 2) ** 2
    if abs(big_r * big_r - expected) > 1e-6 * max(1.0, expected):
        return fail_result(
            "SOLID-03",
            "Mặt cầu ngoại tiếp hình trụ cần R² = r² + (h/2)².",
            offending_value={"R²": big_r * big_r, "r²+(h/2)²": expected},
        )
    return pass_result("SOLID-03", "Mặt cầu ngoại tiếp hình trụ hợp lệ.")


def _number(text: str, pattern: str) -> float | None:
    match = re.search(pattern, normalize_text(text))
    if not match:
        return None
    return _num(match.group(1).replace(",", "."))


def check_solid_text(question: str) -> list[ConstraintResult]:
    """SOLID-03 từ văn bản: mặt cầu nội/ngoại tiếp hình trụ với số liệu rõ."""

    text = normalize_text(question)
    if "hinh tru" not in text or "mat cau" not in text:
        return []
    if "noi tiep" not in text and "ngoai tiep" not in text:
        return []

    cylinder_radius = _number(
        text,
        r"ban kinh\s*(?:day|duong tron day)\s*(?:r\s*)?(?:=|bang|la)?\s*"
        r"(\d+(?:[.,]\d+)?)",
    )
    height = _number(
        text,
        r"chieu cao\s*(?:h\s*)?(?:=|bang|la)?\s*(\d+(?:[.,]\d+)?)",
    )
    sphere_radius = _number(
        text,
        r"ban kinh\s*(?!day)(?:mat cau|cua mat cau)?\s*(?:r\s*)?"
        r"(?:=|bang|la)\s*(\d+(?:[.,]\d+)?)",
    )
    if cylinder_radius is None or height is None or sphere_radius is None:
        return []

    if "noi tiep" in text:
        return [
            check_sphere_inscribed_cylinder(
                sphere_radius, cylinder_radius, height
            )
        ]
    return [
        check_sphere_circumscribed_cylinder(
            sphere_radius, cylinder_radius, height
        )
    ]
