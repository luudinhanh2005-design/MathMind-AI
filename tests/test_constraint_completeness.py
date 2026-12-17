"""Test Pha 3.1: CMP-01 phát hiện đáp án thiếu nghiệm."""

from __future__ import annotations

import pytest

import math_constraints.completeness as completeness
from math_constraints.status import Status


@pytest.fixture
def cmp_enabled(monkeypatch):
    monkeypatch.setattr(completeness, "CMP_ENABLED", True)
    return completeness


def _rule_status(result) -> tuple[str, Status] | None:
    if result is None:
        return None
    return result.rule_id, result.status


def test_cmp_disabled_by_default():
    assert completeness.check_missing_roots("Giải phương trình x^2 = x", "x = 1") is None


def test_cmp_detects_missing_zero_root(cmp_enabled):
    result = cmp_enabled.check_missing_roots("Giải phương trình x^2 = x", "x = 1")
    assert _rule_status(result) == ("CMP-01", Status.FAIL)
    assert "0" in result.message


def test_cmp_detects_missing_negative_root(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^3 = x", "x = 0, x = 1"
    )
    assert _rule_status(result) == ("CMP-01", Status.FAIL)
    assert "-1" in result.message


def test_cmp_detects_missing_root_quadratic(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^2 - 5x + 6 = 0", "x = 2"
    )
    assert _rule_status(result) == ("CMP-01", Status.FAIL)
    assert "3" in result.message


def test_cmp_pass_when_all_roots_present(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^2 - 5x + 6 = 0", "x = 2, x = 3"
    )
    assert _rule_status(result) == ("CMP-01", Status.PASS)


def test_cmp_pass_with_semicolon_separator(cmp_enabled):
    result = cmp_enabled.check_missing_roots("Giải phương trình x^2 = 4", "x = 2; x = -2")
    assert _rule_status(result) == ("CMP-01", Status.PASS)


def test_cmp_pass_with_set_notation(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^2 = 4", r"S = \{-2; 2\}"
    )
    # Dấu ngoặc LaTeX có thể không parse được; chỉ cần không FAIL oan.
    assert result is None or result.status is not Status.FAIL


def test_cmp_ignores_extra_roots(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^2 - 3x + 2 = 0", "x = 1, x = 2, x = 5"
    )
    assert _rule_status(result) == ("CMP-01", Status.PASS)


def test_cmp_skips_approximate_answers(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots(
            "Giải phương trình x^2 - 3x + 2 = 0", "x = 1.41"
        )
        is None
    )


def test_cmp_skips_approximate_irrational(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots("Giải phương trình x^2 = 2", "x = 1.4142")
        is None
    )


def test_cmp_accepts_exact_irrational(cmp_enabled):
    result = cmp_enabled.check_missing_roots(
        "Giải phương trình x^2 = 2", "x = sqrt(2), x = -sqrt(2)"
    )
    assert _rule_status(result) == ("CMP-01", Status.PASS)


def test_cmp_respects_inequality_bounds(cmp_enabled):
    result = cmp_enabled.check_missing_roots("Cho x > 0 và x^2 = 4", "x = 2")
    assert result is not None
    assert result.status is not Status.FAIL


def test_cmp_skips_parameter_question(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots(
            "Tìm m để phương trình x^2 = m có nghiệm", "m = 1"
        )
        is None
    )


def test_cmp_skips_system(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots(
            "Giải hệ phương trình x + y = 3; x - y = 1", "x = 2, y = 1"
        )
        is None
    )


def test_cmp_skips_non_polynomial(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots(
            "Giải phương trình sqrt(x) = x - 2", "x = 4"
        )
        is None
    )


def test_cmp_skips_prove_question(cmp_enabled):
    assert (
        cmp_enabled.check_missing_roots(
            "Chứng minh rằng x^2 = 4 có hai nghiệm", "x = 2, x = -2"
        )
        is None
    )
