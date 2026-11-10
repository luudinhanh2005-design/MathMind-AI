"""AI Engine wrapper xung quanh RAGPipeline (core logic từ CLI).

Module này điều phối:
- Phân loại độ khó (difficulty_model)
- Retrieval qua rag_pipeline
- Gọi LLM qua router
- Kiểm chứng qua verifier
- Vẽ hình qua geometry_pipeline (on-demand)
- Giải thích qua explain
- Giới hạn tải đồng thời + deadline queue
"""

from __future__ import annotations

import importlib
import sys
import threading
import time
from pathlib import Path
from typing import Any, Optional

# Đảm bảo có thể import các module core từ thư mục gốc project
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import router  # noqa: E402

# Import config từ project root (không bị ảnh hưởng bởi app.core.config đã cache)
_project_config = importlib.import_module("config")
setup_utf8 = _project_config.setup_utf8
classify_difficulty = _project_config.classify_difficulty
runtime_config = _project_config.runtime_config
TOP_K = _project_config.TOP_K
MAX_OUTPUT_TOKENS = _project_config.MAX_OUTPUT_TOKENS
SOLVE_MAX_CONCURRENCY = _project_config.SOLVE_MAX_CONCURRENCY
SOLVE_QUEUE_TIMEOUT_S = _project_config.SOLVE_QUEUE_TIMEOUT_S

from rag_pipeline import RAGPipeline  # noqa: E402
from verifier import verify_answer, VerificationResult  # noqa: E402

# Singleton pipeline để tránh load FAISS/embedding nhiều lần
_pipeline: Optional[RAGPipeline] = None
_solve_semaphore = threading.BoundedSemaphore(SOLVE_MAX_CONCURRENCY)


class SolverOverloadedError(RuntimeError):
    """Hết chỗ chạy đồng thời; API trả 429 thay vì để client chờ vô hạn."""


def get_pipeline() -> RAGPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RAGPipeline()
    return _pipeline


def warmup_pipeline() -> None:
    """Nạp pipeline lúc startup (chạy nền) để request đầu tiên không bị chậm.

    Tạo pipeline thôi chưa đủ: retriever chỉ load FAISS/embedding ở lần
    retrieve đầu tiên, nên bắn một query nhẹ để đưa mô hình vào bộ nhớ.
    """
    try:
        pipeline = get_pipeline()
    except Exception:  # noqa: BLE001 - warmup lỗi không làm hỏng app
        return
    try:
        pipeline.retriever.retrieve("khởi động mô hình", top_k=1)
    except Exception:  # noqa: BLE001 - FAISS/model chưa sẵn sàng vẫn bỏ qua
        pass


def acquire_solve_slot(timeout_s: float | None = None) -> tuple[bool, float]:
    """Thử lấy một slot giải toán. Trả về (thành công, thời gian chờ ms)."""
    started = time.perf_counter()
    if timeout_s is None:
        timeout_s = SOLVE_QUEUE_TIMEOUT_S
    ok = _solve_semaphore.acquire(timeout=timeout_s)
    return ok, round((time.perf_counter() - started) * 1000, 1)


def release_solve_slot() -> None:
    try:
        _solve_semaphore.release()
    except ValueError:  # giải phóng quá nhiều: bỏ qua
        pass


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
    draw: bool = False,
    explain: bool = False,
    mode: str = "solve",
    user_id: Optional[int] = None,
) -> dict:
    """Giải một bài toán toán học, trả về dict tương tự RAGAnswer.to_dict()."""
    started = time.perf_counter()
    ok, queue_ms = acquire_solve_slot()
    if not ok:
        raise SolverOverloadedError(
            "Hệ thống đang xử lý quá nhiều yêu cầu. Vui lòng thử lại sau ít giây."
        )
    try:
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
            # no_llm=False có nghĩa "theo cấu hình .env", KHÔNG phải tắt fallback.
            retrieval_only=True if no_llm else None,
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

        payload = result.to_dict()
        timings = dict(payload.get("timings") or {})
        timings["queue_ms"] = queue_ms
        timings["total_ms"] = timings.get("total_ms") or round(
            (time.perf_counter() - started) * 1000, 1
        )
        payload["timings"] = timings
        return payload
    finally:
        release_solve_slot()


def solve_math_stream(
    *,
    question: str,
    use_rag: bool = True,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    reasoning_effort: Optional[str] = None,
    mode: str = "solve",
):
    """Generator phát các event stream (stage/sources/delta/verification/done).

    Caller chịu trách nhiệm lấy/nhả solve slot và bắt SolverOverloadedError.
    """
    pipeline = get_pipeline()
    providers = [p.strip() for p in provider.split(",")] if provider else None
    return pipeline.answer_stream(
        question,
        top_k=TOP_K,
        use_rag=use_rag,
        providers=providers,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        reasoning_effort=reasoning_effort,
        source="api",
        mode=mode,
    )


def quick_text(
    user_prompt: str,
    *,
    system: str,
    temperature: float = 0.2,
    max_tokens: int | None = None,
    use_cache: bool = True,
    providers: Optional[list[str]] = None,
    model: Optional[str] = None,
) -> dict:
    """Gọi LLM cho tác vụ hỗ trợ (sinh đề, chấm bài, kiểm lỗi) — bỏ qua
    retrieval/verify/hình, tránh làm chậm và thay đổi đầu ra của pipeline."""
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_prompt},
    ]
    try:
        result = router.generate(
            messages,
            providers=providers,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens or MAX_OUTPUT_TOKENS // 2,
            use_cache=use_cache,
        )
    except router.AllProvidersFailed as error:
        return {
            "text": "",
            "provider": "none",
            "model": "",
            "cached": False,
            "error": str(error),
        }
    return {
        "text": result.text,
        "provider": result.provider,
        "model": result.model,
        "cached": result.cached,
        "error": "",
    }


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
