"""Test LLM output extractor (answer_extractor)."""

from __future__ import annotations

import pytest

from math_constraints.answer_extractor import (
    extract_boxed_contents,
    needs_extraction,
    normalize_answer,
    render_answer,
)


@pytest.mark.parametrize(
    "raw, expected, fmt",
    [
        (r"\boxed{42}", [42], "boxed"),
        (r"\boxed{-3}", [-3], "boxed"),
        (r"\boxed{3.5}", [3.5], "boxed"),
        (r"\boxed{\frac{1}{2}}", [0.5], "boxed"),
        (r"\boxed{x = 2 \text{ (thoả mãn)}}", [2], "boxed"),
        (r"\boxed{x_1=1, x_2=2}", [1, 2], "boxed"),
        (r"\boxed{1; 2}", [1, 2], "boxed"),
        (r"x \in \{1; 2\}", [1, 2], "set_notation"),
        (r"x \in \{1, 2\}", [1, 2], "set_notation"),
        (r"S = \{1, 2\}", [1, 2], "set_declaration"),
        (r"S=\{1;2\}", [1, 2], "set_declaration"),
        (r"x_1 = -1;\; x_2 = 3", [-1, 3], "plain"),
        (r"<think>đây là suy nghĩ</think>\boxed{7}", [7], "boxed"),
        (r"\boxed{0,5}", [0.5], "boxed"),
        (r"\boxed{50\%}", [0.5], "boxed"),
    ],
)
def test_normalize_answer_formats(raw, expected, fmt):
    result = normalize_answer(raw)
    assert result["success"] is True
    assert result["answer"] == expected
    assert result["format"] == fmt


def test_normalize_answer_keeps_symbolic_exact():
    result = normalize_answer(r"\boxed{x = \sqrt{2}}")
    assert result["success"] is True
    assert result["normalized"] == "sqrt(2)"


def test_normalize_answer_rejects_prose():
    result = normalize_answer("khong ro dap an")
    assert result["success"] is False
    assert result["answer"] is None


def test_normalize_answer_nested_braces():
    contents = extract_boxed_contents(r"\\boxed{x = \frac{1}{2}}")
    assert contents == [r"x = \frac{1}{2}"]
    assert normalize_answer(r"\\boxed{x = \frac{1}{2}}")["answer"] == [0.5]


def test_render_answer_round_trip():
    result = normalize_answer(r"\boxed{x_1=1, x_2=2}")
    assert render_answer(result) == "1, 2"
    assert normalize_answer(render_answer(result))["answer"] == [1, 2]


@pytest.mark.parametrize(
    "raw, expected",
    [
        (r"\boxed{2}", True),
        (r"\boxed{x = 2 \text{ (ok)}}", True),
        (r"x \in \{1; 2\}", True),
        ("2, 3", False),
        ("", False),
    ],
)
def test_needs_extraction(raw, expected):
    assert needs_extraction(raw) is expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        (r"\boxed{x = \pm 2}", [2, -2]),
        (r"\boxed{x = \mp 2}", [-2, 2]),
        (r"\boxed{x = 2 \text{ hoặc } x = -2}", [2, -2]),
        (r"\boxed{x = 2 \text{ và } x = -2}", [2, -2]),
        (r"\boxed{x = 2 \text{ or } x = -2}", [2, -2]),
    ],
)
def test_dual_signs_and_connectors(raw, expected):
    result = normalize_answer(raw)
    assert result["success"] is True
    assert result["answer"] == expected


def test_normalize_ordered_pair():
    result = normalize_answer(r"\boxed{(x,y)=(1,2)}")
    assert result["success"] is True
    assert result["answer"] == [(1, 2)]
    assert render_answer(result) == "(1, 2)"


def test_dual_sign_symbolic_keeps_exact_values():
    result = normalize_answer(r"\boxed{-1 \pm \sqrt{2}}")
    assert result["success"] is True
    assert result["answer"] == ["-1+sqrt(2)", "-1-sqrt(2)"]


@pytest.mark.parametrize(
    "raw",
    [
        r"\boxed{x \in \mathbb{R}}",
    ],
)
def test_unhandled_notations_fail_cleanly(raw):
    # Không bóc được thì phải trả thất bại rõ ràng để pipeline đánh UNKNOWN,
    # không được lặng lẽ lấy số cuối cùng (dễ chấm oan).
    assert normalize_answer(raw)["success"] is False


@pytest.mark.parametrize(
    "raw, expected",
    [
        (r"x \in (1; 2)", "(1; 2)"),
        (r"x \in [1; 2)", "[1; 2)"),
        (r"x \in (1; 2]", "(1; 2]"),
        (r"x \in [1; 2]", "[1; 2]"),
        (r"\boxed{x \in (1; 2)}", "(1; 2)"),
        (r"\boxed{x \in [1; 2)}", "[1; 2)"),
    ],
)
def test_interval_notation_extracted(raw, expected):
    # Khoảng (interval) phải được bóc thành dạng chuỗi để lớp kiểm tra phía
    # trên so sánh tập nghiệm, không hiểu nhầm thành cặp toạ độ hay số cuối.
    result = normalize_answer(raw)
    assert result["success"] is True
    assert result["format"] == "interval"
    assert result["answer"] == [expected]
    assert result["normalized"] == expected


def test_sandbox_marks_unparsed_llm_answer_unknown():
    from math_constraints.sandbox import _dispatch

    results = _dispatch(
        "answer", {"question": "Tìm x", "answer": r"\boxed{x \in \mathbb{R}}"}
    )
    assert [item["rule_id"] for item in results] == ["EXT-00"]
    assert results[0]["status"] == "UNKNOWN"

