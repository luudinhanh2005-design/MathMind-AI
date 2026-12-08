"""Quản lý vòng đời model local Qwen3-4B (GGUF).

Phân biệt rõ:
- base model        : Qwen3-4B gốc
- LoRA adapter      : adapter huấn luyện (chưa dùng trực tiếp nếu model đã merge)
- merged model      : base + LoRA đã merge
- GGUF quantized    : file inference thực tế cho llama.cpp

Module chỉ khởi động llama-server; không tải model khác, không ghi đè model.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ai_engine.llm.hardware_manager import (
    HardwareProfile,
    detect_hardware,
)
from ai_engine.settings import BASE_DIR, Settings, get_settings

logger = logging.getLogger(__name__)

_LOCK = threading.Lock()
_PROC: subprocess.Popen | None = None
_STARTED_BY_US = False
_LAST_ERROR = ""
_STARTED_AT = 0.0
_ACTIVE_HARDWARE: HardwareProfile | None = None


class ModelNotReadyError(RuntimeError):
    """Không có model/runtime hợp lệ để suy luận local."""


@dataclass
class ModelInventory:
    base_models: list[str] = field(default_factory=list)
    lora_adapters: list[str] = field(default_factory=list)
    merged_models: list[str] = field(default_factory=list)
    gguf_models: list[str] = field(default_factory=list)
    selected_gguf: str = ""
    selected_kind: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "base_models": self.base_models,
            "lora_adapters": self.lora_adapters,
            "merged_models": self.merged_models,
            "gguf_models": self.gguf_models,
            "selected_gguf": self.selected_gguf,
            "selected_kind": self.selected_kind,
        }


def _models_dir() -> Path:
    return BASE_DIR / "models"


def _resolve_gguf(settings: Settings) -> Path | None:
    raw = settings.local_gguf_model
    if raw:
        candidate = Path(raw)
        if candidate.is_dir():
            files = sorted(
                item
                for item in candidate.glob("*.gguf")
                if ".lora." not in item.name.lower()
            )
            return files[0] if files else None
        return candidate if candidate.is_file() else None
    try:
        import local_llm

        return local_llm.gguf_model_path()
    except Exception:  # noqa: BLE001
        pass
    root = _models_dir()
    if not root.is_dir():
        return None
    files = [
        item for item in root.rglob("*.gguf") if ".lora." not in item.name.lower()
    ]
    merged = [item for item in files if "merged" in item.name.lower()]
    return sorted(merged or files, key=lambda item: item.name.lower())[0] if files else None


def _server_exe(settings: Settings) -> Path | None:
    candidates: list[Path] = []
    if settings.local_server_exe:
        candidates.append(Path(settings.local_server_exe))
    candidates.append(BASE_DIR / "tools" / "gguf" / "bin" / "llama" / "llama-server.exe")
    candidates.append(_models_dir() / "bin" / "llama-server.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _gguf_magic(path: Path | None) -> bool:
    if path is None or not path.is_file():
        return False
    try:
        with path.open("rb") as handle:
            return handle.read(4) == b"GGUF"
    except OSError:
        return False


def _probe(base_url: str, path: str = "/health", timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}{path}", timeout=timeout) as response:
            return 200 <= int(response.status) < 300
    except Exception:  # noqa: BLE001
        return False


def server_is_up(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return _probe(settings.local_server_url, "/health", 2.0)


def _server_models(settings: Settings) -> dict[str, Any]:
    try:
        with urllib.request.urlopen(
            f"{settings.local_server_url}/v1/models", timeout=3
        ) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def inventory() -> ModelInventory:
    root = _models_dir()
    result = ModelInventory()
    if not root.is_dir():
        return result
    for item in root.iterdir():
        if not item.is_dir():
            continue
        name = item.name
        lowered = name.lower()
        if (item / "adapter_config.json").is_file():
            result.lora_adapters.append(name)
        elif "merged" in lowered:
            result.merged_models.append(name)
        elif (item / "config.json").is_file():
            result.base_models.append(name)
    ggufs = sorted(root.rglob("*.gguf"), key=lambda p: p.name.lower())
    result.gguf_models = [str(item) for item in ggufs]
    selected = _resolve_gguf(get_settings())
    if selected is not None:
        result.selected_gguf = str(selected)
        if "merged" in selected.name.lower():
            result.selected_kind = "merged_gguf"
        elif ".lora." in selected.name.lower():
            result.selected_kind = "lora_gguf"
        else:
            result.selected_kind = "base_gguf"
    return result


def _build_args(
    settings: Settings,
    exe: Path,
    model: Path,
    hardware: HardwareProfile,
) -> list[str]:
    context = max(1024, int(hardware.recommended_context or settings.local_context_size))
    args = [
        str(exe),
        "-m",
        str(model),
        "--host",
        settings.local_host,
        "--port",
        str(settings.local_port),
        "--alias",
        "local",
        "-c",
        str(context),
        "-ngl",
        str(hardware.gpu_layers),
        "-t",
        str(hardware.cpu_threads),
        "-b",
        str(max(64, hardware.recommended_batch)),
        "-ub",
        str(max(32, hardware.recommended_ubatch)),
        "--metrics",
    ]
    if settings.local_lora_gguf and "merged" not in model.name.lower():
        lora = Path(settings.local_lora_gguf)
        if lora.is_file():
            args += ["--lora", str(lora)]
    return args


def _log_path() -> Path:
    path = BASE_DIR / "data" / "logs" / "llama_server_v2.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def start_server(settings: Settings | None = None) -> dict[str, Any]:
    """Khởi động llama-server nếu chưa chạy. Không tải model mới."""
    settings = settings or get_settings()
    global _PROC, _STARTED_BY_US, _LAST_ERROR, _STARTED_AT, _ACTIVE_HARDWARE
    with _LOCK:
        if server_is_up(settings):
            return {
                "started": False,
                "already_running": True,
                "pid": _PROC.pid if _PROC is not None else None,
                "model": str(_resolve_gguf(settings) or ""),
            }
        if not settings.local_auto_start:
            raise ModelNotReadyError(
                "llama-server chưa chạy và LOCAL_AUTO_START=0."
            )
        model = _resolve_gguf(settings)
        if model is None:
            raise ModelNotReadyError(
                "Không tìm thấy file GGUF. Kiểm tra LOCAL_GGUF_MODEL hoặc thư mục models/."
            )
        if not _gguf_magic(model):
            raise ModelNotReadyError(
                f"File không phải GGUF hợp lệ (magic bytes sai): {model}"
            )
        exe = _server_exe(settings)
        if exe is None:
            raise ModelNotReadyError(
                "Không tìm thấy llama-server.exe trong tools/gguf/bin/llama/."
            )
        hardware = detect_hardware()
        args = _build_args(settings, exe, model, hardware)
        creationflags = 0
        if os.name == "nt":
            creationflags = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "DETACHED_PROCESS", 0)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        log = _log_path().open("a", encoding="utf-8")
        log.write(
            f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] "
            f"device={hardware.selected_device} gpu_layers={hardware.gpu_layers} "
            f"threads={hardware.cpu_threads}\n"
        )
        log.flush()
        try:
            proc = subprocess.Popen(
                args,
                stdout=log,
                stderr=log,
                stdin=subprocess.DEVNULL,
                creationflags=creationflags,
            )
        except Exception as error:  # noqa: BLE001
            log.close()
            _LAST_ERROR = f"{type(error).__name__}: {error}"
            raise ModelNotReadyError(f"Không bật được llama-server: {error}") from error
        _PROC = proc
        _STARTED_BY_US = True
        _STARTED_AT = time.time()
        _LAST_ERROR = ""
        _ACTIVE_HARDWARE = hardware

    deadline = time.time() + max(30.0, float(os.getenv("LOCAL_SERVER_STARTUP_S", "180")))
    while time.time() < deadline:
        if proc.poll() is not None:
            _LAST_ERROR = f"llama-server thoát sớm (code {proc.returncode})"
            raise ModelNotReadyError(
                f"{_LAST_ERROR}. Xem log: {_log_path()}"
            )
        if server_is_up(settings):
            return {
                "started": True,
                "already_running": False,
                "pid": proc.pid,
                "model": str(model),
                "hardware": hardware.to_dict(),
            }
        time.sleep(0.5)
    _LAST_ERROR = "Hết thời gian chờ llama-server khởi động"
    raise ModelNotReadyError(f"{_LAST_ERROR}. Xem log: {_log_path()}")


def stop_server(force: bool = False) -> dict[str, Any]:
    """Chỉ dừng process do module này khởi động (trừ khi force=True)."""
    global _PROC, _STARTED_BY_US
    with _LOCK:
        proc = _PROC
        started = _STARTED_BY_US
    if proc is None or proc.poll() is not None:
        _PROC = None
        _STARTED_BY_US = False
        return {"stopped": False, "reason": "không có process do V2 quản lý"}
    if not started and not force:
        return {
            "stopped": False,
            "reason": "server do process khác khởi động; không dừng",
        }
    try:
        proc.terminate()
        proc.wait(timeout=8)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass
    _PROC = None
    _STARTED_BY_US = False
    return {"stopped": True}


def _process_device_info() -> dict[str, Any]:
    """Đọc ``-ngl`` từ tiến trình llama-server đang chạy (nếu có).

    Cần thiết vì sau khi model nạp lên GPU, VRAM trống giảm mạnh khiến phép dò
    tĩnh có thể kết luận nhầm là CPU. Thông tin tiến trình là bằng chứng thật.
    """
    try:
        import psutil
    except Exception:  # noqa: BLE001
        return {}
    for process in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            name = str(process.info.get("name") or "").lower()
            if "llama-server" not in name and "llama_server" not in name:
                continue
            cmdline = process.info.get("cmdline") or []
            layers: int | None = None
            for index, arg in enumerate(cmdline):
                value = str(arg)
                if value in {"-ngl", "--n-gpu-layers"} and index + 1 < len(cmdline):
                    layers = int(cmdline[index + 1])
                elif value.startswith("-ngl") and len(value) > 4:
                    layers = int(value[4:])
            if layers is None:
                continue
            if layers == 0:
                device = "cpu"
            elif layers > 0:
                device = "gpu" if layers >= 20 else "gpu_partial"
            else:  # -ngl -1: toàn bộ layer lên GPU
                device = "gpu"
            return {
                "device": device,
                "gpu_layers": layers,
                "source": "process",
                "pid": process.info.get("pid"),
            }
        except Exception:  # noqa: BLE001 - tiến trình có thể biến mất
            continue
    return {}


def runtime_device_info() -> dict[str, Any]:
    """Thiết bị *thực tế* đang phục vụ inference, không chỉ suy đoán từ VRAM."""
    up = server_is_up()
    if not up:
        hardware = detect_hardware()
        return {
            "device": hardware.selected_device,
            "gpu_layers": hardware.gpu_layers,
            "gpu_name": hardware.gpu_name,
            "vram_free_mb": hardware.vram_free_mb,
            "source": "detection",
            "server_running": False,
        }
    if _ACTIVE_HARDWARE is not None:
        return {
            "device": _ACTIVE_HARDWARE.selected_device,
            "gpu_layers": _ACTIVE_HARDWARE.gpu_layers,
            "gpu_name": _ACTIVE_HARDWARE.gpu_name,
            "vram_free_mb": _ACTIVE_HARDWARE.vram_free_mb,
            "source": "startup",
            "server_running": True,
        }
    info = _process_device_info()
    if info:
        hardware = detect_hardware()
        info.setdefault("gpu_name", hardware.gpu_name)
        info.setdefault("vram_free_mb", hardware.vram_free_mb)
        info["server_running"] = True
        return info
    hardware = detect_hardware()
    return {
        "device": hardware.selected_device,
        "gpu_layers": hardware.gpu_layers,
        "gpu_name": hardware.gpu_name,
        "vram_free_mb": hardware.vram_free_mb,
        "source": "detection",
        "server_running": True,
    }


def status(deep: bool = False) -> dict[str, Any]:
    settings = get_settings()
    model = _resolve_gguf(settings)
    exe = _server_exe(settings)
    hardware = detect_hardware()
    up = server_is_up(settings)
    models = _server_models(settings) if up else {}
    hardware_dict = hardware.to_dict()
    runtime: dict[str, Any] = {}
    if up:
        runtime = runtime_device_info()
        # Server đang chạy: báo thiết bị thực tế thay vì suy đoán từ VRAM trống.
        if runtime.get("source") in {"startup", "process"}:
            hardware_dict["selected_device"] = runtime.get("device", hardware_dict["selected_device"])
            hardware_dict["gpu_layers"] = runtime.get("gpu_layers", hardware_dict["gpu_layers"])
            hardware_dict["reason"] = (
                f"Runtime {runtime.get('source')}: llama-server đang chạy trên "
                f"{runtime.get('device')}"
            )
    payload: dict[str, Any] = {
        "mode": settings.ai_mode,
        "backend": "gguf",
        "model_file": str(model) if model else None,
        "model_exists": bool(model and model.is_file()),
        "model_valid_gguf": _gguf_magic(model),
        "model_size_gb": round(model.stat().st_size / (1024**3), 2)
        if model and model.is_file()
        else 0.0,
        "model_kind": (
            "merged_gguf"
            if model and "merged" in model.name.lower()
            else ("base_gguf" if model else "missing")
        ),
        "server_exe": str(exe) if exe else None,
        "server_url": settings.local_server_url,
        "server_running": up,
        "server_managed_by_v2": bool(_STARTED_BY_US),
        "server_pid": _PROC.pid if _PROC is not None and _PROC.poll() is None else None,
        "server_uptime_s": round(time.time() - _STARTED_AT, 1) if _STARTED_AT else 0.0,
        "last_error": _LAST_ERROR,
        "loaded_models": models.get("data", []) if isinstance(models, dict) else [],
        "hardware": hardware_dict,
        "runtime": runtime,
        "inventory": inventory().to_dict(),
        "local_only": settings.local_only,
        "cloud_fallback_enabled": settings.cloud_allowed,
    }
    if deep and up:
        started = time.perf_counter()
        try:
            payload["latency_ms"] = _probe_latency(settings, timeout=30)
            payload["inference_ok"] = True
        except Exception as error:  # noqa: BLE001
            payload["latency_ms"] = round((time.perf_counter() - started) * 1000, 1)
            payload["inference_ok"] = False
            payload["inference_error"] = str(error)
    return payload


def _probe_latency(settings: Settings, timeout: float = 30.0) -> float:
    payload = {
        "model": "local",
        "messages": [{"role": "user", "content": "Tính 2+2, chỉ trả lời số."}],
        "max_tokens": 8,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    request = urllib.request.Request(
        f"{settings.local_server_url}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    if not body.get("choices"):
        raise ModelNotReadyError("llama-server trả phản hồi không hợp lệ")
    return round((time.perf_counter() - started) * 1000, 1)


def ensure_ready() -> dict[str, Any]:
    settings = get_settings()
    if not server_is_up(settings):
        return start_server(settings)
    return {"started": False, "already_running": True}
