"""Test quyết định cloud fallback có điều kiện."""

from __future__ import annotations

import pytest

from ai_engine import settings as settings_module
from ai_engine.llm import cloud_fallback


@pytest.fixture(autouse=True)
def configured_providers(monkeypatch):
    monkeypatch.setattr(cloud_fallback, "_configured_cloud", lambda: ["groq"])
    monkeypatch.setattr(
        cloud_fallback, "_provider_models", lambda providers: {"groq": "llama-3.3-70b"}
    )
    settings_module.reset_settings_cache()
    yield
    settings_module.reset_settings_cache()


def _settings(monkeypatch, **env):
    for key, value in env.items():
        monkeypatch.setenv(key, str(value))
    settings_module.reset_settings_cache()
    return settings_module.get_settings()


def test_local_only_never_calls_cloud(monkeypatch):
    cfg = _settings(monkeypatch, AI_MODE="local_only")
    decision = cloud_fallback.decide(
        reason="verification_failed", local_attempts=2, settings=cfg
    )
    assert decision.allowed is False
    assert decision.reason == "local_only"
    assert decision.providers == []


def test_requires_local_attempt_first(monkeypatch):
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="0",
    )
    decision = cloud_fallback.decide(
        reason="low_confidence", local_attempts=0, settings=cfg
    )
    assert decision.allowed is False
    assert decision.reason == "local_not_tried"


def test_local_server_error_does_not_fallback_by_default(monkeypatch):
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="0",
        CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR="0",
    )
    decision = cloud_fallback.decide(
        reason="local_server_error",
        local_attempts=1,
        local_server_error=True,
        settings=cfg,
    )
    assert decision.allowed is False
    assert decision.reason == "local_server_error"


def test_confirmation_required(monkeypatch):
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="1",
    )
    decision = cloud_fallback.decide(
        reason="verification_failed", local_attempts=1, settings=cfg
    )
    assert decision.allowed is False
    assert decision.requires_confirmation is True
    assert decision.providers == ["groq"]


def test_allowed_after_confirmation(monkeypatch):
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="1",
    )
    decision = cloud_fallback.decide(
        reason="verification_failed",
        local_attempts=1,
        user_confirmed=True,
        settings=cfg,
    )
    assert decision.allowed is True
    assert decision.reason == "verification_failed"


def test_verification_policy_can_block(monkeypatch):
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="0",
        CLOUD_FALLBACK_ON_VERIFICATION_FAILURE="0",
    )
    decision = cloud_fallback.decide(
        reason="verification_failed", local_attempts=1, settings=cfg
    )
    assert decision.allowed is False
    assert decision.reason == "policy_verification"


def test_no_provider_configured(monkeypatch):
    monkeypatch.setattr(cloud_fallback, "_configured_cloud", lambda: [])
    cfg = _settings(
        monkeypatch,
        AI_MODE="local_first",
        CLOUD_FALLBACK_ENABLED="1",
        CLOUD_FALLBACK_REQUIRE_CONFIRMATION="0",
    )
    decision = cloud_fallback.decide(
        reason="low_confidence", local_attempts=1, settings=cfg
    )
    assert decision.allowed is False
    assert decision.reason == "no_provider"
