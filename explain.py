"""Viết lại lời giải theo hướng sư phạm (explanation mode)."""

from __future__ import annotations

import router
from config import MAX_OUTPUT_TOKENS
from prompts import build_explanation_messages


def explain_solution(
    question: str,
    solution: str,
    providers: list[str] | None = None,
    model: str | None = None,
    use_cache: bool = True,
    max_tokens: int = MAX_OUTPUT_TOKENS,
) -> dict:
    """Trả về {"text", "provider", "model", "cached"}."""
    messages = build_explanation_messages(question, solution)
    result = router.generate(
        messages,
        providers=providers,
        model=model,
        temperature=0.2,
        max_tokens=max_tokens,
        use_cache=use_cache,
    )
    return {
        "text": result.text.strip(),
        "provider": result.provider,
        "model": result.model,
        "cached": result.cached,
    }
