"""Test API web (mock pipeline, không gọi LLM thật)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import web.history as history
import web.server as server
from web.service import Service


class FakeRAGAnswer:
    def __init__(self, question: str, used_rag: bool = True):
        self.question = question
        self.used_rag = used_rag

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": "Lời giải giả. Đáp án \\boxed{1}",
            "final_answer": "1",
            "provider": "fake",
            "model": "fake-model",
            "cached": False,
            "used_rag": self.used_rag,
            "truncated": False,
            "sources": [],
            "verification": {"status": "verified", "method": "sympy_equation",
                             "detail": "ok", "retried": False},
            "figure": None,
            "explanation": "",
            "difficulty": "easy",
            "latency": 0.1,
            "top_k": 8,
            "reasoning_effort": "",
            "usage": {},
            "attempts": [],
        }


class FakePipeline:
    def answer(self, question, top_k=8, min_score=None, use_rag=True,
               providers=None, model=None, temperature=None, max_tokens=None,
               reasoning_effort=None, source="web", mode="solve"):
        return FakeRAGAnswer(question, used_rag=use_rag)

    def answer_stream(self, question, top_k=8, min_score=None, use_rag=True,
                      providers=None, model=None, temperature=None,
                      max_tokens=None, reasoning_effort=None, source="web",
                      mode="solve"):
        yield {"type": "stage", "stage": "classify",
               "difficulty": "easy", "top_k": top_k}
        yield {"type": "sources",
               "sources": [{"id": 1, "problem": "Giải x + 1 = 2",
                             "solution_excerpt": "x = 1",
                             "score": 0.9, "cosine_score": 0.8,
                             "labels": ["eq"], "subject": "algebra",
                             "type": "equation", "level": "Level 1",
                             "has_diagram": False}],
               "used_rag": True}
        yield {"type": "stage", "stage": "generate",
               "provider": "fake", "model": "fake-model", "latency": 0.5}
        yield {"type": "delta", "text": "Lời giải. "}
        yield {"type": "delta", "text": "Đáp án \\boxed{1}"}
        yield {"type": "verification",
               "verification": {"status": "verified",
                                "method": "sympy_equation",
                                "detail": "ok", "retried": False}}
        yield {"type": "done", "answer": "Lời giải. Đáp án \\boxed{1}",
               "final_answer": "1", "provider": "fake",
               "model": "fake-model", "latency": 0.6,
               "difficulty": "easy", "used_rag": True,
               "attempts": [],
               "verification": {"status": "verified",
                                "method": "sympy_equation",
                                "detail": "ok", "retried": False}}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(history, "HISTORY_DB", tmp_path / "history.db")
    monkeypatch.setattr(Service, "start", lambda self: None)
    fake = FakePipeline()
    monkeypatch.setattr(server.service, "pipeline", fake)
    monkeypatch.setattr(server.service, "status", "ready")
    monkeypatch.setattr(server.service, "error", None)
    monkeypatch.setattr(
        server.router,
        "provider_status",
        lambda: [
            {"provider": "fake", "model": "fake-model", "configured": True,
             "remaining": 10, "limit": 100},
        ],
    )
    monkeypatch.setattr(
        server.quota,
        "snapshot",
        lambda: {"date": "2026-11-09", "providers": {}},
    )
    with TestClient(server.app) as test_client:
        yield test_client


def test_health_ready(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["pipeline_ready"] is True


def test_config_endpoint(client):
    response = client.get("/api/config")
    assert response.status_code == 200
    payload = response.json()
    assert "provider" in payload and "top_k" in payload


def test_providers_endpoint(client):
    response = client.get("/api/providers")
    assert response.status_code == 200
    payload = response.json()
    assert payload["providers"][0]["provider"] == "fake"


def test_ask_returns_fake_answer(client):
    response = client.post("/api/ask", json={"question": "Giải x + 1 = 2"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "fake"
    assert payload["final_answer"] == "1"


def test_ask_rejects_empty_question(client):
    response = client.post("/api/ask", json={"question": ""})
    assert response.status_code == 422


def test_ask_stream_sse_events_and_history(client):
    with client.stream(
        "POST", "/api/ask/stream", json={"question": "Giải x + 1 = 2"}
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert '"type": "delta"' in body
    assert '"type": "done"' in body
    assert '"type": "verification"' in body

    history_response = client.get("/api/history")
    assert history_response.status_code == 200
    items = history_response.json()["items"]
    assert len(items) == 1
    assert items[0]["question"] == "Giải x + 1 = 2"
    assert items[0]["final_answer"] == "1"
    assert items[0]["verification_status"] == "verified"

    history_id = int(items[0]["id"])
    detail = client.get(f"/api/history/{history_id}")
    assert detail.status_code == 200
    assert detail.json()["sources"][0]["id"] == 1

    delete = client.delete(f"/api/history/{history_id}")
    assert delete.json()["deleted"] is True
    assert client.get("/api/history").json()["items"] == []


def test_settings_roundtrip(client):
    response = client.post(
        "/api/settings",
        json={"settings": {"theme": "dark", "top_k": "4", "nonsense": "x"}},
    )
    assert response.status_code == 200
    settings = response.json()["settings"]
    assert settings["theme"] == "dark"
    assert settings["top_k"] == "4"
    assert "nonsense" not in settings

    response = client.get("/api/settings")
    assert response.json()["settings"]["theme"] == "dark"
