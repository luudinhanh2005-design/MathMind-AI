import pytest

import router
from cache import ResponseCache
from llm_client import ChatResult, ProviderError


def _chat_result(text: str, provider: str = "groq", finish_reason: str = "stop"):
    return ChatResult(
        text=text,
        provider=provider,
        model="m",
        finish_reason=finish_reason,
    )


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(router, "_default_cache", ResponseCache(tmp_path))
    monkeypatch.setattr(router, "is_configured", lambda provider: True)
    monkeypatch.setattr(router.quota, "is_available", lambda provider: True)
    monkeypatch.setattr(router.quota, "increment", lambda provider, amount=1: 1)
    monkeypatch.setattr(router.quota, "mark_exhausted", lambda provider: None)


def test_provider_order_dedupe():
    assert router.provider_order(["groq", "qwen", "groq"]) == ["groq", "qwen"]


def test_provider_order_auto_prefers_groq(monkeypatch):
    monkeypatch.setattr(router, "LLM_PROVIDER", "auto")
    monkeypatch.setattr(router, "AUTO_PROVIDER_ORDER", ["groq", "gemini", "openrouter"])
    monkeypatch.setattr(router, "LLM_FALLBACKS", ["qwen", "ollama"])
    assert router.provider_order() == ["groq", "gemini", "openrouter", "qwen", "ollama"]


def test_provider_order_auto_skips_unsupported(monkeypatch):
    monkeypatch.setattr(router, "LLM_PROVIDER", "auto")
    monkeypatch.setattr(router, "AUTO_PROVIDER_ORDER", ["bogus", "qwen"])
    monkeypatch.setattr(router, "LLM_FALLBACKS", ["ollama"])
    assert router.provider_order() == ["qwen", "ollama"]


def test_provider_status_reports_configuration(monkeypatch):
    monkeypatch.setattr(router, "LLM_PROVIDER", "groq")
    monkeypatch.setattr(router, "LLM_FALLBACKS", ["ollama"])
    monkeypatch.setattr(router, "is_configured", lambda provider: provider == "groq")
    monkeypatch.setattr(
        router,
        "resolve_model",
        lambda provider, override=None: f"model-{provider}",
    )
    monkeypatch.setattr(router.quota, "remaining", lambda provider: 7)
    monkeypatch.setattr(router.quota, "limit_for", lambda provider: 900)

    status = router.provider_status()

    assert [item["provider"] for item in status] == ["groq", "ollama"]
    assert status[0]["configured"] is True
    assert status[0]["model"] == "model-groq"
    assert status[0]["remaining"] == 7
    assert status[1]["configured"] is False


def test_fallback_to_next_provider(isolated, monkeypatch):
    def fake_chat(provider, messages, **kwargs):
        if provider == "groq":
            raise ProviderError("groq", "auth", "bad key")
        return _chat_result("x = 2", provider=provider)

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


def test_truncated_output_retries_with_more_tokens(isolated, monkeypatch):
    calls = []

    def fake_chat(provider, messages, **kwargs):
        calls.append(kwargs.get("max_tokens"))
        if len(calls) == 1:
            return _chat_result("bị cắt", finish_reason="length")
        return _chat_result("đầy đủ")

    monkeypatch.setattr(router, "chat", fake_chat)
    result = router.generate(
        [{"role": "user", "content": "q"}],
        providers=["groq"],
        max_tokens=1000,
        use_cache=False,
    )

    assert calls == [1000, 2000]
    assert result.text == "đầy đủ"
    assert result.truncated is False


def test_still_truncated_after_retries_is_flagged(isolated, monkeypatch):
    def fake_chat(provider, messages, **kwargs):
        return _chat_result("vẫn cắt", finish_reason="length")

    monkeypatch.setattr(router, "chat", fake_chat)
    result = router.generate(
        [{"role": "user", "content": "q"}],
        providers=["groq"],
        max_tokens=1000,
        use_cache=False,
    )
    assert result.truncated is True
    assert result.attempts[-1]["status"] == "truncated"


def test_cache_short_circuits(isolated, monkeypatch):
    calls = []

    def fake_chat(provider, messages, **kwargs):
        calls.append(provider)
        return _chat_result("kết quả", provider=provider)

    monkeypatch.setattr(router, "chat", fake_chat)
    messages = [{"role": "user", "content": "cùng câu hỏi"}]

    first = router.generate(messages, providers=["groq"])
    second = router.generate(messages, providers=["groq"])

    assert first.cached is False
    assert second.cached is True
    assert second.text == "kết quả"
    assert calls == ["groq"]
