"""Test Pha 1: nhận diện mục tiêu, miền biến, đơn vị góc và đơn vị đo."""

from __future__ import annotations

from math_constraints import TargetType
from math_constraints.context import (
    detect_angle_unit,
    extract_context,
    extract_target,
    extract_var_domain_hints,
)
from math_constraints.units import (
    canonical_unit,
    extract_units,
    mixed_units,
    normalize_unit,
    to_canonical,
    unit_dimension,
)


# ---------------------------------------------------------------------------
# extract_target
# ---------------------------------------------------------------------------


def test_target_solve_equation():
    assert extract_target("Giải phương trình x^2 - 3x + 2 = 0")[0] is TargetType.SOLVE_VAR


def test_target_find_x():
    target, _expr = extract_target("Tìm x biết 2x + 1 = 5")
    assert target is TargetType.SOLVE_VAR


def test_target_find_roots():
    target, _expr = extract_target("Tìm nghiệm của phương trình x^2 - 4 = 0")
    assert target is TargetType.SOLVE_VAR


def test_target_evaluate_expression():
    target, expr = extract_target("Tính giá trị biểu thức P = x^2 + 1 tại x = 2")
    assert target is TargetType.EVALUATE_EXPR
    assert "x^2" in expr


def test_target_extremum():
    target, _expr = extract_target("Tìm giá trị nhỏ nhất của a + b")
    assert target is TargetType.EXTREMUM


def test_target_count_solutions():
    target, _expr = extract_target("Phương trình có bao nhiêu nghiệm?")
    assert target is TargetType.COUNT_SOLUTIONS


def test_target_prove():
    target, _expr = extract_target("Chứng minh rằng tam giác ABC đều")
    assert target is TargetType.PROVE


def test_target_classify_parameter():
    target, _expr = extract_target("Tìm m để phương trình có nghiệm")
    assert target is TargetType.CLASSIFY


def test_target_bien_luan():
    target, _expr = extract_target("Biện luận số nghiệm của phương trình")
    assert target is TargetType.CLASSIFY


def test_target_plain_area_is_unknown():
    target, _expr = extract_target("Tính diện tích hình vuông cạnh 5 cm")
    assert target is TargetType.UNKNOWN


# ---------------------------------------------------------------------------
# extract_var_domain_hints
# ---------------------------------------------------------------------------


def test_hint_positive_int():
    assert "positive_int" in extract_var_domain_hints("Tìm số nguyên dương n")


def test_hint_natural():
    assert "natural" in extract_var_domain_hints("Tìm số tự nhiên n thỏa mãn")


def test_hint_digit():
    assert "digit" in extract_var_domain_hints("Tìm chữ số hàng đơn vị của 27")


def test_hint_integer():
    assert "integer" in extract_var_domain_hints("Tìm số nguyên n")


def test_hint_real():
    assert "real" in extract_var_domain_hints("Tìm số thực x")


# ---------------------------------------------------------------------------
# detect_angle_unit
# ---------------------------------------------------------------------------


def test_angle_unit_degree_symbol():
    assert detect_angle_unit("Cho góc A = 60°") == "deg"


def test_angle_unit_degree_word():
    assert detect_angle_unit("Cho góc A = 60 độ") == "deg"


def test_angle_unit_radian():
    assert detect_angle_unit("Cho góc A = π/3 radian") == "rad"


def test_angle_unit_none():
    assert detect_angle_unit("Tính diện tích hình chữ nhật") == ""


# ---------------------------------------------------------------------------
# units
# ---------------------------------------------------------------------------


def test_units_extract_centimet():
    mentions = extract_units("Cạnh hình vuông dài 5 cm.")
    assert len(mentions) == 1
    mention = mentions[0]
    assert mention.canonical == "m"
    assert mention.dimension == "length"
    assert mention.value == 5


def test_units_decimal_comma():
    mentions = extract_units("Quãng đường 1,5 km")
    assert mentions[0].value == 1.5
    assert mentions[0].canonical == "m"


def test_units_square_centimet():
    mentions = extract_units("Diện tích 12 cm²")
    assert mentions[0].canonical == "m2"
    assert mentions[0].dimension == "area"


def test_units_standalone_unit():
    mentions = extract_units("Đơn vị đo là cm")
    assert any(item.canonical == "m" for item in mentions)


def test_units_ignore_variable_m():
    mentions = extract_units("Cho m là tham số, tìm m")
    assert mentions == []


def test_to_canonical_centimet():
    assert to_canonical(100, "cm") == 1.0


def test_to_canonical_kilomet():
    assert to_canonical(2, "km") == 2000.0


def test_to_canonical_unknown_unit():
    assert to_canonical(1, "parsec") is None


def test_normalize_unit_vietnamese():
    assert normalize_unit("mét") == "met"
    assert canonical_unit("mét") == "m"
    assert unit_dimension("mét") == "length"


def test_units_mixed_same_dimension():
    mentions = extract_units("Có 5 cm và 2 m")
    assert mixed_units(mentions) is True


def test_units_not_mixed_same_unit():
    mentions = extract_units("Có 5 cm và 3 cm")
    assert mixed_units(mentions) is False


def test_units_speed_kmh():
    mentions = extract_units("Vận tốc 60 km/h")
    assert mentions[0].dimension == "speed"
    assert abs(to_canonical(36, "km/h") - 10.0) < 1e-9


def test_context_exposes_new_fields():
    context = extract_context("Cho góc A = 60° và cạnh 5 cm")
    assert context.angle_unit == "deg"
    assert context.units
    assert context.target_type is TargetType.UNKNOWN
