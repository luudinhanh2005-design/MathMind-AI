"""Regression tests for deterministic math-tool dispatch bugs found in QA."""

from ai_engine.math_tools import solve


def test_combination_function_notation_is_case_insensitive():
    result = solve("Tính C(10, 4).")
    assert result is not None
    assert result.kind == "combination"
    assert result.answer == "210"


def test_permutation_function_notation_is_case_insensitive():
    result = solve("Tính A(5, 2).")
    assert result is not None
    assert result.kind == "permutation"
    assert result.answer == "20"


def test_unaccented_ucln_notation_is_supported():
    result = solve("Tính UCLN(48, 18).")
    assert result is not None
    assert result.kind == "gcd"
    assert result.answer == "6"
