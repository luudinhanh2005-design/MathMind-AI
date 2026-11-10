"""Test answer linter."""

import answer_linter


def test_probability_over_100_is_flagged():
    issues = answer_linter.lint_answer("Xác suất xảy ra là bao nhiêu?", "120%")
    assert issues


def test_probability_within_100_is_clean():
    assert answer_linter.lint_answer("Xác suất xảy ra là bao nhiêu?", "45%") == []


def test_negative_length_is_flagged():
    issues = answer_linter.lint_answer("Tính độ dài đoạn AB", "-5 cm")
    assert issues


def test_fraction_count_is_flagged():
    issues = answer_linter.lint_answer("Có bao nhiêu học sinh?", "4/3")
    assert issues


def test_empty_answer_is_clean():
    assert answer_linter.lint_answer("Bất kỳ", "") == []
