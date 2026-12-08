"""Chuẩn hoá lỗi orchestration thành trạng thái minh bạch."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def classify_local_error(error: Exception) -> str:
    name = type(error).__name__.lower()
    message = str(error).lower()
    if "modelnotready" in name or "localmodel" in name:
        return "local_unavailable"
    if any(token in message for token in ("connection", "refused", "timeout", "urlopen")):
        return "local_server_error"
    if "memory" in message or "cuda" in message or "vram" in message:
        return "local_resource_error"
    return "local_error"


def record_error(state: dict[str, Any], error: Exception, *, stage: str) -> dict[str, Any]:
    logger.warning("orchestration stage=%s error=%s", stage, type(error).__name__)
    kind = classify_local_error(error) if stage.startswith("local") else "error"
    return {
        "error": f"{type(error).__name__}: {error}",
        "execution_status": kind if stage.startswith("local") else "error",
        "local_error": str(error) if stage.startswith("local") else "",
        "local_error_kind": kind if stage.startswith("local") else "",
    }
