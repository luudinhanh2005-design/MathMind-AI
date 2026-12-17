"""Test Pha 2.1: tương đương biểu thức symbolic + numeric spot-check."""

from __future__ import annotations

import sympy as sp

from math_constraints.equivalence import (
    expressions_equivalent,
    numeric_spot_check,
    symbolic_difference,
)
from math_constraints.status import Status


def test_equivalent_radical_rationalisation():
    assert expressions_equivalent("1/(sqrt(2)-1)", "sqrt(2)+1") is Status.PASS


def test_equivalent_radical_simplification():
    assert expressions_equivalent("2sqrt(3)", "sqrt(12)") is Status.PASS


def test_equivalent_rational_expression():
    assert expressions_equivalent("(x^2-1)/(x-1)", "x+1") is Status.PASS


def test_expand_square():
    assert expressions_equivalent("(x+1)^2", "x^2+2x+1") is Status.PASS


def test_reciprocal_power():
    assert expressions_equivalent("1/x", "x^(-1)") is Status.PASS


def test_not_equivalent_linear():
    assert expressions_equivalent("x+1", "x+2") is Status.FAIL


def test_degree_and_radian_equivalent():
    assert expressions_equivalent("sin(30°)", "sin(pi/6)") is Status.PASS


def test_bare_degrees_not_radians():
    assert expressions_equivalent("sin(30)", "sin(30°)") is Status.FAIL


def test_unparseable_returns_unknown():
    assert expressions_equivalent("khong ro", "x") is Status.UNKNOWN


def test_branchy_numeric_unknown():
    # Miền xác định hẹp: không đủ điểm để kết luận.
    assert expressions_equivalent("sqrt(1-x^2)", "x") is Status.UNKNOWN


def test_symbolic_difference_zero():
    difference = symbolic_difference(
        sp.sympify("(x+1)^2"), sp.sympify("x^2 + 2*x + 1")
    )
    assert difference == 0


def test_numeric_spot_check_pass():
    x = sp.Symbol("x")
    assert numeric_spot_check(x + 1, 1 + x, x) is Status.PASS


def test_numeric_spot_check_fail():
    x = sp.Symbol("x")
    assert numeric_spot_check(x, x + 3, x) is Status.FAIL
