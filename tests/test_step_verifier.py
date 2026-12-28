"""Test Step-by-Step Reasoning Verifier."""

from __future__ import annotations

import pytest

from math_constraints.pipeline import evaluate_answer
from math_constraints.status import Status
from math_constraints.step_verifier import (
    check_solution_steps,
    verify_solution_steps,
    verify_step_equivalence,
)


@pytest.mark.parametrize(
    "prev, nxt",
    [
        ("2x = 4", "x = 2"),
        ("x^2 - 3x + 2 = 0", "(x-1)(x-2)=0"),
        ("x^2 = 4", "x = 2, x = -2"),
        ("x = 2", "2 = x"),
        ("2x > 4", "x > 2"),
    ],
)
def test_equivalent_steps(prev, nxt):
    verdict = verify_step_equivalence(prev, nxt)
    assert verdict["equivalent"] is True
    assert verdict["issue"] == "none"


def test_loss_of_solutions_when_dividing_by_variable():
    verdict = verify_step_equivalence("x^2 = 4", "x = 2")
    assert verdict["equivalent"] is False
    assert verdict["issue"] == "loss_of_solutions"
    assert "-2" in verdict["detail"]

    verdict = verify_step_equivalence("x^2 = 4x", "x = 4")
    assert verdict["equivalent"] is False
    assert verdict["issue"] == "loss_of_solutions"


def test_extra_solutions_when_squaring():
    verdict = verify_step_equivalence("x = 2", "x^2 = 4")
    assert verdict["equivalent"] is False
    assert verdict["issue"] == "extra_solutions"


def test_unparsed_step_is_unknown_not_fail():
    verdict = verify_step_equivalence("x^2 = 4", "từ đó suy ra nghiệm")
    assert verdict["equivalent"] is None
    assert verdict["issue"] == "unparsed"


def test_variable_can_be_string():
    verdict = verify_step_equivalence("2t = 4", "t = 2", variable="t")
    assert verdict["equivalent"] is True
    result = verify_solution_steps(["2t = 4", "t = 2"], variable="t")
    assert result["overall_valid"] is True


def test_forbidden_division_without_nonzero_condition():
    result = verify_solution_steps(["x^2 = 4x", "chia hai ve cho x duoc x = 4"])
    assert result["overall_valid"] is False
    assert any("chia" in message for message in result["forbidden_violations"])


def test_derivative_notation_is_not_division():
    result = verify_solution_steps(
        [
            r"f(x) = 3x^2 + \cos x",
            r"\int (3x^2+\cos x)\,dx = \int 3x^2\,dx + \int \cos x\,dx",
            r"= x^3 + \sin x + C",
            r"\frac{d}{dx}(x^3+\sin x+C) = 3x^2+\cos x",
        ]
    )
    assert result["forbidden_violations"] == []
    assert not any(
        item["rule_id"] == "STEP-03" and item["status"] == "FAIL"
        for item in result["violations"]
    )


@pytest.mark.parametrize(
    "line",
    [
        r"\frac{d}{dx}(x^3) = 3x^2",
        r"\dfrac{d}{dx}(x^3) = 3x^2",
        r"\frac{dy}{dx} = 3x^2",
        r"\frac{d^2 y}{dx^2} = 6x",
        r"\frac{\mathrm{d}}{\mathrm{d}x}(x^3) = 3x^2",
        r"d/dx(x^3) = 3x^2",
        r"\mathrm{d}/\mathrm{d}x(x^3) = 3x^2",
    ],
)
def test_derivative_operator_variants_are_not_division(line):
    result = verify_solution_steps(["x = 1", line])
    assert result["forbidden_violations"] == []


@pytest.mark.parametrize(
    "next_line, divisor",
    [
        (r"\frac{x^2}{x} = \frac{4x}{x}", "x"),
        (r"\frac{x^2}{x+1} = \frac{4x}{x+1}", "x+1"),
    ],
)
def test_actual_division_by_variable_is_still_flagged(next_line, divisor):
    result = verify_solution_steps(["x^2 = 4x", next_line])
    assert any(
        f"'{divisor}'" in message
        for message in result["forbidden_violations"]
    )


def test_forbidden_division_with_condition_is_allowed():
    result = verify_solution_steps(["x^2 = 4x", "x khac 0", "x = 4"])
    assert result["forbidden_violations"] == []
    assert result["overall_valid"] is True


def test_condition_in_same_line_removes_root():
    result = verify_solution_steps(["x^2 = 4x (x khac 0)", "x = 4"])
    assert result["overall_valid"] is True


def test_forbidden_inequality_multiplication():
    result = verify_solution_steps(["2x > 4", "nhan hai ve voi x duoc 2x^2 > 4x"])
    assert result["overall_valid"] is False
    assert any("bất phương trình" in message for message in result["forbidden_violations"])


def test_solution_steps_pass_and_fail():
    good = verify_solution_steps(["x^2 = 4", "x = 2, x = -2"])
    assert good["overall_valid"] is True
    assert good["status"] == "PASS"

    bad = verify_solution_steps(["x^2 = 4", "x = 2"])
    assert bad["overall_valid"] is False
    assert bad["status"] == "FAIL"
    assert bad["loss_of_solutions"] is True


def test_check_solution_steps_returns_constraint_results():
    results = check_solution_steps(["2x = 4", "x = 2"])
    assert len(results) == 1
    assert results[0].rule_id == "STEP-00"
    assert results[0].status is Status.PASS

    results = check_solution_steps(["x^2 = 4", "x = 2"])
    assert any(item.rule_id == "STEP-01" and item.status is Status.FAIL for item in results)


def test_pipeline_runs_step_stage_on_loss():
    report = evaluate_answer(
        "Giải phương trình x^2 = 4",
        r"\boxed{2}",
        solution="x^2 = 4\nx = 2",
    )
    assert report.overall_status is Status.FAIL
    assert any(item.rule_id == "STEP-01" for item in report.results)


def test_pipeline_accepts_complete_solution():
    report = evaluate_answer(
        "Giải phương trình x^2 = 4",
        r"\boxed{2; -2}",
        solution="x^2 = 4\nx = 2, x = -2",
    )
    assert not any(item.rule_id == "STEP-01" for item in report.results)
    assert report.overall_status is not Status.FAIL


@pytest.mark.parametrize(
    "prev, nxt",
    [
        ("log(x) = 2", "x = 100"),
        ("log(x) = 3", "x = 1000"),
        (r"\log_{2}(x) = 3", "x = 8"),
        ("ln(x) = 1", "x = exp(1)"),
    ],
)
def test_logarithm_conventions(prev, nxt):
    verdict = verify_step_equivalence(prev, nxt)
    assert verdict["equivalent"] is True


def test_wrong_log_solution_still_fails():
    verdict = verify_step_equivalence("log(x) = 2", "x = 10")
    assert verdict["equivalent"] is False


@pytest.mark.parametrize(
    "steps",
    [
        ["x^2 = 4", "x = -2", "x = 2"],
        ["x^2 = 4", "x = 2", "x = -2"],
        ["x^2 = 4", "x = -2", "x = 2", r"\boxed{2; -2}"],
    ],
)
def test_listed_roots_are_merged(steps):
    result = verify_solution_steps(steps)
    assert result["overall_valid"] is True
    assert result["loss_of_solutions"] is False


def test_boxed_only_line_is_ignored_in_string_solution():
    result = verify_solution_steps("x^2 = 4\nx = 2, x = -2\n\\boxed{2; -2}")
    assert result["overall_valid"] is True


def test_verifier_uses_solution_steps(monkeypatch):
    from verifier import (
        STATUS_FAILED,
        STATUS_UNVERIFIED,
        VerificationResult,
        _apply_constraint_checks,
    )

    monkeypatch.delenv("MATH_CONSTRAINTS_STEPS", raising=False)
    result = _apply_constraint_checks(
        "Giải phương trình x^2 = 4",
        "2",
        VerificationResult(STATUS_UNVERIFIED, "none", "chưa kiểm chứng"),
        solution="x^2 = 4\nx = 2",
    )
    assert result.status == STATUS_FAILED
    assert any(
        item["rule_id"] == "STEP-01" for item in result.constraint_results
    )


def test_verifier_steps_can_be_disabled(monkeypatch):
    from verifier import (
        STATUS_UNVERIFIED,
        VerificationResult,
        _apply_constraint_checks,
    )

    monkeypatch.setenv("MATH_CONSTRAINTS_STEPS", "0")
    result = _apply_constraint_checks(
        "Giải phương trình x^2 = 4",
        "2",
        VerificationResult(STATUS_UNVERIFIED, "none", "chưa kiểm chứng"),
        solution="x^2 = 4\nx = 2",
    )
    assert not any(
        item["rule_id"].startswith("STEP")
        for item in result.constraint_results
    )

