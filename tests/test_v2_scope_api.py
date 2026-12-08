"""Test engine chặn câu ngoài phạm vi *trước* khi gọi pipeline/LLM."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core import engine  # noqa: E402
from app.schemas.math import SolveResponse  # noqa: E402


def _fail_pipeline(*_args, **_kwargs):
    raise AssertionError("Pipeline/LLM không được gọi cho câu ngoài phạm vi")


class _FakeResult:
    def to_dict(self) -> dict:
        return {
            "question": "q",
            "answer": "Lời giải giả",
            "final_answer": "1",
            "provider": "fake",
            "model": "fake-model",
        }


class _FakePipeline:
    def __init__(self) -> None:
        self.calls = 0

    def answer(self, *_args, **_kwargs):
        self.calls += 1
        return _FakeResult()


def test_solve_math_blocks_non_math_without_pipeline(monkeypatch):
    monkeypatch.setattr(engine, "get_pipeline", _fail_pipeline)
    monkeypatch.setattr(engine, "acquire_solve_slot", _fail_pipeline)

    result = engine.solve_math(
        question="Viết bài thơ về mùa thu",
        enforce_scope=True,
    )

    assert result["provider"] == "scope_guard"
    assert result["execution_status"] == "out_of_scope"
    assert result["verification"] is None
    assert result["fallback_used"] is False
    assert result["scope"]["intent"] == "non_math"


def test_solve_math_blocks_missing_context_without_pipeline(monkeypatch):
    monkeypatch.setattr(engine, "get_pipeline", _fail_pipeline)
    monkeypatch.setattr(engine, "acquire_solve_slot", _fail_pipeline)

    result = engine.solve_math(
        question="Kiểm tra lời giải của tôi",
        enforce_scope=True,
    )

    assert result["provider"] == "scope_guard"
    assert result["execution_status"] == "needs_clarification"
    assert result["scope"]["intent"] == "needs_clarification"
    assert "đề" in result["answer"].lower()


def test_blocked_payload_matches_response_schema(monkeypatch):
    monkeypatch.setattr(engine, "get_pipeline", _fail_pipeline)
    monkeypatch.setattr(engine, "acquire_solve_slot", _fail_pipeline)

    payload = engine.solve_math(question="Viết bài thơ về mùa thu")
    model = SolveResponse(**payload)

    assert model.provider == "scope_guard"
    assert model.execution_status == "out_of_scope"
    assert model.scope["intent"] == "non_math"
    assert model.verification is None


def test_http_solve_endpoint_returns_scope_payload(monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setattr(engine, "get_pipeline", _fail_pipeline)
    monkeypatch.setattr(engine, "acquire_solve_slot", _fail_pipeline)

    with TestClient(app) as client:
        response = client.post(
            "/api/math/solve",
            json={"question": "Viết bài thơ về mùa thu"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "scope_guard"
    assert body["scope"]["intent"] == "non_math"
    assert body["verification"] is None
    assert body["fallback_used"] is False


def test_solve_math_stream_blocks_without_pipeline(monkeypatch):
    monkeypatch.setattr(engine, "get_pipeline", _fail_pipeline)

    events = list(
        engine.solve_math_stream(
            question="Thời tiết Hà Nội hôm nay?",
            enforce_scope=True,
        )
    )

    stages = [event.get("stage") for event in events if event["type"] == "stage"]
    assert "guardrail" in stages
    assert "generate" not in stages
    assert any(event["type"] == "delta" for event in events)

    done = events[-1]
    assert done["type"] == "done"
    assert done["provider"] == "scope_guard"
    assert done["verification"] is None
    assert done["scope"]["intent"] == "non_math"


def test_math_question_still_reaches_pipeline(monkeypatch):
    pipeline = _FakePipeline()
    monkeypatch.setattr(engine, "get_pipeline", lambda: pipeline)
    monkeypatch.setattr(engine, "_v2_enabled", lambda: False)

    result = engine.solve_math(
        question="Giải phương trình x + 1 = 2",
        enforce_scope=True,
    )

    assert pipeline.calls == 1
    assert result["provider"] == "fake"


def test_enforce_scope_false_allows_pipeline_for_internal_tools(monkeypatch):
    """Benchmark/script nội bộ có thể tắt guard khi muốn đo riêng năng lực giải."""
    pipeline = _FakePipeline()
    monkeypatch.setattr(engine, "get_pipeline", lambda: pipeline)
    monkeypatch.setattr(engine, "_v2_enabled", lambda: False)

    result = engine.solve_math(
        question="Viết bài thơ về mùa thu",
        enforce_scope=False,
    )

    assert pipeline.calls == 1
    assert result["provider"] == "fake"
