"""Test cấu hình AI_MODE của V2."""

from __future__ import annotations

import pytest

from ai_engine import settings as settings_module
from ai_engine.settings import get_settings


def _load(monkeypatch, **env):
    for key, value in env.items():
        monkeypatch.setenv(key, str(value))
    settings_module.reset_settings_cache()
    return get_settings()


def teardown_function():
    settings_module.reset_settings_cache()


def test_default_mode_is_local_first(monkeypatch):
    monkeypatch.delenv("AI_MODE", raising=False)
    settings_module.reset_settings_cache()
    cfg = get_settings()
    assert cfg.ai_mode == "local_first"
    assert cfg.local_only is False
    assert cfg.cloud_allowed is True


def test_local_only_is_absolute(monkeypatch):
    cfg = _load(
        monkeypatch,
        AI_MODE="local_only",
        CLOUD_FALLBACK_ENABLED="1",
    )
    assert cfg.local_only is True
    assert cfg.cloud_allowed is False


def test_cloud_fallback_disabled_mode(monkeypatch):
    cfg = _load(
        monkeypatch,
        AI_MODE="cloud_fallback_disabled",
        CLOUD_FALLBACK_ENABLED="1",
    )
    assert cfg.local_only is False
    assert cfg.cloud_allowed is False


def test_invalid_mode_falls_back_to_local_first(monkeypatch):
    cfg = _load(monkeypatch, AI_MODE="cloud_only")
    assert cfg.ai_mode == "local_first"


def test_default_local_server_is_loopback(monkeypatch):
    cfg = _load(monkeypatch)
    assert cfg.local_host == "127.0.0.1"
    assert cfg.local_server_url.startswith("http://127.0.0.1")


@pytest.mark.parametrize(
    "value,expected",
    [("1", True), ("0", False), ("false", False), ("yes", True), ("", False)],
)
def test_bool_parsing(monkeypatch, value, expected):
    cfg = _load(monkeypatch, CLOUD_FALLBACK_ENABLED=value)
    assert cfg.cloud_fallback_enabled is expected
