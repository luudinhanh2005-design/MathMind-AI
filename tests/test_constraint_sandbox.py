"""Test Pha 4.1: sandbox worker, timeout và complexity gate."""

from __future__ import annotations

import time

import pytest

from math_constraints import sandbox


@pytest.fixture(scope="module", autouse=True)
def _warm_sandbox():
    sandbox.warmup()
    yield
    sandbox.shutdown()


def test_ping_worker():
    assert sandbox.run_with_budget("ping", {}) == "pong"


def test_solveset_worker():
    result = sandbox.run_with_budget(
        "solveset", {"expr": "x^2 - 4", "var": "x"}
    )
    assert result is not None
    assert "2" in result and "-2" in result


def test_cache_returns_same_result_quickly():
    payload = {"expr": "x^2 - 9", "var": "x"}
    first = sandbox.run_with_budget("solveset", payload)
    started = time.perf_counter()
    second = sandbox.run_with_budget("solveset", payload)
    elapsed = time.perf_counter() - started
    assert first == second
    assert elapsed < 0.1


def test_timeout_raises_budget_exceeded():
    started = time.perf_counter()
    with pytest.raises(sandbox.BudgetExceeded):
        sandbox.run_with_budget("sleep", {"seconds": 2.0}, timeout=0.3)
    assert time.perf_counter() - started < 1.5
    # Worker được khởi động lại và vẫn dùng được.
    assert sandbox.run_with_budget("ping", {}) == "pong"


def test_complexity_gate_rejects_huge_expression():
    expression = " + ".join(f"x**{index}" for index in range(2, 150))
    started = time.perf_counter()
    with pytest.raises(sandbox.BudgetExceeded):
        sandbox.run_with_budget("solveset", {"expr": expression, "var": "x"})
    assert time.perf_counter() - started < 1.0


def test_complexity_gate_rejects_long_payload():
    with pytest.raises(sandbox.BudgetExceeded):
        sandbox.run_with_budget("answer", {"question": "x" * 10000, "answer": "1"})


def test_unknown_kind_raises_sandbox_error():
    with pytest.raises(sandbox.SandboxError):
        sandbox.run_with_budget("khong-ton-tai", {})
