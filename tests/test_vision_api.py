"""Test API /api/vision/extract: chặn ảnh quá lớn / rỗng, trả kết quả OCR."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api import vision as vision_api  # noqa: E402


def _upload(content: bytes, content_type: str = "image/jpeg"):
    return SimpleNamespace(content_type=content_type, file=io.BytesIO(content))


def test_extract_rejects_oversized_image(monkeypatch):
    monkeypatch.setattr(vision_api, "MAX_IMAGE_BYTES", 10)
    with pytest.raises(HTTPException) as exc_info:
        vision_api.extract_vision(_upload(b"x" * 20), mode="auto")
    assert exc_info.value.status_code == 413


def test_extract_rejects_empty_image():
    with pytest.raises(HTTPException) as exc_info:
        vision_api.extract_vision(_upload(b""), mode="auto")
    assert exc_info.value.status_code == 400


def test_extract_rejects_unsupported_type():
    with pytest.raises(HTTPException) as exc_info:
        vision_api.extract_vision(_upload(b"abc", "image/gif"), mode="auto")
    assert exc_info.value.status_code == 400


def test_extract_returns_text_from_provider(monkeypatch):
    import vision as vision_module

    captured: dict = {}

    def fake_extract(path, hint="", providers=None):
        captured["providers"] = providers
        return {
            "text": "Giải phương trình x^2 - 5x + 6 = 0",
            "provider": "fake",
            "model": "fake-model",
            "warning": "kiểm tra lại dấu",
        }

    monkeypatch.setattr(vision_module, "extract_problem_from_image", fake_extract)
    result = vision_api.extract_vision(_upload(b"fake-image"), mode="printed")

    assert result["text"].startswith("Giải phương trình")
    assert result["provider"] == "fake"
    assert result["warning"] == "kiểm tra lại dấu"
    assert captured["providers"] == ["easyocr", "pix2text", "gemini"]
