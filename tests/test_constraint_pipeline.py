"""Test Pha 4.2: pipeline 3 trạng thái, short-circuit và bọc lỗi."""

from __future__ import annotations

import pytest

import math_constraints.completeness as completeness
import math_constraints.sandbox as sandbox
from math_constraints.pipeline import evaluate_answer
from math_constraints.status import Status


@pytest.fixture(scope="module", autouse=True)
def _warm_sandbox():
    sandbox.warmup()
    yield
    sandbox.shutdown()


def _rule_statuses(report) -> set[tuple[str, Status]]:
    return {(item.rule_id, item.status) for item in report.results}


def test_pipeline_fail_when_missing_root(monkeypatch):
    monkeypatch.setattr(completeness, "CMP_ENABLED", True)
    report = evaluate_answer("Giải phương trình x^2 = 4", "x = 2")
    assert report.overall_status is Status.FAIL
    assert ("CMP-01", Status.FAIL) in _rule_statuses(report)


def test_pipeline_not_fail_when_complete(monkeypatch):
    monkeypatch.setattr(completeness, "CMP_ENABLED", True)
    report = evaluate_answer("Giải phương trình x^2 = 4", "x = 2, x = -2")
    assert report.overall_status is not Status.FAIL


def test_pipeline_cmp_disabled_by_default(monkeypatch):
    monkeypatch.setattr(completeness, "CMP_ENABLED", False)
    report = evaluate_answer("Giải phương trình x^2 = 4", "x = 2")
    assert ("CMP-01", Status.FAIL) not in _rule_statuses(report)


def test_pipeline_domain_fail():
    report = evaluate_answer("Tính diện tích hình vuông cạnh 5 cm", "-3")
    assert report.overall_status is Status.FAIL


def test_pipeline_garbled_answer_not_failed():
    report = evaluate_answer("Tính giá trị biểu thức", "khong ro")
    assert report.overall_status is not Status.FAIL


def test_pipeline_roots_stage_detects_extraneous_root():
    report = evaluate_answer("x^2 = 4", "x = 2, x = -2", roots=["-2", "2"])
    assert report.overall_status is not Status.FAIL
    report = evaluate_answer(r"\sqrt{x} = x - 2", "x = 1", roots=["1"])
    assert report.overall_status is Status.FAIL


def test_pipeline_budget_exceeded_adds_sbox(monkeypatch):
    def _raise(*_args, **_kwargs):
        raise sandbox.BudgetExceeded("quá thời gian")

    monkeypatch.setattr(sandbox, "run_with_budget", _raise)
    report = evaluate_answer("Giải phương trình x^2 = 4", "x = 2")
    assert ("SBOX-00", Status.UNKNOWN) in _rule_statuses(report)
    assert report.overall_status is not Status.FAIL


def test_pipeline_never_raises(monkeypatch):
    def _boom(*_args, **_kwargs):
        raise ValueError("boom")

    import math_constraints.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, "_run_stage", _boom)
    report = evaluate_answer("Câu hỏi", "1")
    assert report.overall_status is not Status.FAIL


def test_pipeline_latency_after_warmup():
    import time

    sandbox.warmup()
    started = time.perf_counter()
    for _ in range(5):
        evaluate_answer("Tính 2 + 3", "5")
    average_ms = (time.perf_counter() - started) / 5 * 1000
    assert average_ms < 200
