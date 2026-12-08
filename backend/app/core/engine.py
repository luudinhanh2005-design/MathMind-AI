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
import re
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


def _v2_enabled() -> bool:
    try:
        from ai_engine.settings import get_settings

        return bool(get_settings().orchestrator_enabled)
    except Exception:  # noqa: BLE001 - thiếu package V2: dùng pipeline cũ
        return False


def _scope_block(
    question: str,
    mode: str,
    enforce_scope: bool,
) -> Optional[dict]:
    """Chặn/hỏi lại câu ngoài phạm vi toán *trước* khi lấy slot và gọi LLM.

    Trả ``None`` nếu câu thuộc phạm vi toán (hoặc guard bị tắt). Trả payload
    tương thích ``SolveResponse`` nếu cần chặn. Guard là tất định, không gọi
    local/cloud.
    """
    if not enforce_scope:
        return None
    try:
        from ai_engine.guardrails.scope import build_blocked_payload, classify_scope
    except Exception:  # noqa: BLE001 - thiếu module guardrail: giữ hành vi cũ
        return None
    decision = classify_scope(question, mode=mode)
    if decision.is_math:
        return None
    return build_blocked_payload(question, decision)


def _attach_solution(result: dict, question: str) -> dict:
    """Gắn lời giải từng bước vào payload mà không làm thay đổi ``answer``.

    Builder tất định chạy trước; nếu không nhận dạng được dạng bài thì tách
    các bước đã có trong lời giải model. Không gọi thêm LLM, không bịa bước.
    """
    if not isinstance(result, dict):
        return result
    if result.get("solution"):
        return result
    if str(result.get("provider", "")) == "scope_guard":
        result["solution"] = {}
        return result
    try:
        from ai_engine.steps import build_solution

        solution = build_solution(question, str(result.get("answer", "") or ""))
    except Exception:  # noqa: BLE001 - step builder lỗi không được làm hỏng request
        solution = None
    result["solution"] = solution or {}
    return result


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
    user_confirmed_cloud: bool = False,
    enforce_scope: bool = True,
) -> dict:
    """Giải một bài toán toán học, trả về dict tương tự RAGAnswer.to_dict()."""
    started = time.perf_counter()
    blocked = _scope_block(question, mode, enforce_scope)
    if blocked is not None:
        elapsed = round(time.perf_counter() - started, 3)
        blocked["latency"] = elapsed
        blocked["timings"] = {
            "guardrail_ms": round(elapsed * 1000, 1),
            "total_ms": round(elapsed * 1000, 1),
        }
        blocked["solution"] = {}
        return blocked
    ok, queue_ms = acquire_solve_slot()
    if not ok:
        raise SolverOverloadedError(
            "Hệ thống đang xử lý quá nhiều yêu cầu. Vui lòng thử lại sau ít giây."
        )
    try:
        pipeline = get_pipeline()
        # V2: local-first + math tools + evaluator + cloud có điều kiện.
        # Chỉ dùng đường cũ khi caller chọn provider cụ thể, retrieval-only,
        # hoặc cần vẽ hình/giải thích (các tính năng on-demand của pipeline cũ).
        if (
            _v2_enabled()
            and provider is None
            and not no_llm
            and not draw
            and not explain
        ):
            from ai_engine.orchestration import get_orchestrator

            result = get_orchestrator(pipeline).solve(
                question,
                mode=mode,
                use_rag=use_rag,
                use_cache=use_cache,
                user_confirmed_cloud=user_confirmed_cloud,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            timings = dict(result.get("timings") or {})
            timings["queue_ms"] = queue_ms
            timings["total_ms"] = timings.get("total_ms") or round(
                (time.perf_counter() - started) * 1000, 1
            )
            result["timings"] = timings
            result.setdefault("latency", round((time.perf_counter() - started), 2))
            return _attach_solution(result, question)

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
        return _attach_solution(payload, question)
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
    user_confirmed_cloud: bool = False,
    enforce_scope: bool = True,
):
    """Generator phát các event stream (stage/sources/delta/verification/done).

    Caller chịu trách nhiệm lấy/nhả solve slot và bắt SolverOverloadedError.
    Với V2, graph được chạy một lần rồi phát kết quả theo đúng giao thức SSE
    (một delta lớn) — không giả lập token streaming, nhưng giữ tương thích UI.
    """
    blocked = _scope_block(question, mode, enforce_scope)
    if blocked is not None:
        yield {"type": "stage", "stage": "classify"}
        yield {
            "type": "stage",
            "stage": "guardrail",
            "scope": blocked.get("scope"),
        }
        yield {"type": "delta", "text": blocked["answer"]}
        yield {
            "type": "done",
            "answer": blocked["answer"],
            "final_answer": "",
            "provider": blocked.get("provider", "scope_guard"),
            "model": blocked.get("model", "scope_guard"),
            "latency": blocked.get("latency", 0),
            "difficulty": "easy",
            "used_rag": False,
            "attempts": [],
            "verification": None,
            "evaluation": blocked.get("evaluation"),
            "model_source": blocked.get("model_source", ""),
            "inference_device": "",
            "fallback_used": False,
            "fallback_reason": "",
            "execution_status": blocked.get("execution_status", ""),
            "cloud_confirmation_required": False,
            "scope": blocked.get("scope"),
            "solution": {},
        }
        return

    pipeline = get_pipeline()
    if _v2_enabled() and provider is None:
        from ai_engine.orchestration import get_orchestrator

        yield {"type": "stage", "stage": "classify"}
        result = get_orchestrator(pipeline).solve(
            question,
            mode=mode,
            use_rag=use_rag,
            use_cache=True,
            user_confirmed_cloud=user_confirmed_cloud,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        _attach_solution(result, question)
        yield {
            "type": "sources",
            "sources": result.get("sources", []),
            "used_rag": result.get("used_rag", False),
        }
        yield {
            "type": "stage",
            "stage": "generate",
            "provider": result.get("provider", ""),
            "model": result.get("model", ""),
            "model_source": result.get("model_source", ""),
            "inference_device": result.get("inference_device", ""),
        }
        if result.get("answer"):
            yield {"type": "delta", "text": result["answer"]}
        if result.get("verification") is not None:
            yield {
                "type": "verification",
                "verification": result.get("verification"),
            }
        yield {
            "type": "done",
            "answer": result.get("answer", ""),
            "final_answer": result.get("final_answer", ""),
            "provider": result.get("provider", ""),
            "model": result.get("model", ""),
            "latency": result.get("latency", 0),
            "difficulty": result.get("difficulty", "easy"),
            "used_rag": result.get("used_rag", False),
            "attempts": result.get("attempts", []),
            "verification": result.get("verification"),
            "evaluation": result.get("evaluation"),
            "model_source": result.get("model_source", ""),
            "inference_device": result.get("inference_device", ""),
            "fallback_used": result.get("fallback_used", False),
            "fallback_reason": result.get("fallback_reason", ""),
            "execution_status": result.get("execution_status", ""),
            "cloud_confirmation_required": result.get("cloud_confirmation_required", False),
            "scope": result.get("scope"),
            "solution": result.get("solution", {}),
        }
        return

    providers = [p.strip() for p in provider.split(",")] if provider else None
    for event in pipeline.answer_stream(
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
    ):
        if isinstance(event, dict) and event.get("type") == "done":
            try:
                from ai_engine.steps import build_solution

                event["solution"] = (
                    build_solution(question, str(event.get("answer", "") or "")) or {}
                )
            except Exception:  # noqa: BLE001
                event["solution"] = {}
        yield event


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


def step_tutor(
    *,
    question: str,
    step: dict,
    message: str,
    history: Optional[list[dict]] = None,
) -> dict:
    """Trả lời câu hỏi của học sinh về **một bước** trong lời giải.

    Tất định ở phần kiểm tra phạm vi; chỉ gọi model local một lần, không RAG.
    Không có cloud fallback: ``providers=["local"]`` là tuyệt đối.
    """
    from ai_engine.guardrails.scope import (
        MESSAGE_NEEDS_CLARIFICATION,
        MESSAGE_NON_MATH,
        classify_scope,
    )

    message = str(message or "").strip()
    if not message:
        return {
            "answer": MESSAGE_NEEDS_CLARIFICATION,
            "provider": "scope_guard",
            "model": "scope_guard",
            "scope": {"intent": "needs_clarification", "category": "empty"},
            "execution_status": "needs_clarification",
            "error": "",
        }

    question_scope = classify_scope(question)
    if not question_scope.is_math:
        status = "out_of_scope" if question_scope.intent == "non_math" else "needs_clarification"
        return {
            "answer": question_scope.message,
            "provider": "scope_guard",
            "model": "scope_guard",
            "scope": {"intent": question_scope.intent, "category": question_scope.category},
            "execution_status": status,
            "error": "",
        }

    message_scope = classify_scope(message)
    anchored = bool(
        re.search(
            r"\b(?:bước|tại\s+sao|vì\s+sao|giải\s+thích|từ\s+đâu|dựa\s+vào|"
            r"công\s+thức|kiểm\s+tra|sai|đúng|áp\s+dụng|tính|biến\s+đổi|cách)\b",
            message,
            flags=re.IGNORECASE,
        )
    )
    if message_scope.intent == "non_math":
        return {
            "answer": MESSAGE_NON_MATH,
            "provider": "scope_guard",
            "model": "scope_guard",
            "scope": {"intent": "non_math", "category": message_scope.category},
            "execution_status": "out_of_scope",
            "error": "",
        }
    if message_scope.intent == "needs_clarification" and not anchored:
        return {
            "answer": MESSAGE_NEEDS_CLARIFICATION,
            "provider": "scope_guard",
            "model": "scope_guard",
            "scope": {
                "intent": "needs_clarification",
                "category": message_scope.category,
            },
            "execution_status": "needs_clarification",
            "error": "",
        }

    step = step if isinstance(step, dict) else {}
    math_lines = [str(item) for item in (step.get("math") or []) if str(item).strip()]
    step_text = (
        f"Bước {step.get('order', '')}: {step.get('title', '')}\n"
        f"{step.get('body', '')}"
    )
    if math_lines:
        step_text += "\nCông thức trong bước: " + "; ".join(math_lines)
    history = history or []
    history_text = ""
    for item in history[-4:]:
        role = "Học sinh" if str(item.get("role")) == "user" else "Gia sư"
        text = str(item.get("text") or item.get("content") or "").strip()
        if text:
            history_text += f"\n{role}: {text}"

    system = (
        "Bạn là gia sư toán của MathMind-AI. Chỉ trả lời về đúng bài toán và "
        "đúng bước đang xét. Không bịa thêm đề, không bịa số liệu, không đổi "
        "đáp án. Nếu câu hỏi ngoài phạm vi toán hoặc không đủ dữ kiện, hãy nói "
        "rõ là không thể trả lời và đề nghị học sinh bổ sung. Trả lời ngắn gọn, "
        "dễ hiểu, dùng công thức trong $...$ khi cần."
    )
    user_prompt = (
        f"Đề bài:\n{question}\n\n"
        f"Bước đang xét:\n{step_text}\n"
        f"{history_text}\n\n"
        f"Câu hỏi của học sinh: {message}"
    )
    result = quick_text(
        user_prompt,
        system=system,
        temperature=0.2,
        max_tokens=700,
        use_cache=False,
        providers=["local"],
    )
    if not result.get("text"):
        return {
            "answer": (
                "Gia sư local chưa trả lời được câu hỏi này. Bạn thử hỏi ngắn hơn "
                "hoặc kiểm tra lại bước đang xét nhé."
            ),
            "provider": result.get("provider", "none"),
            "model": result.get("model", ""),
            "scope": {"intent": "math", "category": question_scope.category},
            "execution_status": "error",
            "error": result.get("error", ""),
        }
    return {
        "answer": str(result["text"]).strip(),
        "provider": result.get("provider", "local"),
        "model": result.get("model", ""),
        "scope": {"intent": "math", "category": question_scope.category},
        "execution_status": "ok",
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
