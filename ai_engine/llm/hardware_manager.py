"""Phát hiện phần cứng và chọn cấu hình inference GPU/CPU.

Không chỉ kiểm tra "có GPU": phải xác minh driver, backend CUDA của llama.cpp
và VRAM khả dụng trước khi quyết định. Nếu không đủ điều kiện, chọn CPU và ghi
rõ lý do.

Module này không bật model, không tải model, không gọi API cloud.
"""

from __future__ import annotations

import dataclasses
import os
import platform
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from ai_engine.settings import BASE_DIR, Settings, get_settings

try:  # psutil có sẵn trong môi trường dev; vẫn chạy được nếu thiếu.
    import psutil
except Exception:  # noqa: BLE001
    psutil = None


_LOCK = threading.Lock()
_CACHE: tuple[float, "HardwareProfile"] | None = None
_CACHE_TTL_S = 30.0


@dataclasses.dataclass(frozen=True)
class HardwareProfile:
    cpu_model: str
    cpu_physical_cores: int
    cpu_logical_cores: int
    ram_total_gb: float
    ram_available_gb: float
    gpu_present: bool
    gpu_name: str
    vram_total_mb: int
    vram_free_mb: int
    driver_version: str
    cuda_backend_available: bool
    cuda_backend_detail: str
    selected_device: str
    gpu_layers: int
    cpu_threads: int
    reason: str
    recommended_context: int
    recommended_batch: int
    recommended_ubatch: int

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def _run(command: list[str], timeout: float = 5.0) -> str:
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            creationflags=(
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
                if os.name == "nt"
                else 0
            ),
        )
        return (completed.stdout or "").strip()
    except Exception:  # noqa: BLE001 - chẩn đoán không được làm chết app
        return ""


def _cpu_model() -> str:
    if os.name == "nt":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            )
            value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
            if value:
                return re.sub(r"\s+", " ", str(value)).strip()
        except Exception:  # noqa: BLE001
            pass
    value = platform.processor() or platform.machine()
    return re.sub(r"\s+", " ", str(value)).strip() or "unknown"


def _nvidia_smi() -> dict[str, Any]:
    if not shutil.which("nvidia-smi"):
        return {}
    query = "name,memory.total,memory.free,driver_version"
    raw = _run(
        ["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"]
    )
    if not raw:
        return {}
    first = raw.splitlines()[0]
    parts = [part.strip() for part in first.split(",")]
    if len(parts) < 4:
        return {}
    try:
        total = int(float(parts[1]))
        free = int(float(parts[2]))
    except (TypeError, ValueError):
        return {}
    return {
        "name": parts[0],
        "vram_total_mb": total,
        "vram_free_mb": free,
        "driver_version": parts[3],
    }


def _server_exe(settings: Settings) -> Path | None:
    candidates: list[Path] = []
    if settings.local_server_exe:
        candidates.append(Path(settings.local_server_exe))
    candidates.append(BASE_DIR / "tools" / "gguf" / "bin" / "llama" / "llama-server.exe")
    candidates.append(BASE_DIR / "models" / "bin" / "llama-server.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _cuda_backend(settings: Settings) -> tuple[bool, str]:
    """Kiểm tra build llama.cpp thực sự có CUDA, không chỉ có driver NVIDIA."""
    exe = _server_exe(settings)
    if exe is None:
        return False, "Không thấy llama-server.exe"
    folder = exe.parent
    cuda_dlls = sorted(folder.glob("ggml-cuda*.dll")) + sorted(
        folder.glob("cudart64_*.dll")
    )
    if cuda_dlls:
        names = ", ".join(item.name for item in cuda_dlls[:3])
        return True, f"Tìm thấy backend CUDA trong {folder.name}: {names}"
    return False, "llama-server hiện tại là build CPU (không có ggml-cuda*.dll)"


def _model_size_gb(settings: Settings) -> float:
    raw = settings.local_gguf_model
    path = Path(raw) if raw else None
    if path is not None and path.is_dir():
        files = sorted(path.glob("*.gguf"))
        path = files[0] if files else None
    if path is None or not path.is_file():
        # Không có model: dùng ước lượng Qwen3-4B Q4_K_M ~ 2.4 GB.
        return 2.4
    try:
        return max(0.1, path.stat().st_size / (1024**3))
    except OSError:
        return 2.4


def _threads(settings: Settings, logical: int, physical: int) -> int:
    if settings.local_threads > 0:
        return max(1, settings.local_threads)
    if settings.cpu_threads_auto:
        return max(1, min(logical or physical or 4, physical or logical or 4))
    return max(1, physical or logical or 4)


def detect_hardware(force: bool = False) -> HardwareProfile:
    settings = get_settings()
    now = time.time()
    global _CACHE
    with _LOCK:
        if (
            not force
            and _CACHE is not None
            and now - _CACHE[0] < _CACHE_TTL_S
        ):
            return _CACHE[1]

        physical = (psutil.cpu_count(logical=False) if psutil else None) or 4
        logical = (psutil.cpu_count(logical=True) if psutil else None) or physical
        if psutil:
            memory = psutil.virtual_memory()
            ram_total = round(memory.total / (1024**3), 1)
            ram_available = round(memory.available / (1024**3), 1)
        else:
            ram_total = 0.0
            ram_available = 0.0

        gpu = _nvidia_smi()
        gpu_present = bool(gpu)
        cuda_ok, cuda_detail = _cuda_backend(settings)
        gpu_name = str(gpu.get("name", ""))
        vram_total = int(gpu.get("vram_total_mb", 0) or 0)
        vram_free = int(gpu.get("vram_free_mb", 0) or 0)
        driver = str(gpu.get("driver_version", ""))

        requested = settings.inference_device
        model_gb = _model_size_gb(settings)
        # Chừa 0.8 GB cho context/KV cache và desktop.
        needed_mb = int((model_gb + 0.8) * 1024)
        threads = _threads(settings, logical, physical)

        device = "cpu"
        gpu_layers = 0
        reasons: list[str] = []

        if not settings.hardware_auto_detect:
            if requested in {"cuda", "gpu"}:
                device = "gpu"
                gpu_layers = settings.local_n_gpu_layers
                reasons.append("HARDWARE_AUTO_DETECT=false, dùng INFERENCE_DEVICE")
            else:
                reasons.append("HARDWARE_AUTO_DETECT=false, dùng CPU")
        elif requested in {"cpu"}:
            reasons.append("INFERENCE_DEVICE=cpu")
        elif not gpu_present:
            reasons.append("Không phát hiện GPU NVIDIA qua nvidia-smi")
        elif not cuda_ok:
            reasons.append(cuda_detail)
        elif requested not in {"auto", "cuda", "gpu", ""}:
            reasons.append(f"INFERENCE_DEVICE={requested} không hợp lệ, dùng CPU")
        elif vram_free < needed_mb:
            # Không nạp toàn bộ; thử offload một phần nếu còn đủ VRAM.
            if settings.gpu_offload_auto and vram_free >= max(1024, needed_mb // 3):
                ratio = max(0.1, min(0.9, vram_free / needed_mb))
                gpu_layers = max(1, int(36 * ratio))
                device = "gpu_partial"
                reasons.append(
                    f"VRAM trống {vram_free} MB < cần {needed_mb} MB; "
                    f"offload một phần {gpu_layers}/36 layer"
                )
            else:
                reasons.append(
                    f"VRAM trống {vram_free} MB không đủ cho model "
                    f"(cần khoảng {needed_mb} MB)"
                )
        else:
            device = "gpu"
            gpu_layers = (
                settings.local_n_gpu_layers
                if settings.local_n_gpu_layers >= 0
                else -1
            )
            reasons.append(
                f"GPU {gpu_name} có {vram_free} MB trống, backend CUDA khả dụng"
            )

        if device == "cpu":
            gpu_layers = 0
            if not reasons:
                reasons.append("Chọn CPU")
            cpu_context = min(
                settings.local_context_size,
                max(2048, int(ram_available * 1024 / 3)) if ram_available else 4096,
            )
            context = cpu_context
            batch = min(settings.local_batch_size, 256)
            ubatch = min(settings.local_ubatch_size, 64)
        else:
            context = settings.local_context_size
            batch = settings.local_batch_size
            ubatch = settings.local_ubatch_size

        profile = HardwareProfile(
            cpu_model=_cpu_model(),
            cpu_physical_cores=int(physical),
            cpu_logical_cores=int(logical),
            ram_total_gb=ram_total,
            ram_available_gb=ram_available,
            gpu_present=gpu_present,
            gpu_name=gpu_name,
            vram_total_mb=vram_total,
            vram_free_mb=vram_free,
            driver_version=driver,
            cuda_backend_available=cuda_ok,
            cuda_backend_detail=cuda_detail,
            selected_device=device,
            gpu_layers=gpu_layers,
            cpu_threads=threads,
            reason="; ".join(reasons),
            recommended_context=context,
            recommended_batch=batch,
            recommended_ubatch=ubatch,
        )
        _CACHE = (now, profile)
        return profile


def reset_cache() -> None:
    global _CACHE
    with _LOCK:
        _CACHE = None
