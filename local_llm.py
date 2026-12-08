"""Inference trực tiếp trong backend: Qwen3-4B (HF hoặc GGUF) + LoRA adapter.

Có 2 backend, chọn bằng ``LOCAL_BACKEND`` (mặc định tự chọn ``gguf`` nếu có
model GGUF + llama-server):

- ``gguf``: ``llama-server`` (binary llama.cpp, OpenAI-compatible) chạy nền.
  Nhanh hơn bitsandbytes rất nhiều trên GPU không có tensor core
  (đo thực tế trên GTX 1660 Ti: ~8 tok/s với LoRA runtime, ~36 tok/s với
  model đã merged).
- ``hf``: transformers + bitsandbytes 4-bit NF4. Dự phòng khi không có GGUF.

Cách dùng: chỉ cần thả thư mục adapter (chứa ``adapter_config.json`` và
``adapter_model.safetensors``) vào ``models/``.

Thiết kế:

- Mọi import nặng (torch/transformers/peft) đều nằm trong hàm, nhờ vậy backend
  vẫn khởi động được khi chưa cài hoặc chưa có model.
- Với backend ``hf``: nhiều adapter cùng base được nạp một lần, đổi bằng
  ``set_adapter`` (< 1s), nên có thể mở rộng lên nhiều model chuyên biệt mà
  không tốn thêm VRAM.
"""

from __future__ import annotations

import importlib.util
import os
import json
import logging
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Sequence
from urllib.parse import urlparse

from config import (
    BASE_DIR,
    LOCAL_ADAPTER,
    LOCAL_ALLOW_DOWNLOAD,
    LOCAL_AUTO_START,
    LOCAL_BACKEND,
    LOCAL_BASE_MODEL,
    LOCAL_ENABLE_THINKING,
    LOCAL_GGUF_MODEL,
    LOCAL_LORA_GGUF,
    LOCAL_LOAD_IN_4BIT,
    LOCAL_MAX_CONTEXT,
    LOCAL_MAX_NEW_TOKENS,
    LOCAL_N_GPU_LAYERS,
    LOCAL_SERVER_EXE,
    LOCAL_SERVER_STARTUP_S,
    LOCAL_SERVER_URL,
    MODELS_DIR,
)

logger = logging.getLogger(__name__)

# TASK 07.2: sampling parameters tường minh qua env LOCAL_* (backward-compatible).
# Chỉ biến nào được set khác rỗng mới được gửi trong request payload.
_SAMPLING_ENV_SPEC = (
    ("LOCAL_TEMPERATURE", "temperature", float),
    ("LOCAL_TOP_P", "top_p", float),
    ("LOCAL_TOP_K", "top_k", int),
    ("LOCAL_MIN_P", "min_p", float),
    ("LOCAL_REPEAT_PENALTY", "repeat_penalty", float),
    ("LOCAL_REPEAT_LAST_N", "repeat_last_n", int),
    ("LOCAL_PRESENCE_PENALTY", "presence_penalty", float),
    ("LOCAL_FREQUENCY_PENALTY", "frequency_penalty", float),
    ("LOCAL_SEED", "seed", int),
)

_LAST_REQUEST_SAMPLING: dict[str, Any] = {}


def local_sampling_overrides() -> dict[str, Any]:
    """Đọc sampling params từ env ``LOCAL_*``.

    Trả về chỉ các biến được set hợp lệ. Không đặt giá trị mặc định để giữ
    nguyên hành vi cũ khi env không được cấu hình.
    """
    overrides: dict[str, Any] = {}
    for env_name, key, cast in _SAMPLING_ENV_SPEC:
        raw = str(os.getenv(env_name, "")).strip()
        if raw == "":
            continue
        try:
            overrides[key] = cast(raw)
        except (TypeError, ValueError):
            logger.warning("Bỏ qua %s=%r (không hợp lệ)", env_name, raw)
    return overrides


def effective_sampling() -> dict[str, Any]:
    """Giá trị client effective: default của generate() + env override."""
    data: dict[str, Any] = {
        "temperature": 0.2,
        "top_p": 0.9,
        "max_tokens": LOCAL_MAX_NEW_TOKENS,
        "enable_thinking": bool(LOCAL_ENABLE_THINKING),
    }
    data.update(local_sampling_overrides())
    return data


def last_request_sampling() -> dict[str, Any]:
    """Snapshot sampling params của request gần nhất gửi tới llama-server."""
    return dict(_LAST_REQUEST_SAMPLING)


REQUIRED_MODULES = ("torch", "transformers", "peft")


class LocalModelError(RuntimeError):
    """Không nạp hoặc không sinh được với model local."""


@dataclass(frozen=True)
class AdapterInfo:
    name: str
    path: Path
    base_model: str


@dataclass(frozen=True)
class BaseResolution:
    value: str
    is_local: bool


@dataclass
class LocalResult:
    text: str
    model: str
    latency: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    finish_reason: str = "stop"

    @property
    def truncated(self) -> bool:
        """True khi llama-server dừng vì hết ``max_tokens``."""
        return self.finish_reason == "length"

    @property
    def usage(self) -> dict[str, int]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.prompt_tokens + self.completion_tokens,
        }


# ---------------------------------------------------------------------------
# Dò adapter và base model
# ---------------------------------------------------------------------------


def _slugify(value: str) -> str:
    name = value.rstrip("/").split("/")[-1] if "/" in value else value.strip()
    cleaned = [char.lower() if char.isalnum() else "-" for char in name]
    slug = "".join(cleaned).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug


def _adapter_from_dir(path: Path) -> AdapterInfo | None:
    config_path = path / "adapter_config.json"
    if not config_path.is_file():
        return None
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        logger.warning("Không đọc được %s: %s", config_path, error)
        return None
    base = str(config.get("base_model_name_or_path") or "").strip()
    return AdapterInfo(name=path.name, path=path, base_model=base)


def list_adapters(models_dir: Path | None = None) -> list[AdapterInfo]:
    """Liệt kê mọi thư mục con của ``models/`` có ``adapter_config.json``."""
    root = Path(models_dir) if models_dir is not None else MODELS_DIR
    if not root.is_dir():
        return []
    adapters: list[AdapterInfo] = []
    for child in sorted(root.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir():
            continue
        info = _adapter_from_dir(child)
        if info is not None:
            adapters.append(info)
    return adapters


def select_adapter(
    target: str | None = None, models_dir: Path | None = None
) -> AdapterInfo | None:
    """Chọn adapter: ưu tiên ``LOCAL_ADAPTER``, sau đó tên có "final"."""
    adapters = list_adapters(models_dir)
    if not adapters:
        return None

    wanted = (target if target is not None else LOCAL_ADAPTER).strip()
    if wanted:
        candidate = Path(wanted)
        if candidate.is_dir():
            info = _adapter_from_dir(candidate)
            if info is not None:
                return info
        for item in adapters:
            if item.name == wanted:
                return item
        return None

    for item in adapters:
        if "final" in item.name.lower():
            return item
    return adapters[0]


def _is_model_dir(path: Path) -> bool:
    return (path / "config.json").is_file()


def _weight_files(path: Path) -> list[Path]:
    """Các file trọng số mà model cần (theo index hoặc file đơn)."""
    index = path / "model.safetensors.index.json"
    if index.is_file():
        try:
            data = json.loads(index.read_text(encoding="utf-8"))
            names = sorted({str(item) for item in data.get("weight_map", {}).values()})
        except (OSError, json.JSONDecodeError):
            names = []
        if names:
            return [path / name for name in names]
    single = path / "model.safetensors"
    if single.is_file():
        return [single]
    bins = sorted(path.glob("pytorch_model*.bin"))
    if bins:
        return bins
    shards = sorted(path.glob("*.safetensors"))
    return shards


def missing_weight_files(path: Path | str) -> list[str]:
    """Danh sách file còn thiếu/rỗng — rỗng nghĩa là base đã tải đủ."""
    root = Path(path)
    if not _is_model_dir(root):
        return ["config.json"]
    files = _weight_files(root)
    if not files:
        return ["model.safetensors (hoặc model.safetensors.index.json)"]
    return [
        item.name
        for item in files
        if not item.is_file() or item.stat().st_size == 0
    ]


def base_is_complete(path: Path | str) -> bool:
    """Base dùng được hay chưa (đủ config.json + toàn bộ shard trọng số)."""
    return not missing_weight_files(path)


def resolve_base(
    adapter: AdapterInfo,
    override: str | None = None,
    models_dir: Path | None = None,
) -> BaseResolution:
    """Tìm base model cục bộ; nếu không có thì trả về HF repo id."""
    override = (override if override is not None else LOCAL_BASE_MODEL).strip()
    if override:
        candidate = Path(override)
        if candidate.is_absolute() and base_is_complete(candidate):
            return BaseResolution(str(candidate), True)
        if not candidate.is_absolute():
            for root in (BASE_DIR, MODELS_DIR):
                local = root / override
                if base_is_complete(local):
                    return BaseResolution(str(local), True)
        return BaseResolution(override, False)

    root = Path(models_dir) if models_dir is not None else MODELS_DIR
    candidates: list[Path] = []
    if adapter.base_model:
        candidates.append(root / _slugify(adapter.base_model))
        candidates.append(root / adapter.base_model.replace("/", "--"))
    candidates.append(root / "qwen3-4b-base")
    for candidate in candidates:
        if base_is_complete(candidate):
            return BaseResolution(str(candidate), True)
    return BaseResolution(adapter.base_model, False)


def missing_dependencies() -> list[str]:
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def is_available() -> bool:
    """True khi backend đang chọn có thể chạy trên máy này."""
    if backend() == "gguf":
        if gguf_model_path() is None:
            return False
        if LOCAL_AUTO_START:
            return _gguf_server_exe() is not None
        return _server_is_up(ttl=0.0)

    adapter = select_adapter()
    if adapter is None:
        return False
    if missing_dependencies():
        return False
    base = resolve_base(adapter)
    return base.is_local or LOCAL_ALLOW_DOWNLOAD


def model_name() -> str:
    if backend() == "gguf":
        return gguf_label()
    adapter = select_adapter()
    return adapter.name if adapter is not None else "local"


def status() -> dict[str, Any]:
    adapters = list_adapters()
    adapter = select_adapter()
    base = resolve_base(adapter) if adapter is not None else None
    local_base_dir = None
    if adapter is not None and base is not None:
        local_base_dir = MODELS_DIR / _slugify(base.value)

    gguf_model = gguf_model_path()
    gguf_lora = gguf_lora_path()
    exe = _gguf_server_exe()

    return {
        "models_dir": str(MODELS_DIR),
        "backend": backend(),
        "adapters": [item.name for item in adapters],
        "selected": adapter.name if adapter is not None else None,
        "base": base.value if base is not None else None,
        "base_is_local": base.is_local if base is not None else False,
        "base_missing": (
            missing_weight_files(local_base_dir)
            if local_base_dir is not None and local_base_dir.is_dir()
            else []
        ),
        "gguf_model": str(gguf_model) if gguf_model else None,
        "gguf_model_is_merged": bool(gguf_model and _is_merged_file(gguf_model)),
        "gguf_lora": str(gguf_lora) if gguf_lora else None,
        "gguf_server_exe": str(exe) if exe else None,
        "gguf_server_started_by_us": _gguf_state["started_by_us"],
        "server_url": LOCAL_SERVER_URL,
        "server_running": _server_is_up() if backend() == "gguf" else False,
        "missing_dependencies": missing_dependencies(),
        "available": is_available(),
        "loaded": _state is not None or _gguf_state["proc"] is not None,
        "max_context": LOCAL_MAX_CONTEXT,
        "load_in_4bit": LOCAL_LOAD_IN_4BIT,
        "thinking": LOCAL_ENABLE_THINKING,
    }


# ---------------------------------------------------------------------------
# Trạng thái model (singleton, lazy)
# ---------------------------------------------------------------------------


@dataclass
class _State:
    model: Any
    tokenizer: Any
    torch: Any
    device: str
    adapters: dict[str, AdapterInfo] = field(default_factory=dict)
    active: str = ""


_state: _State | None = None
_state_lock = threading.Lock()
_generate_lock = threading.Lock()


def _from_pretrained(loader: Any, name: str, **kwargs: Any) -> Any:
    """Gọi ``from_pretrained`` với tương thích xuôi/ngược giữa các bản transformers."""
    try:
        return loader.from_pretrained(name, **kwargs)
    except TypeError as error:
        message = str(error)
        if "attn_implementation" in message:
            kwargs.pop("attn_implementation", None)
        elif "dtype" in message:
            kwargs["torch_dtype"] = kwargs.pop("dtype")
        else:
            raise
        return loader.from_pretrained(name, **kwargs)


def _load_base(torch: Any, base_value: str, loader: Any) -> Any:
    # sdpa nhanh hơn eager đáng kể (đo thực tế trên GTX 1660 Ti: ~2x).
    kwargs: dict[str, Any] = {
        "trust_remote_code": False,
        "low_cpu_mem_usage": True,
        "attn_implementation": "sdpa",
    }
    if torch.cuda.is_available() and LOCAL_LOAD_IN_4BIT:
        try:
            from transformers import BitsAndBytesConfig

            kwargs.update(
                quantization_config=BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                ),
                device_map={"": 0},
                dtype=torch.float16,
            )
            logger.info("Nạp base %s ở 4-bit NF4 trên GPU", base_value)
            return _from_pretrained(loader, base_value, **kwargs)
        except Exception as error:  # noqa: BLE001 - báo lỗi rõ thay vì chạy CPU ngầm
            raise LocalModelError(
                "Không nạp được 4-bit trên GPU: "
                f"{type(error).__name__}: {error}. "
                "Đặt LOCAL_LOAD_IN_4BIT=0 trong .env nếu muốn chạy CPU (rất chậm), "
                "hoặc để router dùng provider cloud."
            ) from error

    kwargs.pop("quantization_config", None)
    kwargs.update(device_map="cpu", dtype=torch.float32)
    logger.warning("Chạy model local trên CPU float32 — sẽ rất chậm")
    return _from_pretrained(loader, base_value, **kwargs)


def _load_state() -> _State:
    global _state
    with _state_lock:
        if _state is not None:
            return _state

        adapter = select_adapter()
        if adapter is None:
            raise LocalModelError(
                f"Không thấy adapter nào trong {MODELS_DIR}. "
                "Hãy copy thư mục qwen3_4b_math_final vào đó."
            )

        missing = missing_dependencies()
        if missing:
            raise LocalModelError(
                "Thiếu thư viện: "
                + ", ".join(missing)
                + ". Chạy: powershell -ExecutionPolicy Bypass -File setup_local_model.ps1"
            )

        base = resolve_base(adapter)
        if not base.is_local:
            # Base đã có thư mục nhưng thiếu shard (tải dở) — báo rõ file nào thiếu.
            local_dir = MODELS_DIR / _slugify(base.value)
            if local_dir.is_dir():
                missing_files = missing_weight_files(local_dir)
                raise LocalModelError(
                    f"Base {local_dir} chưa tải đủ, thiếu: "
                    + ", ".join(missing_files[:5])
                    + ". Chạy: python local_llm.py --download-base"
                )
            if not LOCAL_ALLOW_DOWNLOAD:
                raise LocalModelError(
                    f"Chưa có base model cục bộ cho '{base.value}'. "
                    "Chạy setup_local_model.ps1 để tải base về models/."
                )

        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        started = time.perf_counter()
        logger.info("Đang nạp base %s + adapter %s ...", base.value, adapter.name)
        tokenizer = AutoTokenizer.from_pretrained(
            base.value, trust_remote_code=False
        )
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = _load_base(torch, base.value, AutoModelForCausalLM)
        model = PeftModel.from_pretrained(
            model, str(adapter.path), adapter_name=adapter.name
        )

        adapters = {adapter.name: adapter}
        for item in list_adapters():
            if item.name == adapter.name:
                continue
            try:
                model.load_adapter(str(item.path), adapter_name=item.name)
                adapters[item.name] = item
                logger.info("Đã nạp thêm adapter %s", item.name)
            except Exception as error:  # noqa: BLE001 - adapter lỗi không chặn model chính
                logger.warning("Bỏ qua adapter %s: %s", item.name, error)

        model.set_adapter(adapter.name)
        model.eval()
        # use_cache=True là bắt buộc để decode nhanh; vài checkpoint train bằng
        # gradient checkpointing lưu config với use_cache=False.
        try:
            model.config.use_cache = True
        except Exception:  # noqa: BLE001 - config lạ không sao
            pass

        _state = _State(
            model=model,
            tokenizer=tokenizer,
            torch=torch,
            device="cuda" if torch.cuda.is_available() else "cpu",
            adapters=adapters,
            active=adapter.name,
        )
        logger.info(
            "Nạp model local xong sau %.1fs (device=%s)",
            time.perf_counter() - started,
            _state.device,
        )
        return _state


def preload() -> dict[str, Any]:
    if backend() == "gguf":
        _ensure_gguf_server()
        return status()
    _load_state()
    return status()


def unload() -> None:
    global _state
    with _state_lock:
        _state = None
    _stop_gguf_server()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - không có torch cũng không sao
        pass


def _activate(state: _State, adapter: AdapterInfo) -> None:
    if state.active == adapter.name:
        return
    if adapter.name not in state.adapters:
        state.model.load_adapter(str(adapter.path), adapter_name=adapter.name)
        state.adapters[adapter.name] = adapter
    state.model.set_adapter(adapter.name)
    state.active = adapter.name
    logger.info("Chuyển sang adapter %s", adapter.name)


# ---------------------------------------------------------------------------
# Sinh câu trả lời
# ---------------------------------------------------------------------------


def _render_prompt(tokenizer: Any, messages: Sequence[dict]) -> str:
    kwargs: dict[str, Any] = {
        "tokenize": False,
        "add_generation_prompt": True,
    }
    if not LOCAL_ENABLE_THINKING:
        kwargs["enable_thinking"] = False
    try:
        return tokenizer.apply_chat_template(messages, **kwargs)
    except TypeError:
        kwargs.pop("enable_thinking", None)
        return tokenizer.apply_chat_template(messages, **kwargs)


def _prepare_inputs(
    state: _State, prompt: str, max_new_tokens: int
) -> dict[str, Any]:
    budget = max(256, LOCAL_MAX_CONTEXT - max_new_tokens)
    encoded = state.tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=budget,
    )
    return {key: value.to(state.device) for key, value in encoded.items()}


def _generation_kwargs(state: _State, max_new_tokens: int, temperature: float, top_p: float) -> dict[str, Any]:
    do_sample = temperature is not None and temperature > 0
    kwargs: dict[str, Any] = {
        "max_new_tokens": max_new_tokens,
        "do_sample": do_sample,
        "repetition_penalty": 1.05,
        "pad_token_id": state.tokenizer.pad_token_id,
        "eos_token_id": state.tokenizer.eos_token_id,
    }
    if do_sample:
        kwargs["temperature"] = float(temperature)
        kwargs["top_p"] = float(top_p)
    return kwargs


def _resolve_max_new_tokens(max_tokens: int | None) -> int:
    """Giới hạn token sinh ra: ``LOCAL_MAX_NEW_TOKENS`` là **cap cứng**.

    Engine có thể xin 1800 token; trên máy chậm (~0.4-1.3s/token) thì đó là
    hàng chục phút, nên luôn kẹp theo cấu hình trong ``.env``.
    """
    ceiling = max(32, int(LOCAL_MAX_NEW_TOKENS))
    requested = int(max_tokens) if max_tokens else ceiling
    return max(32, min(requested, ceiling))


# ---------------------------------------------------------------------------
# Backend GGUF (llama.cpp) — nhanh hơn hẳn bitsandbytes trên GPU không tensor core
#
# Dùng ``llama-server`` (OpenAI-compatible, chạy nền). Không dùng llama-cpp-python:
# wheel cu124 dùng lệnh AVX2/AVX512 mà các CPU rất cũ (vd Xeon E5-2670 v2)
# không hỗ trợ → crash ``0xc000001d``.
# ---------------------------------------------------------------------------

_gguf_lock = threading.Lock()
_gguf_state: dict[str, Any] = {"proc": None, "started_by_us": False}
_server_probe = {"at": 0.0, "up": False}


def _is_lora_file(path: Path) -> bool:
    name = path.name.lower()
    return ".lora.gguf" in name or name.endswith("-lora.gguf")


def _is_merged_file(path: Path) -> bool:
    return "merged" in path.name.lower()


def gguf_model_path() -> Path | None:
    """File GGUF của model; ưu tiên bản đã merged LoRA (nhanh hơn)."""
    if LOCAL_GGUF_MODEL:
        candidate = Path(LOCAL_GGUF_MODEL)
        if candidate.is_dir():
            found = sorted(
                item for item in candidate.glob("*.gguf") if not _is_lora_file(item)
            )
            return found[0] if found else None
        return candidate if candidate.is_file() else None

    if not MODELS_DIR.is_dir():
        return None
    files = [p for p in MODELS_DIR.rglob("*.gguf") if not _is_lora_file(p)]
    if not files:
        return None
    merged = [p for p in files if _is_merged_file(p)]
    return sorted(merged or files, key=lambda p: p.name.lower())[0]


def gguf_lora_path() -> Path | None:
    """LoRA GGUF; chỉ dùng khi model đã chọn CHƯA merged."""
    model = gguf_model_path()
    if model is not None and _is_merged_file(model):
        return None
    if LOCAL_LORA_GGUF:
        candidate = Path(LOCAL_LORA_GGUF)
        return candidate if candidate.is_file() else None
    if not MODELS_DIR.is_dir():
        return None
    found = sorted(p for p in MODELS_DIR.rglob("*.gguf") if _is_lora_file(p))
    return found[0] if found else None


def _gguf_server_exe() -> Path | None:
    candidates: list[Path] = []
    if LOCAL_SERVER_EXE:
        candidates.append(Path(LOCAL_SERVER_EXE))
    candidates.append(BASE_DIR / "tools" / "gguf" / "bin" / "llama" / "llama-server.exe")
    candidates.append(MODELS_DIR / "bin" / "llama-server.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def backend() -> str:
    """``gguf`` nếu có model GGUF + llama-server, ngược lại ``hf``."""
    if LOCAL_BACKEND in {"gguf", "hf"}:
        return LOCAL_BACKEND
    has_model = gguf_model_path() is not None
    has_server = _gguf_server_exe() is not None or _server_is_up()
    return "gguf" if has_model and has_server else "hf"


def gguf_label() -> str:
    model = gguf_model_path()
    if model is None:
        return "gguf"
    lora = gguf_lora_path()
    return model.stem + (f"+{lora.stem}" if lora else "")


def _server_health_url() -> str:
    return f"{LOCAL_SERVER_URL}/health"


def _server_chat_url() -> str:
    return f"{LOCAL_SERVER_URL}/v1/chat/completions"


def _server_is_up(ttl: float = 2.0) -> bool:
    """Hỏi /health có cache ngắn (router gọi liên tục)."""
    now = time.time()
    if now - _server_probe["at"] < ttl:
        return _server_probe["up"]
    try:
        with urllib.request.urlopen(_server_health_url(), timeout=2) as response:
            up = 200 <= response.status < 300
    except Exception:
        up = False
    _server_probe["at"] = now
    _server_probe["up"] = up
    return up


def _ensure_gguf_server() -> Path:
    """Bảo đảm llama-server đang chạy; tự bật nếu chưa và được phép."""
    model = gguf_model_path()
    if _server_is_up(ttl=0.0):
        if model is None:
            raise LocalModelError("llama-server đang chạy nhưng không dò được model GGUF.")
        return model
    if not LOCAL_AUTO_START:
        raise LocalModelError(
            f"llama-server chưa chạy (tại {LOCAL_SERVER_URL}). "
            "Chạy setup_local_model.ps1 hoặc đặt LOCAL_AUTO_START=1."
        )
    if model is None:
        raise LocalModelError(
            f"Không thấy file .gguf nào trong {MODELS_DIR}. Chạy setup_local_model.ps1."
        )
    exe = _gguf_server_exe()
    if exe is None:
        raise LocalModelError(
            "Không thấy llama-server.exe. Chạy setup_local_model.ps1 để tải"
            " llama.cpp về tools/gguf/bin/llama/."
        )

    lora = gguf_lora_path()
    port = 8381
    try:
        parsed_port = urlparse(LOCAL_SERVER_URL).port
        if parsed_port:
            port = int(parsed_port)
    except ValueError:
        pass

    args = [
        str(exe),
        "-m", str(model),
        "-ngl", str(LOCAL_N_GPU_LAYERS),
        "--port", str(port),
        "-c", str(LOCAL_MAX_CONTEXT),
        "--alias", "local",
        "--host", "127.0.0.1",
    ]
    if lora is not None:
        args += ["--lora", str(lora)]

    creationflags = 0
    if sys.platform == "win32":
        creationflags = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
    logger.info("Bật llama-server: %s (n_gpu_layers=%s)", " ".join(args), LOCAL_N_GPU_LAYERS)
    proc = subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
    )
    _gguf_state["proc"] = proc
    _gguf_state["started_by_us"] = True

    deadline = time.time() + LOCAL_SERVER_STARTUP_S
    while time.time() < deadline:
        if proc.poll() is not None:
            raise LocalModelError(
                f"llama-server thoát ngay (code {proc.returncode}). "
                "Chạy thử thủ công để xem lỗi."
            )
        if _server_is_up(ttl=0.0):
            return model
        time.sleep(0.5)
    raise LocalModelError(
        f"llama-server khởi động quá lâu (> {LOCAL_SERVER_STARTUP_S:.0f}s)."
    )


def _stop_gguf_server() -> None:
    proc = _gguf_state.get("proc")
    with _gguf_lock:
        _gguf_state["proc"] = None
        _gguf_state["started_by_us"] = False
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


def _gguf_payload(
    messages: Sequence[dict],
    max_new_tokens: int,
    temperature: float,
    top_p: float,
    stream: bool = False,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": "local",
        "messages": list(messages),
        "max_tokens": max_new_tokens,
    }
    if temperature and temperature > 0:
        payload.update(temperature=float(temperature), top_p=float(top_p))
    else:
        payload["temperature"] = 0.0
    # TASK 07.2: explicit sampling overrides (LOCAL_*). Only sent when set.
    overrides = local_sampling_overrides()
    if overrides:
        payload.update(overrides)
    if not LOCAL_ENABLE_THINKING:
        # Qwen3 mặc định bật "thinking"; tắt để trả lời ngay.
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    if stream:
        payload["stream"] = True

    _LAST_REQUEST_SAMPLING.clear()
    _LAST_REQUEST_SAMPLING.update(
        {
            "max_tokens": int(max_new_tokens),
            "temperature": payload.get("temperature"),
            "top_p": payload.get("top_p"),
            "top_k": payload.get("top_k"),
            "min_p": payload.get("min_p"),
            "repeat_penalty": payload.get("repeat_penalty"),
            "repeat_last_n": payload.get("repeat_last_n"),
            "presence_penalty": payload.get("presence_penalty"),
            "frequency_penalty": payload.get("frequency_penalty"),
            "seed": payload.get("seed"),
            "enable_thinking": bool(LOCAL_ENABLE_THINKING),
            "payload_keys": sorted(str(key) for key in payload.keys()),
        }
    )
    return payload


def _gguf_http(payload: dict[str, Any], timeout: float = 600.0) -> urllib.request.Request:
    return urllib.request.Request(
        _server_chat_url(),
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
    )


def _generate_gguf(
    messages: Sequence[dict],
    max_new_tokens: int,
    temperature: float,
    top_p: float,
) -> LocalResult:
    with _generate_lock:
        model = _ensure_gguf_server()
        payload = _gguf_payload(messages, max_new_tokens, temperature, top_p)
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(_gguf_http(payload), timeout=600) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as error:
            raise LocalModelError(f"Không gọi được llama-server: {error}") from error
        elapsed = time.perf_counter() - started

    try:
        choice = body["choices"][0]
        text = str(choice["message"]["content"]).strip()
    except (KeyError, IndexError, TypeError) as error:
        raise LocalModelError(f"Phản hồi từ llama-server không hợp lệ: {error}") from error
    if not text:
        raise LocalModelError("Model GGUF trả về nội dung rỗng.")

    usage = body.get("usage") or {}
    finish_reason = str(choice.get("finish_reason") or "stop")
    return LocalResult(
        text=text,
        model=gguf_label(),
        latency=elapsed,
        prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
        completion_tokens=int(usage.get("completion_tokens", 0) or 0),
        finish_reason=finish_reason,
    )


def _stream_gguf(
    messages: Sequence[dict],
    max_new_tokens: int,
    temperature: float,
    top_p: float,
) -> Iterator[str]:
    with _generate_lock:
        _ensure_gguf_server()
        payload = _gguf_payload(
            messages, max_new_tokens, temperature, top_p, stream=True
        )
        try:
            with urllib.request.urlopen(
                _gguf_http(payload), timeout=600
            ) as response:
                for raw in response:
                    line = raw.decode("utf-8", errors="ignore").strip()
                    if not line.startswith("data:"):
                        continue
                    body = line[5:].strip()
                    if body == "[DONE]":
                        break
                    try:
                        chunk = json.loads(body)
                        delta = chunk.get("choices", [{}])[0].get("delta") or {}
                        piece = delta.get("content")
                    except (json.JSONDecodeError, IndexError, AttributeError):
                        continue
                    if piece:
                        yield piece
        except urllib.error.URLError as error:
            raise LocalModelError(f"Không gọi được llama-server: {error}") from error


def generate(
    messages: Sequence[dict],
    *,
    max_tokens: int | None = None,
    temperature: float = 0.2,
    top_p: float = 0.9,
) -> LocalResult:
    """Sinh câu trả lời đầy đủ (không stream)."""
    max_new_tokens = _resolve_max_new_tokens(max_tokens)
    max_new_tokens = min(max_new_tokens, max(64, LOCAL_MAX_CONTEXT // 2))

    if backend() == "gguf":
        return _generate_gguf(messages, max_new_tokens, temperature, top_p)

    state = _load_state()
    adapter = select_adapter()
    if adapter is None:
        raise LocalModelError("Không còn adapter nào trong models/.")

    with _generate_lock:
        _activate(state, adapter)
        prompt = _render_prompt(state.tokenizer, messages)
        inputs = _prepare_inputs(state, prompt, max_new_tokens)
        kwargs = _generation_kwargs(state, max_new_tokens, temperature, top_p)

        started = time.perf_counter()
        with state.torch.inference_mode():
            output = state.model.generate(**inputs, **kwargs)
        elapsed = time.perf_counter() - started

        new_tokens = output[0][inputs["input_ids"].shape[-1]:]
        text = state.tokenizer.decode(
            new_tokens, skip_special_tokens=True
        ).strip()
        if not text:
            raise LocalModelError("Model local trả về nội dung rỗng.")

        return LocalResult(
            text=text,
            model=adapter.name,
            latency=elapsed,
            prompt_tokens=int(inputs["input_ids"].shape[-1]),
            completion_tokens=int(new_tokens.shape[-1]),
            finish_reason="stop",
        )


def stream(
    messages: Sequence[dict],
    *,
    max_tokens: int | None = None,
    temperature: float = 0.2,
    top_p: float = 0.9,
) -> Iterator[str]:
    """Sinh câu trả lời theo stream (giữ lock trong suốt quá trình)."""
    max_new_tokens = _resolve_max_new_tokens(max_tokens)
    max_new_tokens = min(max_new_tokens, max(64, LOCAL_MAX_CONTEXT // 2))

    if backend() == "gguf":
        yield from _stream_gguf(messages, max_new_tokens, temperature, top_p)
        return

    state = _load_state()
    adapter = select_adapter()
    if adapter is None:
        raise LocalModelError("Không còn adapter nào trong models/.")

    from transformers import TextIteratorStreamer

    with _generate_lock:
        _activate(state, adapter)
        prompt = _render_prompt(state.tokenizer, messages)
        inputs = _prepare_inputs(state, prompt, max_new_tokens)
        kwargs = _generation_kwargs(state, max_new_tokens, temperature, top_p)

        streamer = TextIteratorStreamer(
            state.tokenizer, skip_prompt=True, skip_special_tokens=True
        )
        errors: list[BaseException] = []

        def run() -> None:
            try:
                with state.torch.inference_mode():
                    state.model.generate(**inputs, streamer=streamer, **kwargs)
            except BaseException as error:  # noqa: BLE001 - chuyển cho caller
                errors.append(error)
            finally:
                streamer.end()

        thread = threading.Thread(target=run, name="local-llm", daemon=True)
        thread.start()
        try:
            for chunk in streamer:
                if chunk:
                    yield chunk
        finally:
            thread.join(timeout=5)
        if errors:
            raise LocalModelError(str(errors[0]))


def download_base(repo_id: str, target: str | Path | None = None) -> Path:
    """Tải base model từ HuggingFace Hub về ``models/<slug>``.

    Chạy lại nhiều lần vẫn an toàn: file đã tải được giữ nguyên và phần còn
    thiếu sẽ được tải tiếp.
    """
    destination = Path(target) if target else MODELS_DIR / _slugify(repo_id)
    destination.mkdir(parents=True, exist_ok=True)

    if base_is_complete(destination):
        logger.info("Base đã đủ file tại %s, bỏ qua tải", destination)
        return destination

    missing = missing_weight_files(destination)
    if missing and missing != ["config.json"]:
        logger.info("Đang thiếu %d file, tải tiếp...", len(missing))

    from huggingface_hub import snapshot_download

    logger.info("Tải base %s về %s (có thể mất 5-15 phút)", repo_id, destination)
    snapshot_download(repo_id=repo_id, local_dir=str(destination))

    still_missing = missing_weight_files(destination)
    if still_missing:
        raise LocalModelError(
            "Tải xong nhưng vẫn thiếu: "
            + ", ".join(still_missing[:5])
            + f" trong {destination}."
        )
    logger.info("Đã có base model tại %s", destination)
    return destination


def _cli_download(argv: list[str]) -> int:
    """``--download-base [repo] [thư-mục]`` — repo mặc định lấy từ adapter."""
    index = argv.index("--download-base")
    rest = [item for item in argv[index + 1:] if not item.startswith("--")]
    adapter = select_adapter()

    repo = rest[0] if len(rest) > 0 else ""
    if not repo:
        repo = LOCAL_BASE_MODEL or (adapter.base_model if adapter else "")
    if not repo:
        print(
            "Không biết tải base nào. Truyền tên repo, ví dụ:\n"
            "  python local_llm.py --download-base Qwen/Qwen3-4B",
            file=sys.stderr,
        )
        return 2

    target = rest[1] if len(rest) > 1 else ""
    try:
        downloaded = download_base(repo, target or None)
    except Exception as error:  # noqa: BLE001 - CLI báo lỗi gọn
        print(f"Tải base thất bại: {error}", file=sys.stderr)
        return 1
    print(f"OK: {downloaded}")
    return 0


def _cli_check_base(argv: list[str]) -> int:
    """``--check-base [thư-mục]`` — exit 0 nếu base đã tải đủ file."""
    index = argv.index("--check-base")
    rest = [item for item in argv[index + 1:] if not item.startswith("--")]
    target = rest[0] if rest else ""

    if not target:
        adapter = select_adapter()
        if adapter is None or not adapter.base_model:
            print("Chưa có adapter để suy ra base.", file=sys.stderr)
            return 2
        target = str(MODELS_DIR / _slugify(adapter.base_model))

    missing = missing_weight_files(target)
    if missing:
        print(
            f"Thiếu {len(missing)} file trong {target}: "
            + ", ".join(missing[:5]),
            file=sys.stderr,
        )
        return 1
    print(f"OK: {target}")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if "--check-base" in sys.argv:
        raise SystemExit(_cli_check_base(sys.argv))

    if "--download-base" in sys.argv:
        raise SystemExit(_cli_download(sys.argv))

    print(json.dumps(status(), ensure_ascii=False, indent=2))
    if "--selftest" in sys.argv:
        index = sys.argv.index("--selftest")
        question = sys.argv[index + 1] if len(sys.argv) > index + 1 else "Tính 2 + 2"
        answer = generate(
            [{"role": "user", "content": question}],
            max_tokens=256,
        )
        print("\n--- KẾT QUẢ ---")
        print(answer.text)
