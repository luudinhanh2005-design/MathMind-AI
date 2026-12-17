"""Test observability (UNKNOWN logging) và self-correction loop."""

from __future__ import annotations

import json

import pytest

from math_constraints import solve_with_self_correction
from math_constraints.observability import (
    record_evaluation,
    summarize_unknown,
)
from math_constraints.pipeline import evaluate_answer
from math_constraints.status import Status, make_report, pass_result, unknown_result


def test_record_and_summarize_unknown(tmp_path):
    log_file = tmp_path / "obs.jsonl"
    report = make_report([unknown_result("ANS-00", "không trích xuất được")])
    assert record_evaluation(
        report, question="Câu hỏi lạ", answer="???", path=log_file
    )

    ok_report = make_report([pass_result("DOM-00", "ok")])
    record_evaluation(ok_report, question="2 + 3", answer="5", path=log_file)

    summary = summarize_unknown(log_file)
    assert summary["total"] == 2
    assert summary["unknown"] == 1
    assert summary["passed"] == 1
    assert summary["unknown_rate"] == 0.5
    assert summary["top_unknown_rules"] == [("ANS-00", 1)]
    assert summary["unknown_examples"] == ["Câu hỏi lạ"]


def test_disabled_by_default(monkeypatch, tmp_path):
    monkeypatch.delenv("MATH_CONSTRAINTS_OBSERVABILITY", raising=False)
    monkeypatch.setenv(
        "MATH_CONSTRAINTS_OBSERVABILITY_PATH", str(tmp_path / "obs.jsonl")
    )
    from math_constraints.observability import maybe_record

    report = make_report([unknown_result("ANS-00", "x")])
    assert maybe_record(report, question="q") is False
    assert not (tmp_path / "obs.jsonl").exists()


def test_jsonl_is_valid_json(tmp_path):
    log_file = tmp_path / "obs.jsonl"
    evaluate_report = evaluate_answer("Tính 2 + 3", "5")
    record_evaluation(
        evaluate_report,
        question="Tính 2 + 3",
        answer="5",
        path=log_file,
    )
    entry = json.loads(log_file.read_text(encoding="utf-8").splitlines()[0])
    assert entry["status"] in {"PASS", "FAIL", "UNKNOWN"}
    assert "results" in entry


def test_self_correction_retries_and_succeeds():
    prompts: list[str] = []

    def fake_generate(prompt: str) -> str:
        prompts.append(prompt)
        if "STEP-01" in prompt:
            return "x^2 = 4\nx = 2, x = -2\n\\boxed{2; -2}"
        return "x^2 = 4\nx = 2\n\\boxed{2}"

    result = solve_with_self_correction(
        "Giải phương trình x^2 = 4", fake_generate, attempts=2
    )
    assert result["success"] is True
    assert result["attempts_used"] == 2
    assert result["best_status"] == Status.PASS.value
    assert len(prompts) == 2
    assert "STEP-01" in prompts[1]


def test_self_correction_stops_when_first_attempt_passes():
    def fake_generate(prompt: str) -> str:
        return "2x = 4\nx = 2\n\\boxed{2}"

    result = solve_with_self_correction(
        "Giải phương trình 2x = 4", fake_generate, attempts=3
    )
    assert result["success"] is True
    assert result["attempts_used"] == 1


def test_self_correction_keeps_best_when_all_fail():
    def fake_generate(prompt: str) -> str:
        return "x^2 = 4\nx = 2\n\\boxed{2}"

    result = solve_with_self_correction("Giải x^2 = 4", fake_generate, attempts=2)
    assert result["success"] is False
    assert result["attempts_used"] == 2
    assert result["best_status"] == Status.FAIL.value
