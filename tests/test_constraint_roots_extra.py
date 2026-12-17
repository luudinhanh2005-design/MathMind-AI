"""Test bổ sung Pha 3.1: Abs, căn thức, parse_root định dạng mới."""

from __future__ import annotations

import sympy as sp

import math_constraints as mc
from math_constraints.status import Status


def _has_fail(results) -> bool:
    return any(result.status is Status.FAIL for result in results)


def test_abs_equation_is_defined_everywhere():
    results = mc.check_roots("|x| = x", [1])
    assert not _has_fail(results)


def test_abs_equation_rejects_wrong_root():
    results = mc.check_roots("|x - 2| = x - 2", [1])
    assert any(
        result.rule_id == "EXO-01" and result.status is Status.FAIL
        for result in results
    )


def test_radical_equation_accepts_valid_root():
    results = mc.check_roots(r"\sqrt{x} = x - 2", [4])
    assert any(
        result.rule_id == "EXO-01" and result.status is Status.PASS
        for result in results
    )
    assert not _has_fail(results)


def test_radical_equation_rejects_extraneous_root():
    results = mc.check_roots(r"\sqrt{x} = x - 2", [1])
    assert any(
        result.rule_id == "EXO-01" and result.status is Status.FAIL
        for result in results
    )


def test_parse_root_unary_and_latex_forms():
    from math_constraints.parser import parse_root

    assert parse_root("√2") == sp.sqrt(2)
    assert parse_root(r"\sqrt{2}") == sp.sqrt(2)
    assert parse_root("sqrt(2)") == sp.sqrt(2)
    assert parse_root("i") == sp.I
    assert parse_root(2) == 2
    assert parse_root(1.5) == sp.Float(1.5)


def test_roots_accept_parsed_latex_root():
    results = mc.check_roots("x^2 = 2", [r"-\sqrt{2}", r"\sqrt{2}"])
    assert not _has_fail(results)
