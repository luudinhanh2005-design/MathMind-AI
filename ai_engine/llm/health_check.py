"""Health check cho model local (không giả vờ model hoạt động)."""

from __future__ import annotations

import time
from typing import Any

from ai_engine.llm import model_manager
from ai_engine.llm.hardware_manager import detect_hardware
from ai_engine.settings import get_settings


def check(deep: bool = False) -> dict[str, Any]:
    settings = get_settings()
    started = time.perf_counter()
    status = model_manager.status(deep=deep)
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str, required: bool = True) -> None:
        checks.append(
            {"name": name, "ok": bool(ok), "detail": detail, "required": required}
        )

    add(
        "model_file",
        status["model_exists"],
        status["model_file"] or "Thiếu file GGUF",
    )
    add(
        "gguf_format",
        status["model_valid_gguf"],
        "Magic bytes GGUF hợp lệ" if status["model_valid_gguf"] else "Không đọc được GGUF",
    )
    add(
        "llama_server_binary",
        bool(status["server_exe"]),
        status["server_exe"] or "Thiếu llama-server.exe",
    )
    add(
        "local_server",
        status["server_running"],
        f"{settings.local_server_url} "
        + ("đang phản hồi" if status["server_running"] else "không phản hồi"),
    )
    hardware = status["hardware"]
    add(
        "inference_device",
        hardware["selected_device"] != "",
        f"{hardware['selected_device']} — {hardware['reason']}",
        required=False,
    )
    add(
        "cuda_backend",
        hardware["cuda_backend_available"],
        hardware["cuda_backend_detail"],
        required=False,
    )
    if deep and status["server_running"]:
        add(
            "inference_probe",
            bool(status.get("inference_ok")),
            f"{status.get('latency_ms', 0)} ms"
            if status.get("inference_ok")
            else str(status.get("inference_error", "không rõ")),
        )

    required = [item for item in checks if item["required"]]
    ready = bool(required) and all(item["ok"] for item in required)
    return {
        "status": "ok" if ready else "degraded",
        "ready": ready,
        "mode": settings.ai_mode,
        "local_only": settings.local_only,
        "cloud_fallback_enabled": settings.cloud_allowed,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "checks": checks,
        "model": status,
        "hardware": detect_hardware().to_dict(),
    }
