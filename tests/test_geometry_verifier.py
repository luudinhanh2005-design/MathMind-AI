"""Unit tests cho GeometryVerifier."""

from __future__ import annotations

from ai_engine.geometry import (
    FAILED,
    INSUFFICIENT_DATA,
    SOLVED,
    UNSUPPORTED,
    UNVERIFIED,
    VERIFIED,
    GeometrySolution,
    parse,
    solve,
    verify,
)


def test_verify_correct_and_equivalent_answer():
    prob = parse("Tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC.")
    sol = solve(prob)
    res = verify(prob, sol, llm_final_answer="5")
    assert res.status == VERIFIED
    assert res.comparison.get("equivalent") is True


def test_verify_wrong_llm_answer_detected_as_failed():
    prob = parse("Tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC.")
    sol = solve(prob)
    res = verify(prob, sol, llm_final_answer="7")
    assert res.status == FAILED
    assert res.comparison.get("equivalent") is False


def test_verify_wrong_calculation_in_solution():
    prob = parse("Hình vuông cạnh 4 cm. Tính diện tích.")
    bad_sol = GeometrySolution(
        status=SOLVED,
        method="square_area",
        final_answer="12",
        exact_expr="12",
        numeric_value=12.0,
        calculations=[{"expr": "4^2", "result": "12"}],
    )
    res = verify(prob, bad_sol)
    assert res.status == FAILED


def test_verify_unit_conflict():
    prob = parse("Hình vuông cạnh 4 cm. Tính chu vi.")
    sol = solve(prob)
    res = verify(prob, sol, llm_final_answer="16 m")
    assert res.status == FAILED


def test_verify_negative_geometric_magnitude_fails():
    prob = parse("Hình vuông cạnh 4 cm. Tính diện tích.")
    bad_sol = GeometrySolution(
        status=SOLVED,
        method="square_area",
        final_answer="-16",
        exact_expr="-16",
        numeric_value=-16.0,
    )
    res = verify(prob, bad_sol)
    assert res.status == FAILED


def test_verify_insufficient_and_unsupported():
    p_insuf = parse("Tính diện tích.")
    res_insuf = verify(p_insuf, solve(p_insuf))
    assert res_insuf.status == INSUFFICIENT_DATA

    p_unsup = parse("Chứng minh hai tam giác đồng dạng.")
    res_unsup = verify(p_unsup, solve(p_unsup))
    assert res_unsup.status == UNSUPPORTED

    res_llm_unsup = verify(p_unsup, solve(p_unsup), llm_final_answer="đpcm")
    assert res_llm_unsup.status == UNVERIFIED
