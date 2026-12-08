"""Test orchestration V2 với pipeline giả (không gọi LLM thật)."""

from __future__ import annotations

import pytest

from ai_engine import settings as settings_module
from ai_engine.orchestration.graph import Orchestrator


class FakeRetriever:
    last_retrieval = {"backend": "fake"}

    def retrieve(self, query, top_k=5, min_score=None):
        return []


class GoodPipeline:
    def __init__(self):
        self.retriever = FakeRetriever()
        self.calls = 0

    def answer(self, **kwargs):
        self.calls += 1
        return {
            "answer": (
                "Bước 1: Biến đổi phương trình.\n"
                "Bước 2: Suy ra nghiệm x = 1.\n"
                "\\boxed{1}"
            ),
            "final_answer": "1",
            "provider": "local",
            "model": "qwen3-4b",
            "verification": {
                "status": "verified",
                "method": "sympy_equation",
                "detail": "ok",
                "retried": False,
            },
            "sources": [],
            "used_rag": False,
            "truncated": False,
            "difficulty": "easy",
            "timings": {"total_ms": 12.0},
        }


class BrokenPipeline:
    def __init__(self):
        self.retriever = FakeRetriever()
        self.calls = 0

    def answer(self, **kwargs):
        self.calls += 1
        raise RuntimeError("llama-server connection refused")


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.setenv("V2_CHECKPOINT_ENABLED", "0")
    settings_module.reset_settings_cache()
    yield
    settings_module.reset_settings_cache()


def _solve(pipeline, question="Giải phương trình x + 1 = 2"):
    orchestrator = Orchestrator(pipeline)
    return orchestrator.solve(question, use_rag=True, use_cache=False)


def test_local_success_no_fallback():
    pipeline = GoodPipeline()
    result = _solve(pipeline)
    assert result["execution_status"] == "ok"
    assert result["provider"] == "local"
    assert result["fallback_used"] is False
    assert result["final_answer"] == "1"
    assert result["evaluation"]["status"] == "PASS"
    assert pipeline.calls == 1
    assert "local_solve" in result["orchestration"]["nodes_executed"]


def test_local_error_blocked_in_local_only(monkeypatch):
    monkeypatch.setenv("AI_MODE", "local_only")
    settings_module.reset_settings_cache()
    pipeline = BrokenPipeline()
    result = _solve(pipeline)
    assert pipeline.calls == 1  # không gọi cloud
    assert result["fallback_used"] is False
    assert result["execution_status"] == "fallback_blocked"
    assert result["error"]


def test_local_error_fallback_requires_confirmation(monkeypatch):
    monkeypatch.setenv("AI_MODE", "local_first")
    monkeypatch.setenv("CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR", "1")
    monkeypatch.setenv("CLOUD_FALLBACK_REQUIRE_CONFIRMATION", "1")
    settings_module.reset_settings_cache()
    pipeline = BrokenPipeline()
    result = _solve(pipeline)
    assert pipeline.calls == 1
    assert result["fallback_used"] is False
    assert result["cloud_confirmation_required"] is True
    assert result["execution_status"] == "needs_cloud_confirmation"


def test_math_tool_answer_without_llm_available():
    class EmptyPipeline:
        retriever = FakeRetriever()

        def answer(self, **kwargs):
            raise RuntimeError("model not ready")

    result = _solve(EmptyPipeline(), question="ƯCLN(12, 18) bằng bao nhiêu?")
    # Math tool đã tính được 6 dù LLM lỗi; node verify dùng tool result.
    assert result["final_answer"] == "6"
