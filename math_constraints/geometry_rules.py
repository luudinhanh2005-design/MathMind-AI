"""Rule hình học P1 (GEO-01..GEO-07, GEO-09).

Thiết kế an toàn:

- Các hàm ``check_*`` chỉ nhận số liệu đã rõ ràng và trả PASS/FAIL.
- Hàm ``check_geometry_givens`` đọc đề bằng regex **thận trọng**; thiếu dữ
  kiện hoặc ngữ cảnh không chắc chắn sẽ không tạo kết luận FAIL.
- Không dùng các rule này để tự sửa đáp án; chúng chỉ là cổng chặn/lý do
  cảnh báo.
"""

from __future__ import annotations

import math
import re
from typing import Iterable

from .context import normalize_text
from .status import (
    ConstraintResult,
    Status,
    fail_result,
    pass_result,
    unknown_result,
)

_TOL = 1e-6
_ANGLE_TOL = 1e-3


def _num(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _close(a: float, b: float, tol: float = _TOL) -> bool:
    return abs(a - b) <= tol


# ---------------------------------------------------------------------------
# Pure numeric rules
# ---------------------------------------------------------------------------


def check_triangle_inequality(
    a: float,
    b: float,
    c: float,
    *,
    allow_degenerate: bool = False,
) -> ConstraintResult:
    """GEO-01: ba cạnh tam giác phải thỏa bất đẳng thức tam giác."""

    sides = [_num(a), _num(b), _num(c)]
    if any(side is None for side in sides):
        return unknown_result("GEO-01", "Không đọc được đủ ba độ dài cạnh.")
    a, b, c = sorted(sides)  # type: ignore[arg-type]
    if a <= 0:
        return fail_result(
            "GEO-01",
            "Độ dài ba cạnh tam giác phải là số dương.",
            offending_value=[a, b, c],
        )
    if a + b < c - _TOL or (not allow_degenerate and a + b <= c + _TOL):
        return fail_result(
            "GEO-01",
            "Ba cạnh không thỏa mãn bất đẳng thức tam giác "
            "(tổng hai cạnh nhỏ không lớn hơn cạnh lớn nhất).",
            offending_value=[a, b, c],
        )
    return pass_result("GEO-01", "Ba cạnh thỏa mãn bất đẳng thức tam giác.")


def check_polygon_angle_sum(
    angles: Iterable[float],
    n: int,
    *,
    tol: float = _ANGLE_TOL,
) -> ConstraintResult:
    """GEO-02: tổng góc trong đa giác ``n`` cạnh bằng ``(n-2)·180°``."""

    values = [_num(angle) for angle in angles]
    if n < 3 or len(values) != n or any(value is None for value in values):
        return unknown_result("GEO-02", "Không đủ số đo các góc để kiểm tra tổng góc.")
    expected = (n - 2) * 180.0
    total = sum(values)  # type: ignore[arg-type]
    if abs(total - expected) > tol:
        return fail_result(
            "GEO-02",
            f"Tổng các góc trong {n} cạnh phải bằng {expected:g}° nhưng đang là {total:g}°.",
            offending_value=values,
        )
    return pass_result("GEO-02", f"Tổng các góc trong {n} cạnh bằng {expected:g}°.")


def check_triangle_angle_range(angle: float) -> ConstraintResult:
    """GEO-03: góc tam giác nằm trong khoảng (0°; 180°)."""

    value = _num(angle)
    if value is None:
        return unknown_result("GEO-03", "Không đọc được số đo góc tam giác.")
    if value <= 0 or value >= 180:
        return fail_result(
            "GEO-03",
            "Số đo góc của tam giác phải nằm trong khoảng (0°; 180°).",
            offending_value=value,
        )
    return pass_result("GEO-03", "Số đo góc tam giác hợp lệ.")


def check_line_angle_range(angle: float) -> ConstraintResult:
    """GEO-03: góc giữa hai đường thẳng nằm trong [0°; 90°]."""

    value = _num(angle)
    if value is None:
        return unknown_result("GEO-03", "Không đọc được góc giữa hai đường thẳng.")
    if value < -_TOL or value > 90 + _TOL:
        return fail_result(
            "GEO-03",
            "Góc giữa hai đường thẳng phải nằm trong đoạn [0°; 90°].",
            offending_value=value,
        )
    return pass_result("GEO-03", "Góc giữa hai đường thẳng hợp lệ.")


def check_chord_length(chord: float, radius: float) -> ConstraintResult:
    """GEO-03: dây cung không được vượt quá đường kính ``2R``."""

    chord_value = _num(chord)
    radius_value = _num(radius)
    if chord_value is None or radius_value is None:
        return unknown_result("GEO-03", "Không đọc được độ dài dây cung/bán kính.")
    if radius_value <= 0:
        return fail_result(
            "GEO-03",
            "Bán kính đường tròn phải là số dương.",
            offending_value=radius_value,
        )
    if chord_value <= 0:
        return fail_result(
            "GEO-03",
            "Độ dài dây cung phải là số dương.",
            offending_value=chord_value,
        )
    if chord_value > 2 * radius_value + _TOL:
        return fail_result(
            "GEO-03",
            "Dây cung lớn hơn đường kính 2R.",
            offending_value={"chord": chord_value, "radius": radius_value},
        )
    return pass_result("GEO-03", "Dây cung không vượt quá đường kính.")


def check_circles_position(
    radius_a: float,
    radius_b: float,
    distance: float,
    relation: str,
) -> ConstraintResult:
    """GEO-04: vị trí tương đối của hai đường tròn."""

    r1 = _num(radius_a)
    r2 = _num(radius_b)
    d = _num(distance)
    if r1 is None or r2 is None or d is None:
        return unknown_result("GEO-04", "Không đọc được bán kính/khoảng cách hai tâm.")
    if r1 <= 0 or r2 <= 0 or d < 0:
        return fail_result(
            "GEO-04",
            "Bán kính phải dương và khoảng cách hai tâm không âm.",
            offending_value={"R": r1, "r": r2, "d": d},
        )

    key = str(relation or "").strip().lower()
    if key in {"intersect", "cat_nhau", "cắt nhau"}:
        ok = abs(r1 - r2) < d < r1 + r2
    elif key in {"tangent_external", "tiep_xuc_ngoai"}:
        ok = _close(d, r1 + r2)
    elif key in {"tangent_internal", "tiep_xuc_trong"}:
        ok = d > _TOL and _close(d, abs(r1 - r2))
    elif key in {"separate", "roi_nhau", "ngoai_nhau"}:
        ok = d > r1 + r2 + _TOL
    elif key in {"contain", "chua_nhau", "dung_nhau"}:
        ok = d < abs(r1 - r2) - _TOL
    elif key in {"coincident", "trung_nhau"}:
        ok = d <= _TOL and _close(r1, r2)
    else:
        return unknown_result("GEO-04", "Chưa xác định được quan hệ vị trí hai đường tròn.")

    if not ok:
        return fail_result(
            "GEO-04",
            "Hai đường tròn không có vị trí tương đối đúng với dữ kiện bán kính và tâm.",
            offending_value={"R": r1, "r": r2, "d": d, "relation": key},
        )
    return pass_result("GEO-04", "Vị trí hai đường tròn khớp dữ kiện.")


def check_line_circle_position(
    distance: float,
    radius: float,
    relation: str,
) -> ConstraintResult:
    """GEO-05: vị trí tương đối giữa đường thẳng và đường tròn."""

    d = _num(distance)
    r = _num(radius)
    if d is None or r is None:
        return unknown_result("GEO-05", "Không đọc được khoảng cách/bán kính.")
    if r <= 0 or d < 0:
        return fail_result(
            "GEO-05",
            "Bán kính phải dương và khoảng cách không âm.",
            offending_value={"d": d, "R": r},
        )

    key = str(relation or "").strip().lower()
    if key in {"intersect", "cat_nhau", "cat"}:
        ok = d < r - _TOL
    elif key in {"tangent", "tiep_xuc"}:
        ok = _close(d, r)
    elif key in {"no_intersect", "khong_cat", "khong_cat_nhau"}:
        ok = d > r + _TOL
    else:
        return unknown_result("GEO-05", "Chưa xác định được quan hệ đường thẳng/đường tròn.")

    if not ok:
        return fail_result(
            "GEO-05",
            "Khoảng cách từ tâm đến đường thẳng mâu thuẫn với vị trí tương đối.",
            offending_value={"d": d, "R": r, "relation": key},
        )
    return pass_result("GEO-05", "Vị trí đường thẳng và đường tròn khớp dữ kiện.")


def check_cyclic_quadrilateral(
    opposite_angle_pairs: Iterable[tuple[float, float]],
) -> ConstraintResult:
    """GEO-06: tứ giác nội tiếp có tổng hai góc đối bằng 180°."""

    pairs = []
    for first, second in opposite_angle_pairs:
        a = _num(first)
        b = _num(second)
        if a is not None and b is not None:
            pairs.append((a, b))
    if not pairs:
        return unknown_result("GEO-06", "Không đủ hai góc đối để kiểm tra tứ giác nội tiếp.")
    for a, b in pairs:
        if abs(a + b - 180.0) > _ANGLE_TOL:
            return fail_result(
                "GEO-06",
                "Tổng hai góc đối của tứ giác nội tiếp phải bằng 180°.",
                offending_value={"a": a, "b": b, "sum": a + b},
            )
    return pass_result("GEO-06", "Tổng hai góc đối bằng 180°.")


def check_tangential_quadrilateral(
    ab: float,
    bc: float,
    cd: float,
    da: float,
) -> ConstraintResult:
    """GEO-07: tứ giác ngoại tiếp có AB + CD = BC + DA."""

    values = [_num(ab), _num(bc), _num(cd), _num(da)]
    if any(value is None for value in values):
        return unknown_result("GEO-07", "Không đủ bốn cạnh để kiểm tra tứ giác ngoại tiếp.")
    ab, bc, cd, da = values  # type: ignore[assignment]
    if min(values) <= 0:  # type: ignore[type-var]
        return fail_result(
            "GEO-07",
            "Độ dài các cạnh tứ giác phải là số dương.",
            offending_value=values,
        )
    if not _close(ab + cd, bc + da):
        return fail_result(
            "GEO-07",
            "Tứ giác ngoại tiếp phải có tổng hai cặp cạnh đối bằng nhau "
            "(AB + CD = BC + DA).",
            offending_value={"AB+CD": ab + cd, "BC+DA": bc + da},
        )
    return pass_result("GEO-07", "Tứ giác ngoại tiếp có tổng hai cặp cạnh đối bằng nhau.")


def check_right_triangle_sides(
    legs: Iterable[float],
    hypotenuse: float,
) -> ConstraintResult:
    """GEO-09: cạnh góc vuông phải nhỏ hơn cạnh huyền."""

    hyp = _num(hypotenuse)
    leg_values = [_num(leg) for leg in legs]
    if hyp is None or any(value is None for value in leg_values):
        return unknown_result("GEO-09", "Không đủ số đo các cạnh tam giác vuông.")
    if hyp <= 0 or any(value <= 0 for value in leg_values):
        return fail_result(
            "GEO-09",
            "Độ dài các cạnh tam giác vuông phải là số dương.",
            offending_value={"legs": leg_values, "hypotenuse": hyp},
        )
    if any(value >= hyp - _TOL for value in leg_values):
        return fail_result(
            "GEO-09",
            "Cạnh góc vuông không thể lớn hơn hoặc bằng cạnh huyền.",
            offending_value={"legs": leg_values, "hypotenuse": hyp},
        )
    return pass_result("GEO-09", "Cạnh góc vuông nhỏ hơn cạnh huyền.")


def check_point_circle_position(
    distance: float,
    radius: float,
    relation: str,
) -> ConstraintResult:
    """GEO-18: vị trí tương đối của một điểm so với đường tròn."""

    d = _num(distance)
    r = _num(radius)
    if d is None or r is None:
        return unknown_result("GEO-18", "Không đọc được khoảng cách tới tâm/bán kính.")
    if r <= 0 or d < 0:
        return fail_result(
            "GEO-18",
            "Bán kính phải dương và khoảng cách tới tâm không âm.",
            offending_value={"OA": d, "R": r},
        )

    key = str(relation or "").strip().lower()
    if key in {"inside", "trong", "nam_trong"}:
        ok = d < r - _TOL
    elif key in {"on", "tren", "nam_tren"}:
        ok = _close(d, r)
    elif key in {"outside", "ngoai", "nam_ngoai"}:
        ok = d > r + _TOL
    else:
        return unknown_result("GEO-18", "Chưa xác định được vị trí điểm so với đường tròn.")

    if not ok:
        return fail_result(
            "GEO-18",
            "Khoảng cách tới tâm mâu thuẫn với vị trí điểm so với đường tròn.",
            offending_value={"OA": d, "R": r, "relation": key},
        )
    return pass_result("GEO-18", "Vị trí điểm và đường tròn khớp dữ kiện.")


def check_vector_angle_range(angle: float) -> ConstraintResult:
    """GEO-20: góc giữa hai vectơ nằm trong [0°; 180°]."""

    value = _num(angle)
    if value is None:
        return unknown_result("GEO-20", "Không đọc được góc giữa hai vectơ.")
    if value < -_TOL or value > 180 + _TOL:
        return fail_result(
            "GEO-20",
            "Góc giữa hai vectơ phải nằm trong đoạn [0°; 180°].",
            offending_value=value,
        )
    return pass_result("GEO-20", "Góc giữa hai vectơ hợp lệ.")


def check_pythagoras(
    leg_a: float,
    leg_b: float,
    hypotenuse: float,
    *,
    rel_tol: float = 1e-3,
) -> ConstraintResult:
    """GEO-13: tam giác vuông phải thỏa ``a² + b² = c²``."""

    a = _num(leg_a)
    b = _num(leg_b)
    c = _num(hypotenuse)
    if a is None or b is None or c is None:
        return unknown_result("GEO-13", "Không đủ ba cạnh để kiểm tra Pythagoras.")
    if a <= 0 or b <= 0 or c <= 0:
        return fail_result(
            "GEO-13",
            "Độ dài các cạnh tam giác vuông phải là số dương.",
            offending_value={"legs": [a, b], "hypotenuse": c},
        )
    tolerance = rel_tol * max(1.0, c * c)
    if abs(a * a + b * b - c * c) > tolerance:
        return fail_result(
            "GEO-13",
            "Ba cạnh không thỏa định lý Pythagoras (a² + b² ≠ c²).",
            offending_value={"a": a, "b": b, "c": c, "a²+b²": a * a + b * b, "c²": c * c},
        )
    return pass_result("GEO-13", "Ba cạnh thỏa định lý Pythagoras.")


def check_triangle_area_bound(
    a: float,
    b: float,
    c: float,
    area: float,
    *,
    rel_tol: float = 1e-3,
) -> ConstraintResult:
    """GEO-12: diện tích tam giác không vượt quá cận đẳng chu ``P²/(12√3)``."""

    sides = [_num(a), _num(b), _num(c)]
    value = _num(area)
    if any(side is None for side in sides) or value is None:
        return unknown_result("GEO-12", "Không đủ ba cạnh và diện tích.")
    a, b, c = sides  # type: ignore[assignment]
    if a <= 0 or b <= 0 or c <= 0 or value <= 0:
        return fail_result(
            "GEO-12",
            "Cạnh và diện tích tam giác phải là số dương.",
            offending_value={"sides": [a, b, c], "area": value},
        )
    perimeter = a + b + c
    bound = perimeter * perimeter / (12 * math.sqrt(3))
    if value > bound + rel_tol * max(1.0, bound):
        return fail_result(
            "GEO-12",
            "Diện tích vượt quá cận đẳng chu của tam giác có cùng chu vi.",
            offending_value={"area": value, "bound": bound},
        )
    return pass_result("GEO-12", "Diện tích không vượt cận đẳng chu.")


def check_heron_area(
    a: float,
    b: float,
    c: float,
    area: float,
    *,
    rel_tol: float = 1e-3,
) -> ConstraintResult:
    """GEO-21: diện tích tam giác phải khớp công thức Heron."""

    sides = [_num(a), _num(b), _num(c)]
    value = _num(area)
    if any(side is None for side in sides) or value is None:
        return unknown_result("GEO-21", "Không đủ ba cạnh và diện tích.")
    a, b, c = sides  # type: ignore[assignment]
    if a <= 0 or b <= 0 or c <= 0 or value <= 0:
        return fail_result(
            "GEO-21",
            "Cạnh và diện tích tam giác phải là số dương.",
            offending_value={"sides": [a, b, c], "area": value},
        )
    semi = (a + b + c) / 2
    product = semi * (semi - a) * (semi - b) * (semi - c)
    if product <= 0:
        return fail_result(
            "GEO-21",
            "Ba cạnh không tạo thành tam giác nên không có diện tích thực.",
            offending_value={"sides": [a, b, c]},
        )
    expected = math.sqrt(product)
    if abs(value - expected) > rel_tol * max(1.0, expected):
        return fail_result(
            "GEO-21",
            "Diện tích không khớp công thức Heron.",
            offending_value={"area": value, "heron": expected},
        )
    return pass_result("GEO-21", "Diện tích khớp công thức Heron.")


# ---------------------------------------------------------------------------
# Phase C — hệ thức & bất đẳng thức hình học (GEO-10..GEO-19)
# ---------------------------------------------------------------------------


def check_angle_side_order(
    angle_a: float,
    side_a: float,
    angle_b: float,
    side_b: float,
    *,
    angle_tol: float = _ANGLE_TOL,
    side_tol: float = _TOL,
) -> ConstraintResult:
    """GEO-10: trong một tam giác, góc lớn hơn đối diện cạnh lớn hơn."""

    a_angle, b_angle, a_side, b_side = (
        _num(angle_a),
        _num(angle_b),
        _num(side_a),
        _num(side_b),
    )
    if None in (a_angle, b_angle, a_side, b_side):
        return unknown_result("GEO-10", "Không đủ góc/cạnh đối diện để so sánh.")
    if a_side <= 0 or b_side <= 0:
        return fail_result(
            "GEO-10",
            "Độ dài cạnh tam giác phải là số dương.",
            offending_value={"side_a": a_side, "side_b": b_side},
        )

    angle_diff = a_angle - b_angle
    side_diff = a_side - b_side
    if abs(angle_diff) <= angle_tol:
        if abs(side_diff) > side_tol:
            return fail_result(
                "GEO-10",
                "Hai góc bằng nhau nhưng hai cạnh đối diện không bằng nhau.",
                offending_value={
                    "angle_a": a_angle,
                    "angle_b": b_angle,
                    "side_a": a_side,
                    "side_b": b_side,
                },
            )
        return pass_result("GEO-10", "Hai góc bằng nhau ứng với hai cạnh bằng nhau.")

    if angle_diff * side_diff < 0:
        return fail_result(
            "GEO-10",
            "Quan hệ góc–cạnh đối diện trong tam giác bị vi phạm.",
            offending_value={
                "angle_a": a_angle,
                "angle_b": b_angle,
                "side_a": a_side,
                "side_b": b_side,
            },
        )
    return pass_result("GEO-10", "Quan hệ góc–cạnh đối diện hợp lệ.")


def check_perpendicular_shortest(
    perpendicular: float,
    oblique: float,
) -> ConstraintResult:
    """GEO-11: khoảng cách vuông góc không lớn hơn đường xiên."""

    short = _num(perpendicular)
    long = _num(oblique)
    if short is None or long is None:
        return unknown_result("GEO-11", "Không đọc được độ dài đường vuông góc/xiên.")
    if short < 0 or long < 0:
        return fail_result(
            "GEO-11",
            "Độ dài đường vuông góc/xiên không được âm.",
            offending_value={"perpendicular": short, "oblique": long},
        )
    if short > long + _TOL:
        return fail_result(
            "GEO-11",
            "Đường vuông góc phải ngắn hơn hoặc bằng đường xiên.",
            offending_value={"perpendicular": short, "oblique": long},
        )
    return pass_result("GEO-11", "Đường vuông góc không dài hơn đường xiên.")


def check_altitude_projection(
    altitude: float,
    projection_b: float,
    projection_c: float,
) -> ConstraintResult:
    """GEO-14: trong tam giác vuông, ``h² = b'·c'`` (hệ thức đường cao)."""

    h = _num(altitude)
    b_prime = _num(projection_b)
    c_prime = _num(projection_c)
    if h is None or b_prime is None or c_prime is None:
        return unknown_result("GEO-14", "Không đủ dữ kiện đường cao/hình chiếu.")
    if h <= 0 or b_prime <= 0 or c_prime <= 0:
        return fail_result(
            "GEO-14",
            "Đường cao và các hình chiếu phải là số dương.",
            offending_value={"h": h, "b'": b_prime, "c'": c_prime},
        )
    tolerance = 1e-3 * max(1.0, h * h)
    if abs(h * h - b_prime * c_prime) > tolerance:
        return fail_result(
            "GEO-14",
            "Hệ thức đường cao h² = b'·c' không thỏa.",
            offending_value={"h²": h * h, "b'·c'": b_prime * c_prime},
        )
    return pass_result("GEO-14", "Hệ thức đường cao h² = b'·c' thỏa.")


def check_altitude_legs(
    altitude: float,
    hypotenuse: float,
    leg_b: float,
    leg_c: float,
) -> ConstraintResult:
    """GEO-14: tam giác vuông có ``a·h = b·c``."""

    h = _num(altitude)
    a = _num(hypotenuse)
    b = _num(leg_b)
    c = _num(leg_c)
    if None in (h, a, b, c):
        return unknown_result("GEO-14", "Không đủ dữ kiện cạnh/đường cao.")
    if h <= 0 or a <= 0 or b <= 0 or c <= 0:
        return fail_result(
            "GEO-14",
            "Cạnh và đường cao phải là số dương.",
            offending_value={"h": h, "a": a, "b": b, "c": c},
        )
    tolerance = 1e-3 * max(1.0, a * h)
    if abs(a * h - b * c) > tolerance:
        return fail_result(
            "GEO-14",
            "Hệ thức a·h = b·c của tam giác vuông không thỏa.",
            offending_value={"a·h": a * h, "b·c": b * c},
        )
    return pass_result("GEO-14", "Hệ thức a·h = b·c thỏa.")


def check_law_of_cosines(
    opposite: float,
    side_b: float,
    side_c: float,
    angle_deg: float,
    *,
    rel_tol: float = 1e-3,
) -> ConstraintResult:
    """GEO-15: ``a² = b² + c² − 2bc·cos A``."""

    a = _num(opposite)
    b = _num(side_b)
    c = _num(side_c)
    angle = _num(angle_deg)
    if None in (a, b, c, angle):
        return unknown_result("GEO-15", "Không đủ cạnh/góc để kiểm tra định lý cosin.")
    if a <= 0 or b <= 0 or c <= 0 or not (0 < angle < 180):
        return fail_result(
            "GEO-15",
            "Cạnh phải dương và góc phải nằm trong (0°; 180°).",
            offending_value={"a": a, "b": b, "c": c, "angle": angle},
        )
    expected = b * b + c * c - 2 * b * c * math.cos(math.radians(angle))
    tolerance = rel_tol * max(1.0, a * a)
    if abs(a * a - expected) > tolerance:
        return fail_result(
            "GEO-15",
            "Hệ thức định lý cosin không thỏa.",
            offending_value={"a²": a * a, "b²+c²−2bc·cosA": expected},
        )
    return pass_result("GEO-15", "Hệ thức định lý cosin thỏa.")


def check_power_of_point(
    ma: float,
    mb: float,
    mo: float,
    radius: float,
    *,
    rel_tol: float = 1e-3,
) -> ConstraintResult:
    """GEO-16: phương tích ``MA·MB = |MO² − R²|`` (độ dài)."""

    first = _num(ma)
    second = _num(mb)
    distance = _num(mo)
    r = _num(radius)
    if None in (first, second, distance, r):
        return unknown_result("GEO-16", "Không đủ dữ kiện phương tích.")
    if first <= 0 or second <= 0 or distance < 0 or r <= 0:
        return fail_result(
            "GEO-16",
            "Độ dài phải dương và bán kính phải dương.",
            offending_value={"MA": first, "MB": second, "MO": distance, "R": r},
        )
    expected = abs(distance * distance - r * r)
    tolerance = rel_tol * max(1.0, expected)
    if abs(first * second - expected) > tolerance:
        return fail_result(
            "GEO-16",
            "Phương tích MA·MB = |MO² − R²| không thỏa.",
            offending_value={
                "MA·MB": first * second,
                "|MO²−R²|": expected,
            },
        )
    return pass_result("GEO-16", "Phương tích MA·MB khớp |MO² − R²|.")


def check_ceva(ratios: Iterable[float], *, rel_tol: float = 1e-6) -> ConstraintResult:
    """GEO-17: ba đường đồng quy khi tích các tỉ số bằng 1 (Ceva)."""

    values = [_num(value) for value in ratios]
    if len(values) != 3 or any(value is None or value <= 0 for value in values):
        return unknown_result("GEO-17", "Cần đúng ba tỉ số dương để kiểm tra Ceva.")
    product = values[0] * values[1] * values[2]  # type: ignore[operator]
    if abs(product - 1) > rel_tol * max(1.0, abs(product)):
        return fail_result(
            "GEO-17",
            "Tích ba tỉ số khác 1: ba đường không đồng quy theo Ceva.",
            offending_value={"product": product, "ratios": values},
        )
    return pass_result("GEO-17", "Tích ba tỉ số bằng 1: thỏa điều kiện Ceva.")


def check_menelaus(
    ratios: Iterable[float], *, rel_tol: float = 1e-6
) -> ConstraintResult:
    """GEO-17: ba điểm thẳng hàng khi tích các tỉ số bằng 1 (Menelaus, độ dài)."""

    values = [_num(value) for value in ratios]
    if len(values) != 3 or any(value is None or value <= 0 for value in values):
        return unknown_result("GEO-17", "Cần đúng ba tỉ số dương để kiểm tra Menelaus.")
    product = values[0] * values[1] * values[2]  # type: ignore[operator]
    if abs(product - 1) > rel_tol * max(1.0, abs(product)):
        return fail_result(
            "GEO-17",
            "Tích ba tỉ số khác 1: ba điểm không thẳng hàng theo Menelaus.",
            offending_value={"product": product, "ratios": values},
        )
    return pass_result("GEO-17", "Tích ba tỉ số bằng 1: thỏa điều kiện Menelaus.")


_PARALLELOGRAM_PROPERTIES = {
    "two_pairs_parallel",
    "one_pair_parallel_equal",
    "diagonals_bisect",
    "parallelogram",
}


def check_quadrilateral_classification(
    properties: Iterable[str],
    claim: str,
) -> ConstraintResult:
    """GEO-19: suy luận loại tứ giác đặc biệt từ tính chất đã biết.

    Chỉ kết luận ``FAIL`` khi tính chất nêu rõ mâu thuẫn (ví dụ khẳng định
    hình bình hành nhưng dữ kiện chỉ có một cặp cạnh song song).
    """

    props = {str(item).strip().lower().replace(" ", "_") for item in properties}
    key = str(claim or "").strip().lower().replace(" ", "_")
    if not props or not key:
        return unknown_result("GEO-19", "Thiếu tính chất hoặc kết luận cần kiểm tra.")

    parallelogram = bool(props & _PARALLELOGRAM_PROPERTIES)
    rectangle = parallelogram and bool(
        props & {"right_angle", "all_angles_right", "equal_diagonals"}
    )
    rhombus = parallelogram and bool(
        props & {"adjacent_sides_equal", "all_sides_equal", "perpendicular_diagonals"}
    )
    square = rectangle and rhombus

    if key in {"parallelogram", "hinh_binh_hanh"}:
        if "one_pair_parallel_only" in props and not parallelogram:
            return fail_result(
                "GEO-19",
                "Chỉ có một cặp cạnh song song nên không thể là hình bình hành.",
                offending_value=sorted(props),
            )
        if parallelogram:
            return pass_result("GEO-19", "Đủ tính chất của hình bình hành.")
        return unknown_result("GEO-19", "Chưa đủ tính chất kết luận hình bình hành.")

    if key in {"rectangle", "hinh_chu_nhat"}:
        if rectangle:
            return pass_result("GEO-19", "Đủ tính chất của hình chữ nhật.")
        if "one_pair_parallel_only" in props:
            return fail_result(
                "GEO-19",
                "Thiếu cơ sở hình bình hành nên không thể là hình chữ nhật.",
                offending_value=sorted(props),
            )
        return unknown_result("GEO-19", "Chưa đủ tính chất kết luận hình chữ nhật.")

    if key in {"rhombus", "hinh_thoi"}:
        if rhombus:
            return pass_result("GEO-19", "Đủ tính chất của hình thoi.")
        if "one_pair_parallel_only" in props:
            return fail_result(
                "GEO-19",
                "Thiếu cơ sở hình bình hành nên không thể là hình thoi.",
                offending_value=sorted(props),
            )
        return unknown_result("GEO-19", "Chưa đủ tính chất kết luận hình thoi.")

    if key in {"square", "hinh_vuong"}:
        if square:
            return pass_result("GEO-19", "Đủ tính chất của hình vuông.")
        if "one_pair_parallel_only" in props:
            return fail_result(
                "GEO-19",
                "Thiếu cơ sở hình bình hành nên không thể là hình vuông.",
                offending_value=sorted(props),
            )
        return unknown_result("GEO-19", "Chưa đủ tính chất kết luận hình vuông.")

    return unknown_result("GEO-19", "Chưa hỗ trợ kết luận tứ giác này.")


# ---------------------------------------------------------------------------
# Text extraction (conservative)
# ---------------------------------------------------------------------------


def _named_lengths(question: str) -> dict[str, float]:
    lengths: dict[str, float] = {}
    for match in re.finditer(
        r"(?<![A-Za-z])([A-Za-z]{2})\s*=\s*(\d+(?:[.,]\d+)?)",
        question or "",
    ):
        label = match.group(1).upper()
        value = _num(match.group(2).replace(",", "."))
        if value is not None:
            lengths[label] = value
    return lengths


def _length_for(lengths: dict[str, float], first: str, second: str) -> float | None:
    """Lấy độ dài cạnh theo một trong hai cách viết ``AB``/``BA``."""

    return lengths.get(first + second, lengths.get(second + first))


def _named_angles(question: str) -> dict[str, float]:
    angles: dict[str, float] = {}
    text = normalize_text(question)
    patterns = (
        r"goc\s*([a-z])\s*(?:=|bang)\s*(\d+(?:[.,]\d+)?)",
        r"widehat\s*\{?([a-z])\}?\s*(?:=|bang)\s*(\d+(?:[.,]\d+)?)",
    )
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            value = _num(match.group(2).replace(",", "."))
            if value is not None:
                angles[match.group(1).upper()] = value
    return angles


def _triangle_name(question: str) -> str | None:
    text = normalize_text(question)
    match = re.search(
        r"(?:tam\s*giac|△|Δ)\s*(?:vuong|deu|can)?\s*([a-z]{3})(?![a-z])",
        text,
    )
    if match:
        return match.group(1).upper()
    return None


def _right_vertex(question: str) -> str | None:
    text = normalize_text(question)
    match = re.search(r"vuong\s*(?:tai|o)\s*([a-z])(?![a-z])", text)
    return match.group(1).upper() if match else None


def _quadrilateral_name(question: str) -> str | None:
    text = normalize_text(question)
    match = re.search(r"tu\s*giac\s*([a-z]{4})(?![a-z])", text)
    if match:
        return match.group(1).upper()
    match = re.search(
        r"hinh\s+(?:chu\s*nhat|vuong|thoi|binh\s*hanh|thang(?:\s*can)?)\s*"
        r"([a-z]{4})(?![a-z])",
        text,
    )
    return match.group(1).upper() if match else None


def _circle_radii(question: str) -> list[float]:
    text = normalize_text(question)
    radii: list[float] = []
    for match in re.finditer(
        r"\(\s*[a-z]'?\s*;\s*(\d+(?:[.,]\d+)?)\s*\)",
        text,
    ):
        value = _num(match.group(1).replace(",", "."))
        if value is not None:
            radii.append(value)
    for match in re.finditer(
        r"ban\s*kinh\s*(?:[a-z]\s*)?(?:=|bang)?\s*(\d+(?:[.,]\d+)?)",
        text,
    ):
        value = _num(match.group(1).replace(",", "."))
        if value is not None and value not in radii:
            radii.append(value)
    if not radii:
        diameter = re.search(
            r"duong\s*kinh\s*(?:[a-z]\s*)?(?:=|bang)?\s*(\d+(?:[.,]\d+)?)",
            text,
        )
        if diameter:
            value = _num(diameter.group(1).replace(",", "."))
            if value is not None:
                radii.append(value / 2)
    return radii


def _circles_relation(text: str) -> str | None:
    if "tiep xuc ngoai" in text:
        return "tangent_external"
    if "tiep xuc trong" in text:
        return "tangent_internal"
    if "khong cat nhau" in text or "roi nhau" in text or "ngoai nhau" in text:
        return "separate"
    if "chua nhau" in text or "dung nhau" in text:
        return "contain"
    if "cat nhau" in text:
        return "intersect"
    return None


def _line_circle_relation(text: str) -> str | None:
    if "khong cat" in text or "khong giao" in text:
        return "no_intersect"
    if "tiep xuc" in text:
        return "tangent"
    if "cat nhau" in text or "cat duong tron" in text:
        return "intersect"
    return None


def _check_triangle_text(question: str) -> list[ConstraintResult]:
    text = normalize_text(question)
    results: list[ConstraintResult] = []
    name = _triangle_name(question)
    right = _right_vertex(question)
    lengths = _named_lengths(question)
    angles = _named_angles(question)
    has_triangle = "tam giac" in text

    # GEO-01: đề cho rõ ba độ dài cạnh rời.
    side_markers = (
        "ba canh",
        "3 canh",
        "cac canh",
        "do dai ba canh",
        "ba do dai",
        "canh ab",
        "canh bc",
        "canh ac",
    )
    if has_triangle and "goc" not in text and any(
        marker in text for marker in side_markers
    ):
        numbers = []
        for match in re.finditer(r"(?<![\w.])-?\d+(?:[.,]\d+)?", question or ""):
            value = _num(match.group(0).replace(",", "."))
            if value is not None and value > 0:
                numbers.append(value)
        if len(numbers) == 3:
            results.append(check_triangle_inequality(*numbers))

    # GEO-09: tam giác vuông có đủ ba cạnh được đặt tên.
    if name and right and len(name) == 3 and right in name:
        other_vertices = [vertex for vertex in name if vertex != right]
        if len(other_vertices) == 2:
            hypotenuse = _length_for(lengths, other_vertices[0], other_vertices[1])
            leg_values = [
                _length_for(lengths, right, vertex) for vertex in other_vertices
            ]
            if hypotenuse is not None and all(
                value is not None for value in leg_values
            ):
                legs = [value for value in leg_values if value is not None]
                results.append(check_right_triangle_sides(legs, hypotenuse))
                if len(legs) == 2:
                    results.append(check_pythagoras(legs[0], legs[1], hypotenuse))

    # GEO-09 (rất gọn): đề ghi rõ "canh góc vuông N" và "cạnh huyền M".
    if has_triangle and "vuong" in text:
        leg_match = re.search(
            r"canh\s*goc\s*vuong\s*(\d+(?:[.,]\d+)?)", text
        )
        hyp_match = re.search(r"canh\s*huyen\s*(\d+(?:[.,]\d+)?)", text)
        if leg_match and hyp_match:
            leg = _num(leg_match.group(1).replace(",", "."))
            hyp = _num(hyp_match.group(1).replace(",", "."))
            if leg is not None and hyp is not None:
                results.append(check_right_triangle_sides([leg], hyp))

    # GEO-03: mỗi góc tam giác phải nằm trong (0°; 180°).
    if has_triangle:
        for value in angles.values():
            range_result = check_triangle_angle_range(value)
            if range_result.status is not Status.PASS:
                results.append(range_result)

    # GEO-02: tổng góc tam giác bằng 180°.
    if name and len(name) == 3:
        vertex_angles = {
            vertex: angles[vertex] for vertex in name if vertex in angles
        }
        if right and right in name:
            if right in vertex_angles:
                if not _close(vertex_angles[right], 90.0, _ANGLE_TOL):
                    results.append(
                        fail_result(
                            "GEO-02",
                            "Tam giác vuông tại "
                            f"{right} nhưng số đo góc {right} không bằng 90°.",
                            offending_value=vertex_angles[right],
                        )
                    )
            else:
                vertex_angles[right] = 90.0
        count = len(vertex_angles)
        if count == 3:
            results.append(
                check_polygon_angle_sum(vertex_angles.values(), 3)
            )
        elif count == 2:
            total = sum(vertex_angles.values())  # type: ignore[arg-type]
            if total >= 180.0 - _ANGLE_TOL:
                results.append(
                    fail_result(
                        "GEO-02",
                        f"Hai góc đã tổng {total:g}° (≥ 180°), tam giác không tồn tại.",
                        offending_value={"sum": total},
                    )
                )

    # GEO-10: góc lớn hơn đối diện cạnh lớn hơn (chỉ khi đủ cặp số).
    if name and len(name) == 3:
        vertices = list(name)
        for index, first in enumerate(vertices):
            for second in vertices[index + 1 :]:
                if first not in angles or second not in angles:
                    continue
                first_opposite = [v for v in vertices if v != first]
                second_opposite = [v for v in vertices if v != second]
                side_first = _length_for(lengths, *first_opposite)
                side_second = _length_for(lengths, *second_opposite)
                if side_first is not None and side_second is not None:
                    results.append(
                        check_angle_side_order(
                            angles[first],
                            side_first,
                            angles[second],
                            side_second,
                        )
                    )

    # GEO-15: định lý cosin khi biết hai cạnh kề và góc xen giữa.
    if name and len(name) == 3:
        for vertex in name:
            if vertex not in angles:
                continue
            opposite_vertices = [v for v in name if v != vertex]
            opposite_side = _length_for(lengths, *opposite_vertices)
            adjacent_a = _length_for(lengths, vertex, opposite_vertices[0])
            adjacent_b = _length_for(lengths, vertex, opposite_vertices[1])
            if (
                opposite_side is not None
                and adjacent_a is not None
                and adjacent_b is not None
            ):
                results.append(
                    check_law_of_cosines(
                        opposite_side, adjacent_a, adjacent_b, angles[vertex]
                    )
                )

    # GEO-14: hệ thức đường cao trong tam giác vuông tại đỉnh đã biết.
    if name and right and len(name) == 3 and "duong cao" in text:
        opposite_vertices = [v for v in name if v != right]
        altitude = _length_for(lengths, right, "H")
        projection_b = _length_for(lengths, "H", opposite_vertices[0])
        projection_c = _length_for(lengths, "H", opposite_vertices[1])
        if (
            altitude is not None
            and projection_b is not None
            and projection_c is not None
        ):
            results.append(
                check_altitude_projection(altitude, projection_b, projection_c)
            )
        hypotenuse = _length_for(lengths, *opposite_vertices)
        leg_b = _length_for(lengths, right, opposite_vertices[0])
        leg_c = _length_for(lengths, right, opposite_vertices[1])
        if (
            altitude is not None
            and hypotenuse is not None
            and leg_b is not None
            and leg_c is not None
        ):
            results.append(
                check_altitude_legs(altitude, hypotenuse, leg_b, leg_c)
            )

    # GEO-12 / GEO-21: diện tích tam giác phải khớp cận đẳng chu và Heron.
    area_match = re.search(
        rf"dien tich\s*(?:cua\s*)?(?:tam giac\s*)?(?:{name.lower()})?"
        r"\s*(?:la|bang|=)\s*(\d+(?:[.,]\d+)?)",
        text,
    ) if name else None
    if name and len(name) == 3 and area_match:
        area = _num(area_match.group(1).replace(",", "."))
        side_values = [
            _length_for(lengths, name[0], name[1]),
            _length_for(lengths, name[1], name[2]),
            _length_for(lengths, name[2], name[0]),
        ]
        if area is not None and all(
            value is not None for value in side_values
        ):
            sides = [value for value in side_values if value is not None]
            results.append(check_triangle_area_bound(*sides, area))
            results.append(check_heron_area(*sides, area))

    return results


def _check_quadrilateral_text(question: str) -> list[ConstraintResult]:
    text = normalize_text(question)
    name = _quadrilateral_name(question)
    if not name:
        return []
    results: list[ConstraintResult] = []
    angles = _named_angles(question)
    lengths = _named_lengths(question)

    vertex_angles = {vertex: angles[vertex] for vertex in name if vertex in angles}
    if len(vertex_angles) == 4:
        results.append(check_polygon_angle_sum(vertex_angles.values(), 4))

    if "noi tiep" in text:
        pairs = []
        if name[0] in vertex_angles and name[2] in vertex_angles:
            pairs.append((vertex_angles[name[0]], vertex_angles[name[2]]))
        if name[1] in vertex_angles and name[3] in vertex_angles:
            pairs.append((vertex_angles[name[1]], vertex_angles[name[3]]))
        if pairs:
            results.append(check_cyclic_quadrilateral(pairs))

    if "ngoai tiep" in text:
        side_values = [
            _length_for(lengths, name[0], name[1]),
            _length_for(lengths, name[1], name[2]),
            _length_for(lengths, name[2], name[3]),
            _length_for(lengths, name[3], name[0]),
        ]
        if all(value is not None for value in side_values):
            results.append(
                check_tangential_quadrilateral(
                    *[value for value in side_values if value is not None]
                )
            )

    # GEO-19: suy luận loại tứ giác đặc biệt từ tính chất nêu trong đề.
    properties: set[str] = set()
    if "cho hinh binh hanh" in text:
        properties.add("parallelogram")
    if "cho hinh chu nhat" in text:
        properties |= {"parallelogram", "right_angle"}
    if "cho hinh thoi" in text:
        properties |= {"parallelogram", "adjacent_sides_equal"}
    if "cho hinh vuong" in text:
        properties |= {"parallelogram", "right_angle", "all_sides_equal"}
    if "hai cap canh doi song song" in text or "cac cap canh doi song song" in text:
        properties.add("two_pairs_parallel")
    if "mot cap canh doi song song" in text and "bang nhau" in text:
        properties.add("one_pair_parallel_equal")
    if "chi co mot cap canh song song" in text:
        properties.add("one_pair_parallel_only")
    if "hai duong cheo cat nhau tai trung diem" in text:
        properties.add("diagonals_bisect")
    if "goc vuong" in text:
        properties.add("right_angle")
    if "hai duong cheo bang nhau" in text:
        properties.add("equal_diagonals")
    if "hai canh ke bang nhau" in text:
        properties.add("adjacent_sides_equal")
    if "bon canh bang nhau" in text:
        properties.add("all_sides_equal")
    if "hai duong cheo vuong goc" in text:
        properties.add("perpendicular_diagonals")

    first_side = _length_for(lengths, name[0], name[1])
    second_side = _length_for(lengths, name[1], name[2])
    if (
        first_side is not None
        and second_side is not None
        and abs(first_side - second_side) <= _TOL
    ):
        properties.add("adjacent_sides_equal")

    # Các cạnh bằng nhau ghi dạng chữ: "AB = BC".
    quad_sides = {
        name[index] + name[(index + 1) % 4] for index in range(4)
    } | {
        name[(index + 1) % 4] + name[index] for index in range(4)
    }
    for match in re.finditer(r"\b([a-z]{2})\s*=\s*([a-z]{2})\b", text):
        left = match.group(1).upper()
        right = match.group(2).upper()
        if left not in quad_sides or right not in quad_sides or left == right:
            continue
        if len(set(left) & set(right)) == 1:
            properties.add("adjacent_sides_equal")

    claim = None
    for key, phrase in (
        ("square", "la hinh vuong"),
        ("rhombus", "la hinh thoi"),
        ("rectangle", "la hinh chu nhat"),
        ("parallelogram", "la hinh binh hanh"),
    ):
        if phrase in text:
            claim = key
            break
    if claim:
        results.append(check_quadrilateral_classification(properties, claim))

    return results


def _check_circle_text(question: str) -> list[ConstraintResult]:
    text = normalize_text(question)
    results: list[ConstraintResult] = []
    radii = _circle_radii(question)

    # GEO-03: dây cung và bán kính.
    chord = re.search(
        r"day(?:\s*cung)?\s*([a-z]{2})\s*(?:=|bang|dai)\s*(\d+(?:[.,]\d+)?)",
        text,
    )
    if chord and radii:
        value = _num(chord.group(2).replace(",", "."))
        if value is not None:
            results.append(check_chord_length(value, radii[0]))

    # GEO-04: hai đường tròn.
    if len(radii) >= 2 and ("hai duong tron" in text or text.count("duong tron") >= 2):
        distance = None
        for pattern in (
            r"o\s*'?\s*o\s*'?\s*(?:=|bang)\s*(\d+(?:[.,]\d+)?)",
            r"khoang\s*cach\s*(?:hai\s*)?tam\s*(?:\(?o\)?\s*(?:va|den)\s*\(?o'?\)?)?\s*(?:=|bang)?\s*(\d+(?:[.,]\d+)?)",
        ):
            match = re.search(pattern, text)
            if match:
                distance = _num(match.group(1).replace(",", "."))
                if distance is not None:
                    break
        relation = _circles_relation(text)
        if distance is not None and relation:
            results.append(
                check_circles_position(radii[0], radii[1], distance, relation)
            )

    # GEO-18: vị trí điểm so với đường tròn khi đề cho khoảng cách tới tâm.
    point_relation = None
    if "nam trong" in text or "o trong" in text:
        point_relation = "inside"
    elif "nam ngoai" in text or "o ngoai" in text:
        point_relation = "outside"
    elif "nam tren" in text:
        point_relation = "on"
    if point_relation and radii:
        distance_match = re.search(
            r"\bo([a-z])\s*(?:=|bang)\s*(\d+(?:[.,]\d+)?)", text
        ) or re.search(r"\b([a-z])o\s*(?:=|bang)\s*(\d+(?:[.,]\d+)?)", text)
        if distance_match:
            value = _num(distance_match.group(2).replace(",", "."))
            if value is not None:
                results.append(
                    check_point_circle_position(value, radii[0], point_relation)
                )

    # GEO-05: đường thẳng và đường tròn.
    if "duong thang" in text and radii and (
        "khoang cach" in text or "cach" in text
    ):
        distance = None
        for pattern in (
            r"khoang\s*cach\s*(?:tu\s*)?(?:tam\s*)?o\s*(?:den|toi)\s*(?:duong\s*thang\s*)?[a-z]?\s*(?:=|bang|la)?\s*(\d+(?:[.,]\d+)?)",
            r"cach\s*(?:tam\s*)?o\s*(?:mot\s*)?khoang\s*(\d+(?:[.,]\d+)?)",
        ):
            match = re.search(pattern, text)
            if match:
                distance = _num(match.group(1).replace(",", "."))
                if distance is not None:
                    break
        relation = _line_circle_relation(text)
        if distance is not None and relation:
            results.append(check_line_circle_position(distance, radii[0], relation))

    # GEO-16: phương tích từ điểm M với cát tuyến MAB.
    if radii and "cat tuyen" in text:
        lengths = _named_lengths(question)
        ma = _length_for(lengths, "M", "A")
        mb = _length_for(lengths, "M", "B")
        mo = _length_for(lengths, "M", "O")
        if ma is not None and mb is not None and mo is not None:
            results.append(check_power_of_point(ma, mb, mo, radii[0]))

    return results


def _check_vector_text(question: str) -> list[ConstraintResult]:
    text = normalize_text(question)
    if "vecto" not in text and "vector" not in text:
        return []
    match = re.search(
        r"goc giua (?:hai )?(?:vecto|vector)[^=]{0,60}?(?:=|bang)\s*(\d+(?:[.,]\d+)?)",
        text,
    )
    if not match:
        return []
    value = _num(match.group(1).replace(",", "."))
    if value is None:
        return []
    return [check_vector_angle_range(value)]


def check_geometry_givens(question: str) -> list[ConstraintResult]:
    """Chạy toàn bộ rule P1 trên dữ kiện đọc được từ đề.

    Trả danh sách rỗng nếu không nhận dạng được dữ kiện nào.
    """

    if not question or not str(question).strip():
        return []

    results: list[ConstraintResult] = []
    results.extend(_check_triangle_text(question))
    results.extend(_check_quadrilateral_text(question))
    results.extend(_check_circle_text(question))
    results.extend(_check_vector_text(question))

    # Hình giải tích & không gian: chỉ chạy khi đề có toạ độ/số liệu rõ ràng.
    try:
        from .coordinate_rules import check_coordinate_givens

        results.extend(check_coordinate_givens(question))
    except Exception:  # noqa: BLE001
        pass
    try:
        from .solid import check_solid_text

        results.extend(check_solid_text(question))
    except Exception:  # noqa: BLE001
        pass

    return results
