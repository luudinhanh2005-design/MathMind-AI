"""Cấu hình V2 (local-first, cloud fallback có điều kiện).

Không chứa API key. Mọi secret đọc từ biến môi trường / ``.env`` và không bao
giờ được trả ra API hoặc ghi log.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

# Cấu hình có thể đổi từ Admin UI (không ghi đè đường dẫn model/secret).
# API key -> (env var, kiểu dữ liệu)
WRITABLE_SETTINGS: dict[str, tuple[str, str]] = {
    "ai_mode": ("AI_MODE", "str"),
    "cloud_fallback_enabled": ("CLOUD_FALLBACK_ENABLED", "bool"),
    "cloud_fallback_require_confirmation": ("CLOUD_FALLBACK_REQUIRE_CONFIRMATION", "bool"),
    "cloud_fallback_on_low_confidence": ("CLOUD_FALLBACK_ON_LOW_CONFIDENCE", "bool"),
    "cloud_fallback_on_verification_failure": ("CLOUD_FALLBACK_ON_VERIFICATION_FAILURE", "bool"),
    "cloud_fallback_on_local_server_error": ("CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR", "bool"),
    "rag_bm25_enabled": ("RAG_BM25_ENABLED", "bool"),
    "rag_reranker_enabled": ("RAG_RERANKER_ENABLED", "bool"),
    "rag_top_k": ("RAG_TOP_K", "int"),
    "langgraph_enabled": ("LANGGRAPH_ENABLED", "bool"),
    "orchestrator_enabled": ("V2_ORCHESTRATOR_ENABLED", "bool"),
    "local_context_size": ("LOCAL_CONTEXT_SIZE", "int"),
    "local_max_tokens": ("LOCAL_MAX_TOKENS", "int"),
    "local_max_concurrency": ("LOCAL_MAX_CONCURRENCY", "int"),
}

_OVERRIDES_PATH = BASE_DIR / "data" / "settings" / "ai_runtime.json"


def _read_override_file() -> dict[str, str]:
    if not _OVERRIDES_PATH.exists():
        return {}
    try:
        data = json.loads(_OVERRIDES_PATH.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - file hỏng không được làm chết app
        return {}
    if not isinstance(data, dict):
        return {}
    allowed = {env for env, _ in WRITABLE_SETTINGS.values()}
    return {str(key): str(value) for key, value in data.items() if key in allowed}


def _apply_env(overrides: dict[str, str]) -> None:
    for env_name, value in overrides.items():
        os.environ[env_name] = value


# Nạp cấu hình đã lưu (nếu có) trước khi cache settings được tạo.
_apply_env(_read_override_file())


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return str(raw).strip().lower() not in {"0", "false", "no", "off", ""}


def _int(name: str, default: int) -> int:
    try:
        return int(str(os.getenv(name, default)).strip())
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(str(os.getenv(name, default)).strip())
    except (TypeError, ValueError):
        return default


VALID_AI_MODES = {"local_first", "local_only", "cloud_fallback_disabled", "cloud_first"}


@dataclass(frozen=True)
class Settings:
    ai_mode: str
    orchestrator_enabled: bool
    local_provider: str
    local_backend: str
    local_gguf_model: str
    local_lora_gguf: str
    local_server_url: str
    local_host: str
    local_port: int
    local_auto_start: bool
    local_server_exe: str
    local_context_size: int
    local_max_tokens: int
    local_timeout: float
    local_threads: int
    local_batch_size: int
    local_ubatch_size: int
    local_n_gpu_layers: int
    local_max_concurrency: int
    hardware_auto_detect: bool
    inference_device: str
    gpu_offload_auto: bool
    cpu_threads_auto: bool
    cloud_fallback_enabled: bool
    cloud_fallback_require_confirmation: bool
    cloud_fallback_on_low_confidence: bool
    cloud_fallback_on_verification_failure: bool
    cloud_fallback_on_local_server_error: bool
    cloud_fallback_max_retries: int
    cloud_provider: str
    cloud_model: str
    rag_enabled: bool
    rag_backend: str
    rag_top_k: int
    rag_bm25_enabled: bool
    rag_reranker_enabled: bool
    rag_rrf_k: int
    rag_candidate_k: int
    rag_reranker_model: str
    rag_reranker_allow_download: bool
    rag_min_score: float
    rag_gate_cosine: float
    math_verification_enabled: bool
    langgraph_enabled: bool
    evaluator_min_steps: int
    max_local_retries: int

    @property
    def local_only(self) -> bool:
        return self.ai_mode == "local_only"

    @property
    def primary_is_cloud(self) -> bool:
        return self.ai_mode == "cloud_first"

    @property
    def cloud_allowed(self) -> bool:
        return (
            not self.local_only
            and self.ai_mode != "cloud_fallback_disabled"
            and self.cloud_fallback_enabled
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    mode = str(os.getenv("AI_MODE", "local_first")).strip().lower()
    if mode not in VALID_AI_MODES:
        mode = "local_first"

    backend = str(os.getenv("LOCAL_BACKEND", "gguf")).strip().lower()
    if backend not in {"gguf", "hf"}:
        backend = "gguf"

    rag_backend = str(os.getenv("RAG_BACKEND", "hybrid")).strip().lower()
    if rag_backend not in {"faiss", "hybrid"}:
        rag_backend = "hybrid"

    return Settings(
        ai_mode=mode,
        orchestrator_enabled=_bool("V2_ORCHESTRATOR_ENABLED", True),
        local_provider=str(os.getenv("LLM_PROVIDER", "local")).strip().lower(),
        local_backend=backend,
        local_gguf_model=str(os.getenv("LOCAL_GGUF_MODEL", "")).strip(),
        local_lora_gguf=str(os.getenv("LOCAL_LORA_GGUF", "")).strip(),
        local_server_url=str(
            os.getenv("LOCAL_SERVER_URL", "http://127.0.0.1:8381")
        ).strip().rstrip("/"),
        local_host=str(os.getenv("LOCAL_HOST", "127.0.0.1")).strip() or "127.0.0.1",
        local_port=_int("LOCAL_PORT", _int("LOCAL_SERVER_PORT", 8381)),
        local_auto_start=_bool("LOCAL_AUTO_START", True),
        local_server_exe=str(os.getenv("LOCAL_SERVER_EXE", "")).strip(),
        local_context_size=_int("LOCAL_CONTEXT_SIZE", _int("LOCAL_MAX_CONTEXT", 8192)),
        local_max_tokens=_int("LOCAL_MAX_TOKENS", _int("LOCAL_MAX_NEW_TOKENS", 4096)),
        local_timeout=_float("LOCAL_TIMEOUT", 180.0),
        local_threads=_int("LOCAL_THREADS", 0),
        local_batch_size=_int("LOCAL_BATCH_SIZE", 512),
        local_ubatch_size=_int("LOCAL_UBATCH_SIZE", 128),
        local_n_gpu_layers=_int("LOCAL_N_GPU_LAYERS", -1),
        local_max_concurrency=max(1, _int("LOCAL_MAX_CONCURRENCY", 1)),
        hardware_auto_detect=_bool("HARDWARE_AUTO_DETECT", True),
        inference_device=str(os.getenv("INFERENCE_DEVICE", "auto")).strip().lower(),
        gpu_offload_auto=_bool("GPU_OFFLOAD_AUTO", True),
        cpu_threads_auto=_bool("CPU_THREADS_AUTO", True),
        cloud_fallback_enabled=_bool("CLOUD_FALLBACK_ENABLED", True),
        cloud_fallback_require_confirmation=_bool(
            "CLOUD_FALLBACK_REQUIRE_CONFIRMATION", True
        ),
        cloud_fallback_on_low_confidence=_bool(
            "CLOUD_FALLBACK_ON_LOW_CONFIDENCE", True
        ),
        cloud_fallback_on_verification_failure=_bool(
            "CLOUD_FALLBACK_ON_VERIFICATION_FAILURE", True
        ),
        cloud_fallback_on_local_server_error=_bool(
            "CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR", False
        ),
        cloud_fallback_max_retries=max(0, _int("CLOUD_FALLBACK_MAX_RETRIES", 1)),
        cloud_provider=str(os.getenv("CLOUD_LLM_PROVIDER", "")).strip().lower(),
        cloud_model=str(os.getenv("CLOUD_LLM_MODEL", "")).strip(),
        rag_enabled=_bool("RAG_ENABLED", True),
        rag_backend=rag_backend,
        rag_top_k=max(1, _int("RAG_TOP_K", _int("TOP_K", 5))),
        rag_bm25_enabled=_bool("RAG_BM25_ENABLED", True),
        rag_reranker_enabled=_bool("RAG_RERANKER_ENABLED", False),
        rag_rrf_k=max(1, _int("RAG_RRF_K", 60)),
        rag_candidate_k=max(10, _int("RAG_CANDIDATE_K", 40)),
        rag_reranker_model=str(
            os.getenv("RAG_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
        ).strip(),
        rag_reranker_allow_download=_bool("RAG_RERANKER_ALLOW_DOWNLOAD", False),
        rag_min_score=_float("MIN_SCORE", 0.25),
        rag_gate_cosine=_float("RAG_GATE_COSINE", 0.55),
        math_verification_enabled=_bool("MATH_VERIFICATION_ENABLED", True),
        langgraph_enabled=_bool("LANGGRAPH_ENABLED", True),
        evaluator_min_steps=max(1, _int("EVALUATOR_MIN_STEPS", 2)),
        max_local_retries=max(0, _int("LOCAL_MAX_RETRIES", 1)),
    )


def reset_settings_cache() -> None:
    """Dùng trong test khi cần đọc lại biến môi trường."""
    get_settings.cache_clear()


def runtime_overrides() -> dict[str, str]:
    """Các giá trị đang được override so với file .env (dùng cho GET /api/ai/settings)."""
    return _read_override_file()


def update_runtime_settings(payload: dict) -> list[str]:
    """Cập nhật cấu hình runtime từ Admin UI.

    - Chỉ chấp nhận các key trong ``WRITABLE_SETTINGS``.
    - ``ai_mode=local_only`` tuyệt đối không cho bật cloud fallback.
    - Ghi ra ``data/settings/ai_runtime.json`` để giữ sau khi khởi động lại.
    """
    if not isinstance(payload, dict):
        raise ValueError("Payload phải là object")

    env_values: dict[str, str] = {}
    for key, value in payload.items():
        spec = WRITABLE_SETTINGS.get(key)
        if spec is None:
            continue
        env_name, kind = spec
        if kind == "bool":
            env_values[env_name] = "1" if bool(value) else "0"
        elif kind == "int":
            try:
                env_values[env_name] = str(int(value))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Giá trị của {key} phải là số nguyên") from exc
        else:
            env_values[env_name] = str(value).strip().lower()

    mode = env_values.get("AI_MODE")
    if mode is not None and mode not in VALID_AI_MODES:
        raise ValueError(f"AI_MODE không hợp lệ: {mode}")

    # Bất biến: local_only thì cấm cloud fallback ở mọi lớp cấu hình.
    effective_mode = mode or os.getenv("AI_MODE", "local_first").strip().lower()
    if effective_mode == "local_only":
        env_values["CLOUD_FALLBACK_ENABLED"] = "0"

    if not env_values:
        return []

    merged = _read_override_file()
    merged.update(env_values)
    _OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
    _OVERRIDES_PATH.write_text(
        json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _apply_env(env_values)
    reset_settings_cache()
    return sorted(env_values)
