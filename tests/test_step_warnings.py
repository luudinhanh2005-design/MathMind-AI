"""Cảnh báo bước giải do model sinh khi có mâu thuẫn rõ ràng."""

from __future__ import annotations

from ai_engine.steps.verify import annotate_step_warnings


def _solution(*math_lines: list[str]) -> dict:
    return {
        "source": "model",
        "steps": [
            {"order": index + 1, "body": "", "math": lines}
            for index, lines in enumerate(math_lines)
        ],
    }


def test_flags_impossible_angle_and_zero_length():
    solution = _solution([r"\angle BOC = 0^\circ"], ["BC = 0"])
    annotate_step_warnings(solution)
    assert "warning" in solution["steps"][0]
    assert "warning" in solution["steps"][1]


def test_flags_false_numeric_equality():
    solution = _solution(["12 + 4 + 9 = 17"])
    annotate_step_warnings(solution)
    assert "warning" in solution["steps"][0]


def test_flags_non_equivalent_chain():
    solution = _solution(
        ["x^2 = 4"],
        ["x = 2"],
    )
    annotate_step_warnings(solution)
    assert "warning" in solution["steps"][1]


def test_does_not_touch_deterministic_solution():
    solution = {"source": "sympy", "steps": [{"order": 1, "body": "", "math": [r"\angle BOC = 0^\circ"]}]}
    annotate_step_warnings(solution)
    assert "warning" not in solution["steps"][0]
