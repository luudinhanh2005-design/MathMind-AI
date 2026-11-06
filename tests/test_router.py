import pytest

import router
from cache import ResponseCache
from llm_client import ChatResult, ProviderError


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(router, "_default_cache", ResponseCache(tmp_path))
    monkeypatch.setattr(router, "is_configured", lambda provider: True)
    monkeypatch.setattr(router.quota, "is_available", lambda provider: True)
    monkeypatch.setattr(router.quota, "increment", lambda provider, amount=1: 1)
    monkeypatch.setattr(router.quota, "mark_exhausted", lambda provider: None)


def test_provider_order_dedupe():
    assert router.provider_order(["groq", "qwen", "groq"]) == ["groq", "qwen"]


def test_fallback_to_next_provider(isolated, monkeypatch):
    def fake_chat(provider, messages, **kwargs):
        if provider == "groq":
            raise ProviderError("groq", "auth", "bad key")
        return ChatResult(text="x = 2", provider=provider, model="m")

    monkeypatch.setattr(router, "chat", fake_chat)
    result = router.generate(
        [{"role": "user", "content": "q"}],
        providers=["groq", "qwen"],
        use_cache=False,
    )
    assert result.provider == "qwen"
    assert result.text == "x = 2"
    assert result.attempts[0]["status"] == "failed"
    assert result.attempts[1]["status"] == "ok"


def test_rate_limit_marks_exhausted(isolated, monkeypatch):
    marked = []

    def fake_chat(provider, messages, **kwargs):
        raise ProviderError(provider, "rate_limit", "daily limit reached (TPD)")

    monkeypatch.setattr(router, "chat", fake_chat)
    monkeypatch.setattr(router.quota, "mark_exhausted", marked.append)

    with pytest.raises(router.AllProvidersFailed):
        router.generate(
            [{"role": "user", "content": "q"}],
            providers=["groq"],
            use_cache=False,
        )
    assert marked == ["groq"]


def test_per_minute_rate_limit_is_not_daily_exhaustion(isolated, monkeypatch):
    marked = []
    counted = []

    def fake_chat(provider, messages, **kwargs):
        raise ProviderError(provider, "rate_limit", "requests per minute (RPM)")

    monkeypatch.setattr(router, "chat", fake_chat)
    monkeypatch.setattr(router.quota, "mark_exhausted", marked.append)
    monkeypatch.setattr(router.quota, "increment", lambda provider, amount=1: counted.append(provider))

    with pytest.raises(router.AllProvidersFailed):
        router.generate(
            [{"role": "user", "content": "q"}],
            providers=["groq"],
            use_cache=False,
        )
    assert marked == []
    assert counted == ["groq"]


def test_cache_short_circuits(isolated, monkeypatch):
    calls = []

    def fake_chat(provider, messages, **kwargs):
        calls.append(provider)
        return ChatResult(text="kết quả", provider=provider, model="m")

    monkeypatch.setattr(router, "chat", fake_chat)
    messages = [{"role": "user", "content": "cùng câu hỏi"}]

    first = router.generate(messages, providers=["groq"])
    second = router.generate(messages, providers=["groq"])

    assert first.cached is False
    assert second.cached is True
    assert second.text == "kết quả"
    assert calls == ["groq"]
