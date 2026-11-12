"""Inference trực tiếp trong backend: Qwen3-4B + LoRA adapter (không cần Ollama).

Cách dùng: chỉ cần thả thư mục adapter (chứa ``adapter_config.json`` và
``adapter_model.safetensors``) vào ``models/``. Module tự dò adapter, tự tìm
base model cục bộ, nạp 4-bit NF4 trên GPU rồi phục vụ như một provider bình
thường của ``router``.

Thiết kế:

- Mọi import nặng (torch/transformers/peft) đều nằm trong hàm, nhờ vậy backend
  vẫn khởi động được khi chưa cài hoặc chưa có model.
- Nhiều adapter cùng base được nạp một lần, đổi bằng ``set_adapter`` (< 1s),
  nên có thể mở rộng lên nhiều model chuyên biệt mà không tốn thêm VRAM.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Sequence

from config import (
    BASE_DIR,
    LOCAL_ADAPTER,
    LOCAL_ALLOW_DOWNLOAD,
    LOCAL_BASE_MODEL,
    LOCAL_ENABLE_THINKING,
    LOCAL_LOAD_IN_4BIT,
    LOCAL_MAX_CONTEXT,
    LOCAL_MAX_NEW_TOKENS,
    MODELS_DIR,
)

logger = logging.getLogger(__name__)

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


def resolve_base(
    adapter: AdapterInfo,
    override: str | None = None,
    models_dir: Path | None = None,
) -> BaseResolution:
    """Tìm base model cục bộ; nếu không có thì trả về HF repo id."""
    override = (override if override is not None else LOCAL_BASE_MODEL).strip()
    if override:
        candidate = Path(override)
        if candidate.is_absolute() and _is_model_dir(candidate):
            return BaseResolution(str(candidate), True)
        if not candidate.is_absolute():
            for root in (BASE_DIR, MODELS_DIR):
                local = root / override
                if _is_model_dir(local):
                    return BaseResolution(str(local), True)
        return BaseResolution(override, False)

    root = Path(models_dir) if models_dir is not None else MODELS_DIR
    candidates: list[Path] = []
    if adapter.base_model:
        candidates.append(root / _slugify(adapter.base_model))
        candidates.append(root / adapter.base_model.replace("/", "--"))
    candidates.append(root / "qwen3-4b-base")
    for candidate in candidates:
        if _is_model_dir(candidate):
            return BaseResolution(str(candidate), True)
    return BaseResolution(adapter.base_model, False)


def missing_dependencies() -> list[str]:
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def is_available() -> bool:
    """True khi có adapter + đủ thư viện + base đã nằm sẵn trên đĩa."""
    adapter = select_adapter()
    if adapter is None:
        return False
    if missing_dependencies():
        return False
    base = resolve_base(adapter)
    return base.is_local or LOCAL_ALLOW_DOWNLOAD


def model_name() -> str:
    adapter = select_adapter()
    return adapter.name if adapter is not None else "local"


def status() -> dict[str, Any]:
    adapters = list_adapters()
    adapter = select_adapter()
    base = resolve_base(adapter) if adapter is not None else None
    return {
        "models_dir": str(MODELS_DIR),
        "adapters": [item.name for item in adapters],
        "selected": adapter.name if adapter is not None else None,
        "base": base.value if base is not None else None,
        "base_is_local": base.is_local if base is not None else False,
        "missing_dependencies": missing_dependencies(),
        "available": is_available(),
        "loaded": _state is not None,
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


def _load_base(torch: Any, base_value: str, loader: Any) -> Any:
    kwargs: dict[str, Any] = {
        "trust_remote_code": False,
        "low_cpu_mem_usage": True,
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
                torch_dtype=torch.float16,
            )
            logger.info("Nạp base %s ở 4-bit NF4 trên GPU", base_value)
            return loader.from_pretrained(base_value, **kwargs)
        except Exception as error:  # noqa: BLE001 - fallback sang CPU
            logger.warning("Không nạp được 4-bit (%s), chuyển sang CPU float32", error)

    kwargs.update(device_map="cpu", torch_dtype=torch.float32)
    logger.warning("Chạy model local trên CPU float32 — sẽ rất chậm")
    return loader.from_pretrained(base_value, **kwargs)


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
        if not base.is_local and not LOCAL_ALLOW_DOWNLOAD:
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
    _load_state()
    return status()


def unload() -> None:
    global _state
    with _state_lock:
        _state = None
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


def generate(
    messages: Sequence[dict],
    *,
    max_tokens: int | None = None,
    temperature: float = 0.2,
    top_p: float = 0.9,
) -> LocalResult:
    """Sinh câu trả lời đầy đủ (không stream)."""
    state = _load_state()
    adapter = select_adapter()
    if adapter is None:
        raise LocalModelError("Không còn adapter nào trong models/.")

    max_new_tokens = max(32, int(max_tokens or LOCAL_MAX_NEW_TOKENS))
    max_new_tokens = min(max_new_tokens, max(64, LOCAL_MAX_CONTEXT // 2))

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
    state = _load_state()
    adapter = select_adapter()
    if adapter is None:
        raise LocalModelError("Không còn adapter nào trong models/.")

    from transformers import TextIteratorStreamer

    max_new_tokens = max(32, int(max_tokens or LOCAL_MAX_NEW_TOKENS))
    max_new_tokens = min(max_new_tokens, max(64, LOCAL_MAX_CONTEXT // 2))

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


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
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
