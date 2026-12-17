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
    monkeypatch.setenv("AI_MODE", "local_first")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_FALLBACKS", "gemini,local")
    settings_module.reset_settings_cache()
    try:
        from ai_engine.orchestration.graph import build_graph

        build_graph.cache_clear()
    except Exception:
        pass
    yield
    settings_module.reset_settings_cache()
    try:
        from ai_engine.orchestration.graph import build_graph

        build_graph.cache_clear()
    except Exception:
        pass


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


class CloudPipeline:
    def __init__(self, *, fail: bool = False):
        self.retriever = FakeRetriever()
        self.calls: list[dict] = []
        self.fail = fail

    def answer(self, **kwargs):
        self.calls.append(dict(kwargs))
        providers = kwargs.get("providers") or []
        if providers == ["local"]:
            return {
                "answer": "Bước 1: Phân tích.\nBước 2: Kết luận.\n\\boxed{2}",
                "final_answer": "2",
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
                "timings": {"total_ms": 10.0},
            }
        if self.fail:
            raise RuntimeError("cloud timeout")
        provider = providers[0] if providers else "groq"
        return {
            "answer": "Bước 1: Phân tích bài toán.\nBước 2: Kết luận.\n\\boxed{3}",
            "final_answer": "3",
            "provider": provider,
            "model": "openai/gpt-oss-120b",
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
            "timings": {"total_ms": 10.0},
        }


def test_cloud_first_uses_cloud_before_local(monkeypatch):
    monkeypatch.setenv("AI_MODE", "cloud_first")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_FALLBACKS", "gemini,local")
    settings_module.reset_settings_cache()
    import router as router_module

    monkeypatch.setattr(router_module, "provider_order", lambda providers=None: ["groq", "gemini", "local"])
    pipeline = CloudPipeline()
    result = Orchestrator(pipeline, ai_mode="cloud_first").solve(
        "Hãy giải thích vì sao tổng ba góc trong tam giác bằng 180 độ.",
        use_rag=True,
        use_cache=False,
    )
    assert result["execution_status"] == "ok"
    assert result["provider"] == "groq"
    assert result["fallback_used"] is False
    assert result["final_answer"] == "3"
    assert len(pipeline.calls) == 1
    assert pipeline.calls[0]["providers"] == ["groq", "gemini"]
    assert pipeline.calls[0]["model"] is None


def test_cloud_first_falls_back_to_local_on_api_error(monkeypatch):
    monkeypatch.setenv("AI_MODE", "cloud_first")
    monkeypatch.setenv("CLOUD_FALLBACK_REQUIRE_CONFIRMATION", "0")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_FALLBACKS", "gemini,local")
    settings_module.reset_settings_cache()
    import router as router_module

    monkeypatch.setattr(router_module, "provider_order", lambda providers=None: ["groq", "gemini", "local"])
    pipeline = CloudPipeline(fail=True)
    result = Orchestrator(pipeline, ai_mode="cloud_first").solve(
        "Hãy giải thích vì sao tổng ba góc trong tam giác bằng 180 độ.",
        use_rag=True,
        use_cache=False,
    )
    assert result["provider"] == "local"
    assert result["final_answer"] == "2"
    assert result["fallback_used"] is True
    assert len(pipeline.calls) == 2
    assert pipeline.calls[0]["providers"] == ["groq", "gemini"]
    assert pipeline.calls[0]["model"] is None
    assert pipeline.calls[1]["providers"] == ["local"]


def test_cloud_first_skips_cloud_when_math_tool_certain(monkeypatch):
    monkeypatch.setenv("AI_MODE", "cloud_first")
    settings_module.reset_settings_cache()

    class EmptyPipeline:
        retriever = FakeRetriever()

        def answer(self, **kwargs):
            raise RuntimeError("should not be called")

    result = Orchestrator(EmptyPipeline(), ai_mode="cloud_first").solve(
        "ƯCLN(12, 18) bằng bao nhiêu?", use_rag=True, use_cache=False
    )
    assert result["final_answer"] == "6"
    assert result["fallback_used"] is False
