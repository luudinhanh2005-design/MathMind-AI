"""Test Pha 2.2: parse tập nghiệm khoảng/đoạn/hợp/giao (SET-01)."""

from __future__ import annotations

import sympy as sp

from math_constraints.intervals import parse_set, sets_equivalent


def test_parse_closed_interval():
    assert parse_set("[1; 2]") == sp.Interval(1, 2)


def test_parse_open_interval():
    assert parse_set("(1; 2)") == sp.Interval.open(1, 2)


def test_parse_half_open_intervals():
    assert parse_set("[1; 2)") == sp.Interval.Ropen(1, 2)
    assert parse_set("(1; 2]") == sp.Interval.Lopen(1, 2)


def test_parse_infinite_interval():
    assert parse_set("(-∞; 1]") == sp.Interval(-sp.oo, 1)
    assert parse_set("[2; +∞)") == sp.Interval(2, sp.oo)


def test_parse_finite_set_ignores_order():
    assert parse_set("{1; -3}") == sp.FiniteSet(-3, 1)


def test_parse_reals_and_empty():
    assert parse_set("R") == sp.S.Reals
    assert parse_set("∅") == sp.EmptySet


def test_parse_union_symbol_and_words():
    left = parse_set("(-∞; 1] ∪ (3; +∞)")
    right = parse_set("x ≤ 1 hoặc x > 3")
    assert left == right


def test_parse_inequality_chain():
    assert parse_set("1 < x ≤ 2") == sp.Interval.Lopen(1, 2)


def test_parse_system_intersection():
    assert parse_set("{x > 0, x < 2}") == sp.Interval.open(0, 2)


def test_parse_complement_point():
    assert parse_set("x ≠ 0") == parse_set("R \\ {0}")


def test_parse_prefixed_answer():
    assert parse_set("S = {1; -3}") == sp.FiniteSet(-3, 1)
    assert parse_set("x in (1; 2)") == sp.Interval.open(1, 2)


def test_parse_garbled_returns_none():
    assert parse_set("khong ro") is None
    assert parse_set("2") is None


def test_equivalent_intervals():
    assert sets_equivalent("(1; 2)", "1 < x < 2") is True
    assert sets_equivalent("x > 2", "(2; +∞)") is True


def test_open_closed_interval_not_equivalent():
    assert sets_equivalent("[1; 2]", "(1; 2)") is False


def test_equivalent_unions():
    assert (
        sets_equivalent("(-∞; 1] ∪ (3; +∞)", "x ≤ 1 hoặc x > 3") is True
    )


def test_unparseable_equivalence_unknown():
    assert sets_equivalent("khong ro", "(1; 2)") is None
