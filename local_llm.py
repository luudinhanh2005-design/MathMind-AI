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
import sys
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
    local_base_dir = None
    if adapter is not None and base is not None:
        local_base_dir = MODELS_DIR / _slugify(base.value)
    return {
        "models_dir": str(MODELS_DIR),
        "adapters": [item.name for item in adapters],
        "selected": adapter.name if adapter is not None else None,
        "base": base.value if base is not None else None,
        "base_is_local": base.is_local if base is not None else False,
        "base_missing": (
            missing_weight_files(local_base_dir)
            if local_base_dir is not None and local_base_dir.is_dir()
            else []
        ),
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


def _resolve_max_new_tokens(max_tokens: int | None) -> int:
    """Giới hạn token sinh ra: ``LOCAL_MAX_NEW_TOKENS`` là **cap cứng**.

    Engine có thể xin 1800 token; trên máy chậm (~0.4-1.3s/token) thì đó là
    hàng chục phút, nên luôn kẹp theo cấu hình trong ``.env``.
    """
    ceiling = max(32, int(LOCAL_MAX_NEW_TOKENS))
    requested = int(max_tokens) if max_tokens else ceiling
    return max(32, min(requested, ceiling))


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

    max_new_tokens = _resolve_max_new_tokens(max_tokens)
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

    max_new_tokens = _resolve_max_new_tokens(max_tokens)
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
