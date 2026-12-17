"""Test API V2: route đã đăng ký và endpoint metadata không lộ secret."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api import ai as ai_api  # noqa: E402
from app.main import app  # noqa: E402


def test_ai_routes_registered():
    paths = {route.path for route in app.routes}
    expected = {
        "/api/ai/health",
        "/api/ai/model/status",
        "/api/ai/model/start",
        "/api/ai/model/stop",
        "/api/ai/hardware",
        "/api/ai/settings",
        "/api/ai/providers",
        "/api/ai/rag/status",
        "/api/ai/solve",
        "/api/ai/feedback",
    }
    assert expected.issubset(paths)


def test_ai_settings_has_no_secret():
    payload = ai_api.ai_settings()
    assert payload["ai_mode"] in {
        "local_first",
        "local_only",
        "cloud_fallback_disabled",
        "cloud_first",
    }
    serialized = str(payload).lower()
    for marker in ("api_key", "secret", "bearer", "password"):
        assert marker not in serialized


def test_hardware_endpoint_reports_device():
    payload = ai_api.hardware()
    assert payload["selected_device"] in {"gpu", "gpu_partial", "cpu"}
    assert "cuda_backend_available" in payload


def test_providers_endpoint_hides_keys():
    payload = ai_api.providers()
    assert payload["local"]["role"] in {"primary", "fallback"}
    for item in payload["cloud"]:
        assert set(item) == {"provider", "configured", "model"}
