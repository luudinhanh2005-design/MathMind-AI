"""Client OpenAI-compatible cho các provider free tier.

Provider mặc định: Groq; fallback: Gemini, OpenRouter, Mistral, Cloudflare
Workers AI, Qwen (DashScope), Ollama. Không phụ thuộc LangChain.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    RateLimitError,
)

from config import (
    CLOUDFLARE_ACCOUNT_ID,
    LLM_MODEL,
    MAX_OUTPUT_TOKENS,
    MAX_TRUNCATION_TOKENS,
    PROVIDER_BASE_URLS,
    PROVIDER_KEYS,
    PROVIDER_MODELS,
    PROVIDER_TIMEOUT,
    REASONING_EFFORT,
    TEMPERATURE,
)

SUPPORTED_PROVIDERS = (
    "groq",
    "qwen",
    "openrouter",
    "ollama",
    "gemini",
    "mistral",
    "cloudflare",
    "local",
)


@dataclass
class ChatResult:
    text: str
    provider: str
    model: str
    latency: float = 0.0
    usage: dict = field(default_factory=dict)
    finish_reason: str = ""


class ProviderError(RuntimeError):
    """Lỗi từ một provider, kèm loại lỗi để router quyết định fallback."""

    def __init__(self, provider: str, kind: str, message: str):
        super().__init__(f"[{provider}:{kind}] {message}")
        self.provider = provider
        self.kind = kind
        self.message = message


_clients: dict[str, OpenAI] = {}


def is_configured(provider: str) -> bool:
    if provider not in SUPPORTED_PROVIDERS:
        return False
    if provider == "local":
        # Chỉ coi là sẵn sàng khi có adapter + đủ thư viện + base nằm sẵn trên đĩa.
        from local_llm import is_available

        return is_available()
    if provider == "ollama":
        return True  # kiểm tra thực tế khi gọi
    if provider == "cloudflare":
        # Workers AI cần cả token lẫn Account ID.
        return bool(PROVIDER_KEYS.get("cloudflare")) and bool(CLOUDFLARE_ACCOUNT_ID)
    return bool(PROVIDER_KEYS.get(provider))


def resolve_model(provider: str, override: str | None = None) -> str:
    if override:
        return override
    if provider == "local":
        from local_llm import model_name

        return model_name()
    if provider == "groq" and LLM_MODEL:
        return LLM_MODEL
    return PROVIDER_MODELS.get(provider, "")


def get_client(provider: str) -> OpenAI:
    if provider not in SUPPORTED_PROVIDERS:
        raise ProviderError(provider, "unsupported", "Provider không được hỗ trợ")
    if not is_configured(provider):
        if provider == "cloudflare":
            raise ProviderError(
                provider,
                "missing_key",
                "Chưa cấu hình CLOUDFLARE_API_TOKEN hoặc CLOUDFLARE_ACCOUNT_ID",
            )
        raise ProviderError(provider, "missing_key", "Chưa cấu hình API key")

    base_url = PROVIDER_BASE_URLS.get(provider, "")
    if not base_url:
        raise ProviderError(
            provider,
            "missing_base_url",
            f"Provider {provider} chưa có base URL (kiểm tra .env)",
        )
    api_key = PROVIDER_KEYS[provider] or "missing"

    if provider not in _clients:
        _clients[provider] = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=PROVIDER_TIMEOUT,
            max_retries=0,  # router tự retry để kiểm soát fallback
        )
    return _clients[provider]


def _classify_error(error: Exception) -> str:
    if isinstance(error, RateLimitError):
        return "rate_limit"
    if isinstance(error, AuthenticationError):
        return "auth"
    if isinstance(error, APITimeoutError):
        return "timeout"
    if isinstance(error, APIConnectionError):
        return "connection"
    if isinstance(error, NotFoundError):
        return "model_not_found"
    if isinstance(error, BadRequestError):
        message = str(error).lower()
        if "model" in message and ("not found" in message or "does not exist" in message):
            return "model_not_found"
        return "bad_request"
    if isinstance(error, APIError):
        return "api_error"
    return "unknown"


def chat(
    provider: str,
    messages: list[dict],
    model: str | None = None,
    temperature: float = TEMPERATURE,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    timeout: float | None = None,
    reasoning_effort: str | None = None,
) -> ChatResult:
    """Gọi một provider và trả về câu trả lời dạng text."""
    chosen_model = resolve_model(provider, model)
    if not chosen_model:
        raise ProviderError(provider, "unconfigured", "Chưa có model cho provider")

    if provider == "local":
        from local_llm import LocalModelError
        from local_llm import generate as local_generate

        started = time.perf_counter()
        try:
            output = local_generate(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except LocalModelError as error:
            raise ProviderError(provider, "local_error", str(error)) from error
        except Exception as error:  # noqa: BLE001 - lỗi runtime/VRAM/OOM
            raise ProviderError(provider, "local_error", str(error)) from error
        return ChatResult(
            text=output.text,
            provider=provider,
            model=output.model or chosen_model,
            latency=time.perf_counter() - started,
            usage=output.usage,
            finish_reason=output.finish_reason,
        )

    client = get_client(provider)
    started = time.perf_counter()
    try:
        create_kwargs = {
            "model": chosen_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "timeout": timeout or PROVIDER_TIMEOUT,
        }
        # Groq hỗ trợ reasoning_effort cho model reasoning (gpt-oss...).
        if reasoning_effort and provider == "groq":
            create_kwargs["reasoning_effort"] = reasoning_effort
        response = client.chat.completions.create(**create_kwargs)
    except Exception as error:  # noqa: BLE001 - chuyển thành ProviderError
        raise ProviderError(provider, _classify_error(error), str(error)) from error

    latency = time.perf_counter() - started
    if not getattr(response, "choices", None):
        raise ProviderError(provider, "empty_response", "Provider không trả về lựa chọn nào")

    choice = response.choices[0]
    finish_reason = getattr(choice, "finish_reason", "") or ""
    message = choice.message
    text = (getattr(message, "content", None) or "").strip()
    if not text:
        # Một số model reasoning trả nội dung ở reasoning/reasoning_content.
        text = (
            getattr(message, "reasoning_content", None)
            or getattr(message, "reasoning", None)
            or ""
        ).strip()
    if not text:
        raise ProviderError(provider, "empty_response", "Nội dung trả về rỗng")

    usage = {}
    if getattr(response, "usage", None) is not None:
        usage = {
            "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
            "completion_tokens": getattr(response.usage, "completion_tokens", 0),
            "total_tokens": getattr(response.usage, "total_tokens", 0),
        }

    return ChatResult(
        text=text,
        provider=provider,
        model=chosen_model,
        latency=latency,
        usage=usage,
        finish_reason=finish_reason,
    )


def stream_chat(
    provider: str,
    messages: list[dict],
    model: str | None = None,
    temperature: float = TEMPERATURE,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    timeout: float | None = None,
    reasoning_effort: str | None = None,
):
    """Gọi một provider theo chế độ **stream**, yield từng delta text."""
    chosen_model = resolve_model(provider, model)
    if not chosen_model:
        raise ProviderError(provider, "unconfigured", "Chưa có model cho provider")

    if provider == "local":
        from local_llm import LocalModelError
        from local_llm import stream as local_stream

        try:
            yield from local_stream(
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except LocalModelError as error:
            raise ProviderError(provider, "local_error", str(error)) from error
        except Exception as error:  # noqa: BLE001 - lỗi runtime/VRAM/OOM
            raise ProviderError(provider, "local_error", str(error)) from error
        return

    client = get_client(provider)
    create_kwargs = {
        "model": chosen_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "timeout": timeout or PROVIDER_TIMEOUT,
        "stream": True,
    }
    # Groq hỗ trợ reasoning_effort cho model reasoning (gpt-oss...).
    if reasoning_effort and provider == "groq":
        create_kwargs["reasoning_effort"] = reasoning_effort

    try:
        stream = client.chat.completions.create(**create_kwargs)
        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta is not None else None
            if content:
                yield content
    except Exception as error:  # noqa: BLE001 - chuyển thành ProviderError
        raise ProviderError(provider, _classify_error(error), str(error)) from error
