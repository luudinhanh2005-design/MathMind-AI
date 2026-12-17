"""Test Pha 3.2: TRG-01/02 chuẩn hoá góc và miền giá trị lượng giác."""

from __future__ import annotations

import sympy as sp

from math_constraints.status import Status
from math_constraints.trig_rules import (
    angles_equivalent,
    check_angle_ambiguity,
    check_trig_range,
    explicit_angle_unit,
    parse_angle,
)


# ---------------------------------------------------------------------------
# explicit_angle_unit / parse_angle
# ---------------------------------------------------------------------------


def test_degree_symbol():
    assert explicit_angle_unit("30°") == "deg"


def test_degree_latex():
    assert explicit_angle_unit(r"30^\circ") == "deg"
    assert explicit_angle_unit(r"30^{\circ}") == "deg"


def test_degree_word():
    assert explicit_angle_unit("30 độ") == "deg"


def test_radian_latex():
    assert explicit_angle_unit(r"\pi/6") == "rad"
    assert explicit_angle_unit("π/6") == "rad"
    assert explicit_angle_unit("0.5 rad") == "rad"


def test_bare_value_has_no_unit():
    assert explicit_angle_unit("30") == ""


def test_parse_angle_degree_to_radian():
    assert sp.simplify(parse_angle("30°") - sp.pi / 6) == 0
    assert sp.simplify(parse_angle(r"30^\circ") - sp.pi / 6) == 0


def test_parse_angle_assume_degrees():
    assert sp.simplify(parse_angle("30", "deg") - sp.pi / 6) == 0


def test_parse_angle_assume_radian():
    assert sp.simplify(parse_angle("0.5", "rad") - sp.Rational(1, 2)) == 0


def test_parse_angle_garbled():
    assert parse_angle("khong ro") is None


# ---------------------------------------------------------------------------
# angles_equivalent
# ---------------------------------------------------------------------------


def test_equivalent_degree_and_radian():
    assert angles_equivalent("30°", "pi/6") is Status.PASS


def test_bare_degrees_not_silently_passed():
    verdict = angles_equivalent("30", "pi/6")
    assert verdict is not Status.PASS


def test_question_unit_resolves_ambiguity():
    assert (
        angles_equivalent("30", "pi/6", question="Cho góc A = 30 độ") is Status.PASS
    )


def test_radian_question_makes_bare_degrees_different():
    verdict = angles_equivalent("30", "pi/6", question="Cho góc A = pi/6 radian")
    assert verdict is Status.FAIL


# ---------------------------------------------------------------------------
# check_trig_range — TRG-01
# ---------------------------------------------------------------------------


def test_sin_out_of_range_fails():
    result = check_trig_range("sin x = 3/2")
    assert result is not None
    assert result.rule_id == "TRG-01"
    assert result.status is Status.FAIL


def test_cos_out_of_range_fails():
    result = check_trig_range("cos x = -2")
    assert result is not None
    assert result.status is Status.FAIL


def test_trig_in_range_passes():
    result = check_trig_range("cos x = -1")
    assert result is not None
    assert result.status is Status.PASS


def test_coefficient_scaled_out_of_range_fails():
    result = check_trig_range("2 sin x = 3")
    assert result is not None
    assert result.status is Status.FAIL


def test_small_coefficient_handled():
    result = check_trig_range("0.1 sin x = 0.5")
    assert result is not None
    assert result.status is Status.FAIL


def test_squared_trig_skipped():
    assert check_trig_range("sin^2 x = 4") is None


def test_parameter_trig_skipped():
    assert check_trig_range("sin x = m") is None


def test_variable_coefficient_skipped():
    assert check_trig_range("x sin y = 2") is None


def test_symbolic_coefficient_skipped():
    assert check_trig_range("a sin x = 3") is None


def test_tan_not_range_checked():
    assert check_trig_range("tan x = 5") is None


def test_trig_without_equation_skipped():
    assert check_trig_range("Tính sin(30°)") is None


# ---------------------------------------------------------------------------
# check_angle_ambiguity — TRG-02
# ---------------------------------------------------------------------------


def test_bare_angle_without_question_unit_is_unknown():
    result = check_angle_ambiguity("Giải phương trình sin x = 1/2", "sin(30)")
    assert result is not None
    assert result.rule_id == "TRG-02"
    assert result.status is Status.UNKNOWN


def test_explicit_answer_unit_is_not_ambiguous():
    assert check_angle_ambiguity("Giải phương trình sin x = 1/2", "sin(30°)") is None


def test_explicit_question_unit_is_not_ambiguous():
    assert check_angle_ambiguity("Cho góc A = 30 độ", "sin(30)") is None


def test_non_trig_answer_not_ambiguous():
    assert check_angle_ambiguity("Tính diện tích hình vuông", "25") is None
