"""Router gọi LLM: thử các provider free tier theo thứ tự, tự fallback khi
lỗi/hết quota, có cache.

Thứ tự mặc định khi ``LLM_PROVIDER=auto``: groq → gemini → openrouter →
mistral → cloudflare → qwen → ollama (cấu hình bằng ``AUTO_PROVIDER_ORDER``).

Chạy thử:
    python router.py --prompt "Giải phương trình x^2 - 5x + 6 = 0"
    python router.py --quota
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass, field

import cache as cache_module
import quota
from config import (
    AUTO_PROVIDER_ORDER,
    CACHE_ENABLED,
    CIRCUIT_BREAKER_S,
    LLM_FALLBACKS,
    LLM_MAX_RETRIES,
    LLM_PROVIDER,
    MAX_OUTPUT_TOKENS,
    MAX_TRUNCATION_TOKENS,
    REASONING_EFFORT,
    TEMPERATURE,
    setup_utf8,
)
from llm_client import (
    SUPPORTED_PROVIDERS,
    ChatResult,
    ProviderError,
    chat,
    is_configured,
    resolve_model,
    stream_chat,
)


@dataclass
class RouteResult:
    text: str
    provider: str
    model: str
    cached: bool = False
    truncated: bool = False
    attempts: list[dict] = field(default_factory=list)
    usage: dict = field(default_factory=dict)
    latency: float = 0.0


class AllProvidersFailed(RuntimeError):
    def __init__(self, attempts: list[dict]):
        self.attempts = attempts
        details = "; ".join(
            f"{item['provider']}: {item.get('error', item['status'])}"
            for item in attempts
        )
        super().__init__(f"Tất cả provider đều thất bại. {details}")


_default_cache = cache_module.ResponseCache()


def _elapsed_ms(started: float) -> float:
    """Số ms từ thời điểm ``started`` đến lúc gọi (dùng cho attempt log)."""
    return round((time.perf_counter() - started) * 1000, 1)


def provider_order(providers: list[str] | None = None) -> list[str]:
    if providers:
        candidates = providers
    elif str(LLM_PROVIDER).strip().lower() == "auto":
        # Chế độ auto: thử các provider free tier mạnh/nhanh trước, sau đó mới
        # đến danh sách fallback cấu hình thêm. Router vẫn tự bỏ qua provider
        # chưa có key hoặc đã hết quota.
        candidates = [*AUTO_PROVIDER_ORDER, *LLM_FALLBACKS]
    else:
        candidates = [LLM_PROVIDER, *LLM_FALLBACKS]

    order: list[str] = []
    for name in candidates:
        name = name.strip().lower()
        if name and name in SUPPORTED_PROVIDERS and name not in order:
            order.append(name)
    return order


def provider_status() -> list[dict]:
    """Trạng thái từng provider: có key chưa, quota còn lại bao nhiêu."""
    result: list[dict] = []
    for name in provider_order():
        result.append(
            {
                "provider": name,
                "model": resolve_model(name, None),
                "configured": is_configured(name),
                "remaining": quota.remaining(name),
                "limit": quota.limit_for(name),
            }
        )
    return result


def generate(
    messages: list[dict],
    providers: list[str] | None = None,
    model: str | None = None,
    temperature: float = TEMPERATURE,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    use_cache: bool = CACHE_ENABLED,
    verbose: bool = False,
    reasoning_effort: str | None = None,
) -> RouteResult:
    started_total = time.perf_counter()
    attempts: list[dict] = []
    order = provider_order(providers)
    if not order:
        raise AllProvidersFailed(
            [{"provider": "none", "status": "error", "error": "Không có provider hợp lệ"}]
        )

    for provider in order:
        attempt_started = time.perf_counter()
        chosen_model = resolve_model(provider, model)
        attempt = {"provider": provider, "model": chosen_model, "status": "pending", "latency_ms": 0.0}
        attempts.append(attempt)

        if not is_configured(provider):
            attempt.update(status="skipped", error="chưa có API key", latency_ms=_elapsed_ms(attempt_started))
            continue

        if not quota.is_available(provider):
            attempt.update(status="skipped", error="hết quota ngày (client-side)", latency_ms=_elapsed_ms(attempt_started))
            continue

        cache_key = _default_cache.key_for(
            provider,
            chosen_model,
            messages,
            temperature,
            max_tokens,
            reasoning_effort,
        )
        if use_cache:
            cached = _default_cache.get(cache_key)
            # Bỏ qua cache cũ bị cắt để có cơ hội sinh lại đầy đủ.
            if cached and cached.get("finish_reason") != "length":
                attempt.update(status="cached")
                if verbose:
                    print(f"[router] cache hit: {provider}/{chosen_model}")
                return RouteResult(
                    text=cached["text"],
                    provider=provider,
                    model=cached.get("model", chosen_model),
                    cached=True,
                    attempts=attempts,
                    usage=cached.get("usage") or {},
                    latency=0.0,
                )

        result: ChatResult | None = None
        effective_max_tokens = max_tokens
        for retry in range(LLM_MAX_RETRIES + 1):
            try:
                result = chat(
                    provider,
                    messages,
                    model=chosen_model,
                    temperature=temperature,
                    max_tokens=effective_max_tokens,
                    reasoning_effort=reasoning_effort,
                )
                # Output bị cắt vì hết token: thử lại với giới hạn cao hơn.
                if result.finish_reason == "length" and retry < LLM_MAX_RETRIES:
                    effective_max_tokens = min(
                        effective_max_tokens * 2, MAX_TRUNCATION_TOKENS
                    )
                    attempt["max_tokens"] = effective_max_tokens
                    if verbose:
                        print(
                            f"[router] {provider} output bị cắt, thử lại với "
                            f"max_tokens={effective_max_tokens}"
                        )
                    continue
                break
            except ProviderError as error:
                retryable = error.kind in {"connection", "timeout", "api_error"}
                if retryable and retry < LLM_MAX_RETRIES:
                    if verbose:
                        print(f"[router] {provider} lỗi {error.kind}, thử lại...")
                    time.sleep(min(2**retry, 4))
                    continue

                if error.kind in {"connection", "timeout"}:
                    # Circuit breaker: tạm bỏ provider để request kế tiếp
                    # không phải chờ hết timeout mới fallback.
                    quota.mark_degraded(provider, CIRCUIT_BREAKER_S)
                if error.kind == "rate_limit":
                    # 429 theo ngày -> tạm bỏ provider; 429 theo phút -> chỉ đếm
                    # và fallback cho request hiện tại, lần sau vẫn thử lại.
                    message = error.message.lower()
                    daily = any(
                        marker in message
                        for marker in ("per day", "daily", "tpd", "tokens per day")
                    )
                    if daily:
                        quota.mark_exhausted(provider)
                    else:
                        quota.increment(provider)
                attempt.update(status="failed", error=f"{error.kind}: {error.message}")
                if verbose:
                    print(f"[router] {provider} thất bại: {error.kind}")
                break

        if result is None:
            attempt["latency_ms"] = _elapsed_ms(attempt_started)
            continue

        quota.increment(provider)
        truncated = result.finish_reason == "length"
        attempt.update(status="truncated" if truncated else "ok", latency_ms=_elapsed_ms(attempt_started))
        attempt["max_tokens"] = effective_max_tokens

        if use_cache:
            _default_cache.set(
                cache_key,
                {
                    "text": result.text,
                    "model": result.model,
                    "provider": result.provider,
                    "usage": result.usage,
                    "finish_reason": result.finish_reason,
                    "reasoning_effort": reasoning_effort,
                },
            )

        return RouteResult(
            text=result.text,
            provider=result.provider,
            model=result.model,
            cached=False,
            truncated=truncated,
            attempts=attempts,
            usage=result.usage,
            latency=round(time.perf_counter() - started_total, 2),
        )

    raise AllProvidersFailed(attempts)


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Kiểm tra router LLM")
    parser.add_argument("--prompt", type=str, help="Prompt người dùng")
    parser.add_argument("--system", type=str, default="Bạn là trợ lý toán học.")
    parser.add_argument("--providers", type=str, default="", help="Ví dụ: groq,qwen")
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--temperature", type=float, default=TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=MAX_OUTPUT_TOKENS)
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--quota", action="store_true", help="In tình trạng quota")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    if args.quota or not args.prompt:
        import json

        print(json.dumps(quota.snapshot(), ensure_ascii=False, indent=2))
        return

    providers = [item for item in args.providers.split(",") if item.strip()] or None
    messages = [
        {"role": "system", "content": args.system},
        {"role": "user", "content": args.prompt},
    ]
    try:
        result = generate(
            messages,
            providers=providers,
            model=args.model,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            use_cache=not args.no_cache,
            verbose=args.verbose,
        )
    except AllProvidersFailed as error:
        print(f"LỖI: {error}")
        print("\nGợi ý: copy .env.example -> .env và điền GROQ_API_KEY.")
        return

    print(f"Provider: {result.provider} | Model: {result.model} | Cache: {result.cached}")
    print("-" * 60)
    print(result.text)


def generate_stream(
    messages: list[dict],
    providers: list[str] | None = None,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    reasoning_effort: str | None = None,
):
    """Stream từng delta text từ provider đầu tiên còn quota/key.

    Chiến lược fallback: thử mở stream và đọc **delta đầu tiên**; nếu lỗi,
    nhảy sang provider kế tiếp. Khi đã có delta thì cam kết provider đó: lỗi
    giữa chừng sẽ phát event ``error`` và dừng, thay vì trộn nội dung của hai
    provider.

    Event trả về (plain dict):

    - ``{"type": "meta", "provider", "model", "latency"}``
    - ``{"type": "delta", "text"}``
    - ``{"type": "error", "error", "kind", "provider"}``
    - ``{"type": "done", "provider", "model", "latency", "attempts"}``
    """
    order = provider_order(providers)
    attempts: list[dict] = []
    started_total = time.perf_counter()
    if not order:
        raise AllProvidersFailed(
            [{"provider": "none", "status": "error", "error": "Không có provider hợp lệ"}]
        )

    for provider in order:
        attempt_started = time.perf_counter()
        chosen_model = resolve_model(provider, model)
        attempt = {"provider": provider, "model": chosen_model, "status": "pending", "latency_ms": 0.0}
        attempts.append(attempt)

        if not is_configured(provider):
            attempt.update(status="skipped", error="chưa có API key", latency_ms=_elapsed_ms(attempt_started))
            continue
        if not quota.is_available(provider):
            attempt.update(status="skipped", error="hết quota ngày (client-side)", latency_ms=_elapsed_ms(attempt_started))
            continue

        started = time.perf_counter()
        try:
            stream = stream_chat(
                provider,
                messages,
                model=chosen_model,
                temperature=TEMPERATURE if temperature is None else temperature,
                max_tokens=MAX_OUTPUT_TOKENS if max_tokens is None else max_tokens,
                reasoning_effort=reasoning_effort,
            )
            first = next(stream, None)
        except ProviderError as error:
            attempt.update(status="failed", error=f"{error.kind}: {error.message}", latency_ms=_elapsed_ms(attempt_started))
            if error.kind in {"connection", "timeout"}:
                quota.mark_degraded(provider, CIRCUIT_BREAKER_S)
            message = str(error.message).lower()
            daily = any(
                marker in message
                for marker in ("per day", "daily", "tpd", "tokens per day")
            )
            if error.kind == "rate_limit" and daily:
                quota.mark_exhausted(provider)
            elif error.kind == "rate_limit":
                quota.increment(provider)
            continue
        except Exception as error:  # noqa: BLE001 - fallback provider kế tiếp
            attempt.update(status="failed", error=f"unknown: {error}", latency_ms=_elapsed_ms(attempt_started))
            continue

        if first is None:
            attempt.update(status="failed", error="empty_response", latency_ms=_elapsed_ms(attempt_started))
            continue

        quota.increment(provider)
        attempt.update(status="ok", latency_ms=_elapsed_ms(attempt_started))
        yield {
            "type": "meta",
            "provider": provider,
            "model": chosen_model,
            "latency": round(time.perf_counter() - started, 2),
        }
        yield {"type": "delta", "text": first}

        try:
            for delta in stream:
                if delta:
                    yield {"type": "delta", "text": delta}
        except ProviderError as error:
            attempt.update(status="interrupted", error=f"{error.kind}: {error.message}")
            yield {
                "type": "error",
                "error": error.message,
                "kind": error.kind,
                "provider": provider,
            }
            return
        except Exception as error:  # noqa: BLE001 - không che lỗi, chỉ dừng stream
            attempt.update(status="interrupted", error=str(error))
            yield {
                "type": "error",
                "error": str(error),
                "kind": "unknown",
                "provider": provider,
            }
            return

        yield {
            "type": "done",
            "provider": provider,
            "model": chosen_model,
            "latency": round(time.perf_counter() - started, 2),
            "attempts": attempts,
        }
        return

    raise AllProvidersFailed(attempts)


if __name__ == "__main__":
    main()
