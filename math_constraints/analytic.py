"""Rule hình giải tích Oxy/Oxyz (OXY-01..05, OXYZ-01..04).

Các hàm nhận **toạ độ đã có cấu trúc** (số thực). Nếu thiếu toạ độ hoặc dữ
kiện không khớp chiều, trả ``UNKNOWN``. Không đọc đề bằng regex để tránh chấm
oan khi toạ độ bị nhập nhằng.
"""

from __future__ import annotations

import math
from typing import Sequence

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


def _floats(values: Sequence) -> list[float] | None:
    numbers = [_num(value) for value in values]
    if any(value is None for value in numbers):
        return None
    return numbers  # type: ignore[return-value]


def _close(a: float, b: float, tol: float = _TOL) -> bool:
    return abs(a - b) <= tol


# ---------------------------------------------------------------------------
# Oxy
# ---------------------------------------------------------------------------


def check_point_on_line(
    x: float, y: float, a: float, b: float, c: float
) -> ConstraintResult:
    """OXY-01: ``A(x; y)`` thuộc ``ax + by + c = 0``."""

    values = _floats([x, y, a, b, c])
    if values is None:
        return unknown_result("OXY-01", "Không đọc được toạ độ/hệ số đường thẳng.")
    x, y, a, b, c = values
    if _close(a, 0) and _close(b, 0):
        return unknown_result("OXY-01", "Đường thẳng không hợp lệ (a = b = 0).")
    residual = a * x + b * y + c
    if abs(residual) > 1e-4 * max(1.0, abs(a * x), abs(b * y), abs(c)):
        return fail_result(
            "OXY-01",
            "Điểm không thuộc đường thẳng (thay toạ độ không thoả phương trình).",
            offending_value={"residual": residual},
        )
    return pass_result("OXY-01", "Điểm thuộc đường thẳng.")


def check_point_on_line_slope(
    x: float, y: float, slope: float, intercept: float
) -> ConstraintResult:
    """OXY-01: kiểm tra ``y = m·x + b``."""

    values = _floats([x, y, slope, intercept])
    if values is None:
        return unknown_result("OXY-01", "Không đọc được toạ độ/hệ số đường thẳng.")
    x, y, m, b = values
    residual = y - (m * x + b)
    if abs(residual) > 1e-6 * max(1.0, abs(y), abs(m * x), abs(b)):
        return fail_result(
            "OXY-01",
            "Điểm không thuộc đường thẳng y = m·x + b.",
            offending_value={"residual": residual},
        )
    return pass_result("OXY-01", "Điểm thuộc đường thẳng y = m·x + b.")


def check_point_circle_coordinates(
    x: float, y: float, center_x: float, center_y: float, radius: float
) -> ConstraintResult:
    """OXY-02: vị trí điểm so với đường tròn ``(C): (x−a)² + (y−b)² = R²``."""

    values = _floats([x, y, center_x, center_y, radius])
    if values is None:
        return unknown_result("OXY-02", "Không đọc được toạ độ tâm/bán kính.")
    x, y, cx, cy, r = values
    if r <= 0:
        return fail_result("OXY-02", "Bán kính phải dương.", offending_value=r)
    distance = math.hypot(x - cx, y - cy)
    if distance > r + 1e-6:
        return fail_result(
            "OXY-02",
            "Điểm không nằm trong/trên đường tròn.",
            offending_value={"distance": distance, "radius": r},
        )
    return pass_result("OXY-02", "Điểm nằm trong hoặc trên đường tròn.")


def check_point_on_circle_coordinates(
    x: float, y: float, center_x: float, center_y: float, radius: float
) -> ConstraintResult:
    """OXY-02: điểm thuộc đường tròn."""

    values = _floats([x, y, center_x, center_y, radius])
    if values is None:
        return unknown_result("OXY-02", "Không đọc được toạ độ tâm/bán kính.")
    x, y, cx, cy, r = values
    if r <= 0:
        return fail_result("OXY-02", "Bán kính phải dương.", offending_value=r)
    distance = math.hypot(x - cx, y - cy)
    if not _close(distance, r, 1e-6 * max(1.0, r)):
        return fail_result(
            "OXY-02",
            "Điểm không thuộc đường tròn.",
            offending_value={"distance": distance, "radius": r},
        )
    return pass_result("OXY-02", "Điểm thuộc đường tròn.")


def check_vectors_parallel_2d(
    x1: float, y1: float, x2: float, y2: float
) -> ConstraintResult:
    """OXY-03: hai vectơ cùng phương khi ``x1·y2 − x2·y1 = 0``."""

    values = _floats([x1, y1, x2, y2])
    if values is None:
        return unknown_result("OXY-03", "Không đọc được toạ độ hai vectơ.")
    x1, y1, x2, y2 = values
    cross = x1 * y2 - x2 * y1
    if abs(cross) > 1e-6 * max(1.0, abs(x1 * y2), abs(x2 * y1)):
        return fail_result(
            "OXY-03",
            "Hai vectơ không cùng phương.",
            offending_value={"cross": cross},
        )
    return pass_result("OXY-03", "Hai vectơ cùng phương.")


def check_vectors_perpendicular_2d(
    x1: float, y1: float, x2: float, y2: float
) -> ConstraintResult:
    """OXY-03: hai vectơ vuông góc khi tích vô hướng bằng 0."""

    values = _floats([x1, y1, x2, y2])
    if values is None:
        return unknown_result("OXY-03", "Không đọc được toạ độ hai vectơ.")
    x1, y1, x2, y2 = values
    dot = x1 * x2 + y1 * y2
    if abs(dot) > 1e-6 * max(1.0, math.hypot(x1, y1) * math.hypot(x2, y2)):
        return fail_result(
            "OXY-03",
            "Hai vectơ không vuông góc.",
            offending_value={"dot": dot},
        )
    return pass_result("OXY-03", "Hai vectơ vuông góc.")


# ---------------------------------------------------------------------------
# Oxyz
# ---------------------------------------------------------------------------


def check_point_on_plane(
    x: float, y: float, z: float, a: float, b: float, c: float, d: float
) -> ConstraintResult:
    """OXYZ-01: ``A(x;y;z)`` thuộc mặt phẳng ``ax+by+cz+d=0``."""

    values = _floats([x, y, z, a, b, c, d])
    if values is None:
        return unknown_result("OXYZ-01", "Không đọc được toạ độ/hệ số mặt phẳng.")
    x, y, z, a, b, c, d = values
    if _close(a, 0) and _close(b, 0) and _close(c, 0):
        return unknown_result("OXYZ-01", "Mặt phẳng không hợp lệ (a = b = c = 0).")
    residual = a * x + b * y + c * z + d
    if abs(residual) > 1e-4 * max(1.0, abs(a * x), abs(b * y), abs(c * z), abs(d)):
        return fail_result(
            "OXYZ-01",
            "Điểm không thuộc mặt phẳng.",
            offending_value={"residual": residual},
        )
    return pass_result("OXYZ-01", "Điểm thuộc mặt phẳng.")


def check_point_on_sphere(
    x: float,
    y: float,
    z: float,
    center_x: float,
    center_y: float,
    center_z: float,
    radius: float,
) -> ConstraintResult:
    """OXYZ-02: điểm thuộc mặt cầu."""

    values = _floats([x, y, z, center_x, center_y, center_z, radius])
    if values is None:
        return unknown_result("OXYZ-02", "Không đọc được toạ độ tâm/bán kính.")
    x, y, z, cx, cy, cz, r = values
    if r <= 0:
        return fail_result("OXYZ-02", "Bán kính phải dương.", offending_value=r)
    distance = math.sqrt(
        (x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2
    )
    if not _close(distance, r, 1e-6 * max(1.0, r)):
        return fail_result(
            "OXYZ-02",
            "Điểm không thuộc mặt cầu.",
            offending_value={"distance": distance, "radius": r},
        )
    return pass_result("OXYZ-02", "Điểm thuộc mặt cầu.")


def check_vectors_perpendicular_3d(
    x1: float,
    y1: float,
    z1: float,
    x2: float,
    y2: float,
    z2: float,
) -> ConstraintResult:
    """OXYZ-04: hai vectơ vuông góc khi tích vô hướng bằng 0."""

    values = _floats([x1, y1, z1, x2, y2, z2])
    if values is None:
        return unknown_result("OXYZ-04", "Không đọc được toạ độ hai vectơ.")
    x1, y1, z1, x2, y2, z2 = values
    dot = x1 * x2 + y1 * y2 + z1 * z2
    if abs(dot) > 1e-6 * max(
        1.0,
        math.sqrt(x1 * x1 + y1 * y1 + z1 * z1)
        * math.sqrt(x2 * x2 + y2 * y2 + z2 * z2),
    ):
        return fail_result(
            "OXYZ-04",
            "Hai vectơ không vuông góc.",
            offending_value={"dot": dot},
        )
    return pass_result("OXYZ-04", "Hai vectơ vuông góc.")


def check_vectors_coplanar_3d(
    u: Sequence[float],
    v: Sequence[float],
    w: Sequence[float],
) -> ConstraintResult:
    """OXYZ-03: ba vectơ đồng phẳng khi tích hỗn hợp bằng 0."""

    if len(u) != 3 or len(v) != 3 or len(w) != 3:
        return unknown_result("OXYZ-03", "Cần ba vectơ 3 chiều.")
    values = _floats(list(u) + list(v) + list(w))
    if values is None:
        return unknown_result("OXYZ-03", "Không đọc được toạ độ vectơ.")
    ux, uy, uz, vx, vy, vz, wx, wy, wz = values
    cross = (
        vy * wz - vz * wy,
        vz * wx - vx * wz,
        vx * wy - vy * wx,
    )
    scale = max(1.0, math.sqrt(ux * ux + uy * uy + uz * uz) * math.sqrt(
        vx * vx + vy * vy + vz * vz
    ) * math.sqrt(wx * wx + wy * wy + wz * wz))
    triple = ux * cross[0] + uy * cross[1] + uz * cross[2]
    if abs(triple) > 1e-6 * scale:
        return fail_result(
            "OXYZ-03",
            "Ba vectơ không đồng phẳng.",
            offending_value={"triple": triple},
        )
    return pass_result("OXYZ-03", "Ba vectơ đồng phẳng.")
