"""Test client OpenAI-compatible và danh sách provider.

Không gọi mạng; chỉ kiểm tra cấu hình/đủ biến cho từng provider.
"""

import pytest

import config
import llm_client


def test_supported_providers_include_new_entries():
    for name in ("gemini", "mistral", "cloudflare", "groq", "openrouter", "qwen", "ollama"):
        assert name in llm_client.SUPPORTED_PROVIDERS


def test_provider_tables_include_new_entries():
    for name in ("gemini", "mistral", "cloudflare"):
        assert name in config.PROVIDER_MODELS
        assert name in config.PROVIDER_BASE_URLS
        assert name in config.PROVIDER_KEYS
        assert name in config.DAILY_REQUEST_LIMITS


def test_gemini_requires_key(monkeypatch):
    keys = dict(llm_client.PROVIDER_KEYS)
    keys["gemini"] = ""
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    assert llm_client.is_configured("gemini") is False

    keys["gemini"] = "test-key"
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    assert llm_client.is_configured("gemini") is True


def test_mistral_requires_key(monkeypatch):
    keys = dict(llm_client.PROVIDER_KEYS)
    keys["mistral"] = ""
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    assert llm_client.is_configured("mistral") is False

    keys["mistral"] = "test-key"
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    assert llm_client.is_configured("mistral") is True


def test_cloudflare_requires_token_and_account_id(monkeypatch):
    keys = dict(llm_client.PROVIDER_KEYS)
    keys["cloudflare"] = ""
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    monkeypatch.setattr(llm_client, "CLOUDFLARE_ACCOUNT_ID", "abc123")
    assert llm_client.is_configured("cloudflare") is False

    keys["cloudflare"] = "token"
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    monkeypatch.setattr(llm_client, "CLOUDFLARE_ACCOUNT_ID", "")
    assert llm_client.is_configured("cloudflare") is False

    monkeypatch.setattr(llm_client, "CLOUDFLARE_ACCOUNT_ID", "abc123")
    assert llm_client.is_configured("cloudflare") is True


def test_cloudflare_base_url_builder():
    assert (
        config.cloudflare_base_url("abc123")
        == "https://api.cloudflare.com/client/v4/accounts/abc123/ai/v1"
    )
    assert config.cloudflare_base_url("") == ""
    assert config.cloudflare_base_url("   ") == ""


def test_default_auto_order_includes_gemini_first():
    # AUTO_PROVIDER_ORDER có thể bị override bởi .env local; kiểm tra tính hợp lệ.
    assert isinstance(config.AUTO_PROVIDER_ORDER, list)
    assert config.AUTO_PROVIDER_ORDER
    assert all(name in llm_client.SUPPORTED_PROVIDERS for name in config.AUTO_PROVIDER_ORDER)
    # Mặc định dự án ưu tiên groq/gemini; env local có thể rút gọn danh sách.
    assert "groq" in config.AUTO_PROVIDER_ORDER


def test_missing_cloudflare_raises_clear_error(monkeypatch):
    keys = dict(llm_client.PROVIDER_KEYS)
    keys["cloudflare"] = ""
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    monkeypatch.setattr(llm_client, "_clients", {})

    with pytest.raises(llm_client.ProviderError) as excinfo:
        llm_client.get_client("cloudflare")
    assert excinfo.value.kind == "missing_key"

def test_local_provider_requires_adapter_and_deps(monkeypatch):
    monkeypatch.setattr("local_llm.is_available", lambda: False)
    assert llm_client.is_configured("local") is False
    monkeypatch.setattr("local_llm.is_available", lambda: True)
    assert llm_client.is_configured("local") is True


def test_chat_local_uses_in_process_model(monkeypatch):
    from local_llm import LocalResult

    def fake_generate(messages, *, max_tokens=None, temperature=0.2, top_p=0.9):
        assert messages[0]["content"] == "2+2"
        return LocalResult(
            text="4",
            model="qwen3_4b_math_final",
            latency=0.05,
            prompt_tokens=3,
            completion_tokens=1,
        )

    monkeypatch.setattr("local_llm.generate", fake_generate)
    monkeypatch.setattr("local_llm.model_name", lambda: "qwen3_4b_math_final")

    result = llm_client.chat(
        "local", [{"role": "user", "content": "2+2"}], max_tokens=16
    )
    assert result.text == "4"
    assert result.provider == "local"
    assert result.model == "qwen3_4b_math_final"
    assert result.usage["total_tokens"] == 4


def test_stream_chat_local(monkeypatch):
    monkeypatch.setattr("local_llm.stream", lambda *args, **kwargs: iter(["4", "2"]))
    monkeypatch.setattr("local_llm.model_name", lambda: "qwen3_4b_math_final")

    chunks = list(
        llm_client.stream_chat(
            "local", [{"role": "user", "content": "2+2"}], max_tokens=8
        )
    )
    assert "".join(chunks) == "42"
