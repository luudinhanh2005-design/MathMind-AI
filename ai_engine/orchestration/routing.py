"""Chọn nhánh orchestration."""

from __future__ import annotations

from typing import Any

from ai_engine.verification.answer_evaluator import (
    NEED_CLOUD_FALLBACK,
    NEED_RETRY,
    PASS,
)


def should_retry(state: dict[str, Any]) -> bool:
    return (
        not state.get("local_error")
        and (state.get("local_evaluation") or {}).get("status") == NEED_RETRY
        and int(state.get("retry_count", 0)) < 1
    )


def should_fallback(state: dict[str, Any]) -> bool:
    evaluation = state.get("local_evaluation") or {}
    return (
        bool(state.get("local_error"))
        or evaluation.get("status") == NEED_CLOUD_FALLBACK
    )


def accepted(state: dict[str, Any]) -> bool:
    evaluation = state.get("local_evaluation") or {}
    return evaluation.get("status") == PASS


__all__ = ["should_retry", "should_fallback", "accepted", "PASS", "NEED_RETRY", "NEED_CLOUD_FALLBACK"]
