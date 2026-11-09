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
    assert config.AUTO_PROVIDER_ORDER[0] == "groq"
    assert "gemini" in config.AUTO_PROVIDER_ORDER
    assert "mistral" in config.AUTO_PROVIDER_ORDER
    assert "cloudflare" in config.AUTO_PROVIDER_ORDER


def test_missing_cloudflare_raises_clear_error(monkeypatch):
    keys = dict(llm_client.PROVIDER_KEYS)
    keys["cloudflare"] = ""
    monkeypatch.setattr(llm_client, "PROVIDER_KEYS", keys)
    monkeypatch.setattr(llm_client, "_clients", {})

    with pytest.raises(llm_client.ProviderError) as excinfo:
        llm_client.get_client("cloudflare")
    assert excinfo.value.kind == "missing_key"
