"""Guardrails cho AI Tutor (kiểm tra phạm vi câu hỏi trước khi gọi LLM)."""

from ai_engine.guardrails.scope import (
    MATH,
    NEEDS_CLARIFICATION,
    NON_MATH,
    ScopeDecision,
    build_blocked_payload,
    classify_scope,
)

__all__ = [
    "MATH",
    "NEEDS_CLARIFICATION",
    "NON_MATH",
    "ScopeDecision",
    "build_blocked_payload",
    "classify_scope",
]
