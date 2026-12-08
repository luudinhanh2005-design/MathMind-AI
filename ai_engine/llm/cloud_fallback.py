"""Cloud LLM fallback có điều kiện và minh bạch.

Nguyên tắc:
- Local Qwen3-4B luôn được thử trước.
- Chỉ gọi cloud khi evaluator kết luận local không đạt VÀ cấu hình cho phép.
- LOCAL_ONLY tuyệt đối không gọi cloud.
- Lỗi local server không mặc định bị coi là "model không giải được".
- Không trả API key ra ngoài, không log key.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from ai_engine.settings import Settings, get_settings

logger = logging.getLogger(__name__)

CLOUD_PROVIDERS = (
    "groq",
    "gemini",
    "openrouter",
    "mistral",
    "cloudflare",
    "qwen",
)

FALLBACK_REASONS = {
    "low_confidence",
    "verification_failed",
    "missing_answer",
    "local_capability",
    "retry_exhausted",
}


@dataclass
class FallbackDecision:
    allowed: bool
    reason: str
    detail: str
    requires_confirmation: bool = False
    providers: list[str] = field(default_factory=list)
    model: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "detail": self.detail,
            "requires_confirmation": self.requires_confirmation,
            "providers": self.providers,
            "model": self.model,
        }


def _configured_cloud() -> list[str]:
    try:
        from llm_client import is_configured
    except Exception:  # noqa: BLE001
        return []
    result = []
    for provider in CLOUD_PROVIDERS:
        try:
            if is_configured(provider):
                result.append(provider)
        except Exception:  # noqa: BLE001
            continue
    return result


def _provider_models(providers: list[str]) -> dict[str, str]:
    try:
        from llm_client import resolve_model
    except Exception:  # noqa: BLE001
        return {}
    result: dict[str, str] = {}
    for provider in providers:
        try:
            result[provider] = resolve_model(provider)
        except Exception:  # noqa: BLE001
            result[provider] = ""
    return result


def decide(
    *,
    reason: str,
    local_attempts: int = 0,
    user_confirmed: bool = False,
    local_server_error: bool = False,
    settings: Settings | None = None,
) -> FallbackDecision:
    settings = settings or get_settings()
    reason = str(reason or "low_confidence").strip().lower()
    if reason not in FALLBACK_REASONS and reason != "local_server_error":
        reason = "low_confidence"

    configured = _configured_cloud()
    if settings.local_only:
        return FallbackDecision(False, "local_only", "AI_MODE=local_only: không gửi cloud.")
    if settings.ai_mode == "cloud_fallback_disabled" or not settings.cloud_fallback_enabled:
        return FallbackDecision(
            False,
            "disabled",
            "Cloud fallback đang tắt trong cấu hình.",
        )
    if not configured:
        return FallbackDecision(
            False,
            "no_provider",
            "Chưa có cloud provider nào được cấu hình API key.",
        )
    if local_server_error and not settings.cloud_fallback_on_local_server_error:
        return FallbackDecision(
            False,
            "local_server_error",
            "Local server lỗi; không tự động gửi câu hỏi lên cloud "
            "(CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR=false).",
        )
    if reason == "verification_failed" and not settings.cloud_fallback_on_verification_failure:
        return FallbackDecision(
            False,
            "policy_verification",
            "CLOUD_FALLBACK_ON_VERIFICATION_FAILURE=false.",
        )
    if reason in {"low_confidence", "retry_exhausted"} and not settings.cloud_fallback_on_low_confidence:
        return FallbackDecision(
            False,
            "policy_confidence",
            "CLOUD_FALLBACK_ON_LOW_CONFIDENCE=false.",
        )
    if local_attempts <= 0:
        return FallbackDecision(
            False,
            "local_not_tried",
            "Chưa thử local model nên chưa được phép fallback.",
        )

    confirmation = bool(settings.cloud_fallback_require_confirmation)
    if confirmation and not user_confirmed:
        return FallbackDecision(
            False,
            "confirmation_required",
            "Cần người dùng xác nhận trước khi gửi câu hỏi lên cloud.",
            requires_confirmation=True,
            providers=configured,
            model=_provider_models(configured).get(configured[0], ""),
        )

    return FallbackDecision(
        True,
        reason,
        "Local không đạt tiêu chí; dùng cloud fallback theo cấu hình.",
        requires_confirmation=False,
        providers=configured,
        model=_provider_models(configured).get(configured[0], ""),
    )


def generate(
    messages: list[dict],
    *,
    decision: FallbackDecision,
    temperature: float = 0.2,
    max_tokens: int = 3000,
    use_cache: bool = True,
    model: str | None = None,
) -> Any:
    """Gọi provider cloud đầu tiên khả dụng qua router.

    Không bao giờ gọi provider local ở đây. Trả về ``RouteResult`` của router.
    """
    if not decision.allowed:
        raise PermissionError(decision.detail)
    if not decision.providers:
        raise RuntimeError("Không có cloud provider khả dụng.")
    import router

    attempts = 0
    last_error: Exception | None = None
    for provider in decision.providers:
        attempts += 1
        try:
            started = time.perf_counter()
            result = router.generate(
                messages,
                providers=[provider],
                model=model or decision.model or None,
                temperature=temperature,
                max_tokens=max_tokens,
                use_cache=use_cache,
            )
            logger.info(
                "cloud_fallback provider=%s reason=%s latency=%.2fs",
                provider,
                decision.reason,
                time.perf_counter() - started,
            )
            return result
        except Exception as error:  # noqa: BLE001 - thử provider kế tiếp
            last_error = error
            logger.warning(
                "cloud_fallback provider=%s failed: %s",
                provider,
                type(error).__name__,
            )
            if attempts > 0 and attempts >= max(1, 1):
                continue
    raise RuntimeError(f"Cloud fallback thất bại: {last_error}")


def provider_status() -> list[dict[str, Any]]:
    """Trạng thái cloud (không có key)."""
    configured = _configured_cloud()
    models = _provider_models(configured)
    return [
        {
            "provider": provider,
            "configured": provider in configured,
            "model": models.get(provider, ""),
        }
        for provider in CLOUD_PROVIDERS
    ]
