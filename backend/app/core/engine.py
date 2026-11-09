"""AI Engine wrapper xung quanh RAGPipeline (core logic từ CLI).

Module này điều phối:
- Phân loại độ khó (difficulty_model)
- Retrieval qua rag_pipeline
- Gọi LLM qua router
- Kiểm chứng qua verifier
- Vẽ hình qua geometry_pipeline
- Giải thích qua explain
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any, Optional

# Đảm bảo có thể import các module core từ thư mục gốc project
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Import config từ project root (không bị ảnh hưởng bởi app.core.config đã cache)
_project_config = importlib.import_module("config")
setup_utf8 = _project_config.setup_utf8
classify_difficulty = _project_config.classify_difficulty
runtime_config = _project_config.runtime_config
TOP_K = _project_config.TOP_K

from rag_pipeline import RAGPipeline  # noqa: E402
from verifier import verify_answer, VerificationResult  # noqa: E402

# Singleton pipeline để tránh load FAISS/embedding nhiều lần
_pipeline: Optional[RAGPipeline] = None


def get_pipeline() -> RAGPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline()
    return _pipeline


def solve_math(
    *,
    question: str,
    use_rag: bool = True,
    use_cache: bool = True,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    reasoning_effort: Optional[str] = None,
    self_consistency: Optional[bool] = None,
    no_llm: bool = False,
    draw: bool = True,
    explain: bool = False,
    mode: str = "solve",
    user_id: Optional[int] = None,
) -> dict:
    """Giải một bài toán toán học, trả về dict tương tự RAGAnswer.to_dict()."""
    pipeline = get_pipeline()
    providers = [p.strip() for p in provider.split(",")] if provider else None

    result = pipeline.answer(
        question,
        top_k=TOP_K,
        use_rag=use_rag,
        use_cache=use_cache,
        providers=providers,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        draw=draw,
        reasoning_effort=reasoning_effort,
        self_consistency=self_consistency,
        retrieval_only=no_llm,
        mode=mode,
    )

    # Nếu người dùng yêu cầu giải thích và không phải retrieval-only
    if explain and result.provider != "retrieval":
        try:
            from explain import explain_solution  # noqa: E402

            explanation_result = explain_solution(
                question,
                result.answer,
                providers=providers,
                model=model,
                use_cache=use_cache,
                max_tokens=max_tokens or 3000,
            )
            result.explanation = explanation_result.get("text", "")
        except Exception:  # noqa: BLE001 - không làm hỏng câu trả lời chính
            result.explanation = ""

    return result.to_dict()


def verify_math_answer(*, question: str, final_answer: str) -> dict:
    """Kiểm chứng đáp án bằng SymPy verifier."""
    result = verify_answer(question, "", final_answer)
    return {
        "status": result.status,
        "method": result.method,
        "detail": result.detail,
        "retried": result.retried,
    }


def get_engine_config() -> dict:
    """Trả về cấu hình hiệu lực của engine (từ backend config)."""
    from app.core.config import (
        LLM_PROVIDER, LLM_FALLBACKS, PROVIDER_MODELS, TOP_K as BK_TOP_K,
        MIN_SCORE, MAX_CONTEXT_CHARS, MAX_CONTEXT_CHARS_HARD,
        HARD_PROVIDERS, REASONING_EFFORT, REASONING_EFFORT_HARD,
        SELF_CONSISTENCY, SELF_CONSISTENCY_N, SELF_CONSISTENCY_AUTO_HARD,
        VERIFY_ENABLED, VERIFY_TIMEOUT, RETRIEVAL_ONLY, AUTO_PROVIDER_ORDER,
    )
    return {
        "provider": LLM_PROVIDER,
        "fallbacks": LLM_FALLBACKS,
        "models": PROVIDER_MODELS,
        "top_k": BK_TOP_K,
        "top_k_max": 16,
        "min_score": MIN_SCORE,
        "max_context_chars": MAX_CONTEXT_CHARS,
        "max_context_chars_hard": MAX_CONTEXT_CHARS_HARD,
        "hard_providers": HARD_PROVIDERS,
        "reasoning_effort": REASONING_EFFORT or "auto (không gửi tham số)",
        "reasoning_effort_hard": REASONING_EFFORT_HARD or "off",
        "self_consistency": bool(SELF_CONSISTENCY),
        "self_consistency_n": SELF_CONSISTENCY_N,
        "self_consistency_auto_hard": bool(SELF_CONSISTENCY_AUTO_HARD),
        "verify_enabled": bool(VERIFY_ENABLED),
        "verify_timeout": VERIFY_TIMEOUT,
        "retrieval_only": RETRIEVAL_ONLY,
        "auto_provider_order": AUTO_PROVIDER_ORDER,
    }
