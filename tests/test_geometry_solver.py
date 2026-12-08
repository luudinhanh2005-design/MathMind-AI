"""Unit tests cho modular GeometrySolver."""

from __future__ import annotations

import pytest
import sympy as sp

from ai_engine.geometry import (
    CONTRADICTORY,
    INSUFFICIENT_DATA,
    SOLVED,
    UNSUPPORTED,
    parse,
    solve,
)


def _num_eq(sol_expr: str, expected: str) -> bool:
    return sp.simplify(sp.sympify(sol_expr) - sp.sympify(expected)) == 0


def test_triangle_pythagoras_hypotenuse_and_leg():
    s1 = solve(parse("Tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC."))
    assert s1.status == SOLVED
    assert s1.method == "pythagorean_theorem"
    assert _num_eq(s1.exact_expr, "5")
    assert s1.unit == "cm"

    s2 = solve(parse("Tam giác ABC vuông tại A, BC = 10, AB = 6. Tính AC."))
    assert s2.status == SOLVED
    assert _num_eq(s2.exact_expr, "8")


def test_triangle_angles_equilateral_heron_and_area():
    s_ang = solve(parse("Tam giác ABC có góc A = 50 độ, góc B = 60 độ. Tính góc C."))
    assert s_ang.status == SOLVED and _num_eq(s_ang.exact_expr, "70")

    s_eq = solve(parse("Tính diện tích tam giác đều cạnh 4 cm."))
    assert s_eq.status == SOLVED and _num_eq(s_eq.exact_expr, "4*sqrt(3)")

    s_bh = solve(parse("Tính diện tích tam giác có đáy 10 cm, chiều cao 6 cm."))
    assert s_bh.status == SOLVED and _num_eq(s_bh.exact_expr, "30")

    s_heron = solve(parse("Tính diện tích tam giác có ba cạnh 3, 4, 5."))
    assert s_heron.status == SOLVED and _num_eq(s_heron.exact_expr, "6")


def test_quadrilaterals():
    assert _num_eq(solve(parse("Tính diện tích hình vuông cạnh 6 cm.")).exact_expr, "36")
    assert _num_eq(solve(parse("Tính chu vi hình chữ nhật chiều dài 8, chiều rộng 3.")).exact_expr, "22")
    assert _num_eq(solve(parse("Tính diện tích hình bình hành đáy 7 cm, chiều cao 4 cm.")).exact_expr, "28")
    assert _num_eq(solve(parse("Hình thoi có hai đường chéo 6 cm và 8 cm. Tính diện tích.")).exact_expr, "24")
    assert _num_eq(solve(parse("Hình thang có đáy lớn 10, đáy nhỏ 6, chiều cao 4. Tính diện tích.")).exact_expr, "32")


def test_circle_all_cases():
    assert _num_eq(solve(parse("Tính diện tích hình tròn bán kính 3.")).exact_expr, "9*pi")
    assert _num_eq(solve(parse("Tính chu vi hình tròn đường kính 10.")).exact_expr, "10*pi")
    assert _num_eq(solve(parse("Đường tròn có góc ở tâm 80 độ. Tính góc nội tiếp cùng chắn cung đó.")).exact_expr, "40")
    assert _num_eq(solve(parse("Đường tròn bán kính 5 cm, dây cung có khoảng cách từ tâm là 3 cm. Tính độ dài dây cung.")).exact_expr, "8")
    assert _num_eq(solve(parse("Đường tròn tâm O bán kính 3 cm, điểm M có OM = 5 cm. Tính độ dài tiếp tuyến MT.")).exact_expr, "4")


def test_polygon_regular_and_angles():
    assert _num_eq(solve(parse("Tính tổng các góc trong của lục giác.")).exact_expr, "720")
    assert _num_eq(solve(parse("Tính mỗi góc trong của ngũ giác đều.")).exact_expr, "108")
    assert _num_eq(solve(parse("Tính chu vi đa giác đều 6 cạnh biết cạnh 5 cm.")).exact_expr, "30")


def test_coordinate_geometry():
    assert _num_eq(solve(parse("Tính khoảng cách giữa hai điểm A(1, 2) và B(4, 6).")).exact_expr, "5")
    s_mid = solve(parse("Tìm tọa độ trung điểm của A(2, 4) và B(6, 8)."))
    assert s_mid.status == SOLVED and s_mid.exact_expr == "(4, 6)"
    s_int = solve(parse("Tìm giao điểm của d1: y = 2x + 1 và d2: y = -x + 4."))
    assert s_int.status == SOLVED and s_int.exact_expr == "(1, 3)"
    s_area = solve(parse("Tính diện tích đa giác có đỉnh A(0, 0), B(4, 0), C(4, 3), D(0, 3)."))
    assert s_area.status == SOLVED and _num_eq(s_area.exact_expr, "12")


def test_solid_geometry():
    assert _num_eq(solve(parse("Tính thể tích hình trụ bán kính 3 cm, chiều cao 5 cm.")).exact_expr, "45*pi")
    assert _num_eq(solve(parse("Tính thể tích hình nón bán kính 3 cm, chiều cao 4 cm.")).exact_expr, "12*pi")
    assert _num_eq(solve(parse("Tính thể tích hình cầu bán kính 3 cm.")).exact_expr, "36*pi")
    assert _num_eq(solve(parse("Tính thể tích hình lập phương cạnh 4 cm.")).exact_expr, "64")


def test_edge_cases_missing_contradictory_unsupported():
    s_insuf = solve(parse("Tính diện tích hình tròn."))
    assert s_insuf.status in {INSUFFICIENT_DATA, UNSUPPORTED}

    s_contra = solve(parse("Tính diện tích tam giác có ba cạnh 1, 2, 10."))
    assert s_contra.status == CONTRADICTORY

    s_unsup = solve(parse("Chứng minh ba đường cao đồng quy tại trực tâm."))
    assert s_unsup.status == UNSUPPORTED
