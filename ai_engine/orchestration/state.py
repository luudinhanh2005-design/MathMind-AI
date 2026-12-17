"""State cho LangGraph orchestration."""

from __future__ import annotations

from typing import Any, TypedDict


class MathState(TypedDict, total=False):
    # Input
    question: str
    normalized_question: str
    mode: str
    use_rag: bool
    use_cache: bool
    user_confirmed_cloud: bool
    temperature: float | None
    max_tokens: int | None

    # Analysis
    difficulty: str
    question_type: str
    geometry_3d: bool
    retrieved_documents: list[Any]
    retrieval_info: dict[str, Any]
    tool_result: dict[str, Any] | None
    geometry_problem: dict[str, Any] | None
    geometry_solution: dict[str, Any] | None
    geometry_verification: dict[str, Any] | None
    rag_gate_dropped: bool

    # Local
    local_attempts: int
    local_payload: dict[str, Any] | None
    local_verification: dict[str, Any] | None
    local_evaluation: dict[str, Any] | None
    local_error: str
    local_error_kind: str
    local_cache_hit: bool

    # Retry
    retry_count: int

    # Cloud
    fallback_decision: dict[str, Any] | None
    fallback_reason: str
    cloud_payload: dict[str, Any] | None
    cloud_verification: dict[str, Any] | None
    cloud_evaluation: dict[str, Any] | None
    cloud_error: str
    cloud_skipped: str

    # Final
    final_payload: dict[str, Any] | None
    final_answer: str
    provider_used: str
    model_used: str
    model_source: str
    inference_device: str
    fallback_used: bool
    execution_status: str
    error: str
    evaluation: dict[str, Any] | None
    timings: dict[str, Any]
    nodes_executed: list[str]
    response: dict[str, Any]
