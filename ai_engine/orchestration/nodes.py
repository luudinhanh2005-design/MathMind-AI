"""Các node xử lý trong LangGraph."""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

from ai_engine.llm import cloud_fallback
from ai_engine.llm.hardware_manager import detect_hardware
from ai_engine.math_tools import solve as run_math_tool
from ai_engine.orchestration import checkpoint
from ai_engine.orchestration.conditions import analyze_question
from ai_engine.orchestration.error_handler import record_error
from ai_engine.settings import Settings, get_settings
from ai_engine.verification.answer_evaluator import (
    FAILED,
    NEED_CLOUD_FALLBACK,
    NEED_RETRY,
    PASS,
    evaluate,
    evaluate_cloud,
)

logger = logging.getLogger(__name__)


def _payload_dict(result: Any) -> dict[str, Any]:
    if isinstance(result, dict):
        return dict(result)
    if hasattr(result, "to_dict"):
        return dict(result.to_dict())
    return {
        "answer": str(getattr(result, "answer", "")),
        "final_answer": str(getattr(result, "final_answer", "")),
        "provider": str(getattr(result, "provider", "")),
        "model": str(getattr(result, "model", "")),
    }


def _verification_dict(payload: dict[str, Any]) -> dict[str, Any] | None:
    value = payload.get("verification")
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    return {
        "status": getattr(value, "status", ""),
        "method": getattr(value, "method", ""),
        "detail": getattr(value, "detail", ""),
        "retried": bool(getattr(value, "retried", False)),
    }


def _boxed_answer_latex(answer: str) -> str:
    """Chuyển đáp án math tool (kiểu SymPy ``sqrt(5)/2 + 7/2``) sang LaTeX.

    Nếu không parse được (đáp án chữ, khoảng, hệ phương trình...) thì giữ
    nguyên đáp án gốc để KaTeX vẫn hiển thị được.
    """

    text = str(answer or "").strip()
    if not text:
        return ""
    try:
        import sympy as sp

        from math_constraints.parser import parse_expression

        expr = parse_expression(text)
        if expr is not None and not getattr(expr, "free_symbols", set()):
            latex = sp.latex(expr)
            if latex:
                return latex
    except Exception:  # noqa: BLE001 - lỗi parse thì dùng đáp án gốc
        pass
    return text


def _total_latency_ms(timings: dict[str, Any]) -> float:
    """Ưu tiên total_ms; tránh cộng dồn các stage chồng lấn."""
    total = timings.get("total_ms")
    if isinstance(total, (int, float)) and total > 0:
        return float(total)
    values = [
        float(value)
        for key, value in timings.items()
        if key.endswith("_ms") and isinstance(value, (int, float))
    ]
    return max(values) if values else 0.0


def _is_tool_reference(tool: dict[str, Any] | None) -> bool:
    if not tool or not tool.get("certain", True):
        return False
    if not str(tool.get("answer", "")).strip():
        return False
    return str(tool.get("kind", "")) not in {"graph", "geometry"}


class Nodes:
    def __init__(self, pipeline: Any, settings: Settings | None = None) -> None:
        self.pipeline = pipeline
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------
    def prepare(self, state: dict[str, Any]) -> dict[str, Any]:
        from math_utils import normalize_question

        question = str(state.get("question", "")).strip()
        if not question:
            raise ValueError("Câu hỏi rỗng")
        normalized = normalize_question(question)
        analysis = analyze_question(question)
        try:
            from config import classify_difficulty

            difficulty = classify_difficulty(question)
        except Exception:  # noqa: BLE001
            difficulty = "easy"
        return {
            "normalized_question": normalized,
            "difficulty": difficulty,
            "question_type": analysis["question_type"],
            "geometry_3d": analysis["geometry_3d"],
            "local_attempts": 0,
            "retry_count": 0,
            "nodes_executed": [*state.get("nodes_executed", []), "prepare"],
        }

    # ------------------------------------------------------------------
    def retrieve(self, state: dict[str, Any]) -> dict[str, Any]:
        if not state.get("use_rag", True) or not self.settings.rag_enabled:
            return {
                "retrieved_documents": [],
                "retrieval_info": {"used": False},
                "nodes_executed": [*state.get("nodes_executed", []), "rag_retrieval"],
            }
        question = state["question"]
        hard = state.get("difficulty") == "hard"
        top_k = self.settings.rag_top_k * (2 if hard else 1)
        top_k = min(max(1, top_k), 16)
        documents: list[Any] = []
        info: dict[str, Any] = {
            "used": True,
            "backend": self.settings.rag_backend,
            "top_k": top_k,
            "bm25_enabled": self.settings.rag_bm25_enabled,
        }
        try:
            retriever = getattr(self.pipeline, "retriever", None)
            if retriever is None:
                documents = []
                info["error"] = "pipeline không có retriever"
            else:
                documents = list(
                    retriever.retrieve(
                        question,
                        top_k=top_k,
                        min_score=self.settings.rag_min_score,
                    )
                )
                if hasattr(retriever, "last_retrieval"):
                    info.update(getattr(retriever, "last_retrieval") or {})
        except Exception as error:  # noqa: BLE001 - RAG lỗi vẫn cho LLM trả lời
            info["error"] = f"{type(error).__name__}: {error}"
            documents = []
        gate_dropped = False
        if documents and self.settings.rag_gate_cosine > 0:
            max_cosine = max(
                float(getattr(doc, "cosine_score", 0.0) or 0.0)
                for doc in documents
            )
            if max_cosine < self.settings.rag_gate_cosine:
                documents = []
                gate_dropped = True
                info["gate_dropped"] = True
        info["num_documents"] = len(documents)
        return {
            "retrieved_documents": documents,
            "retrieval_info": info,
            "rag_gate_dropped": gate_dropped,
            "nodes_executed": [*state.get("nodes_executed", []), "rag_retrieval"],
        }

    # ------------------------------------------------------------------
    def math_tools(self, state: dict[str, Any]) -> dict[str, Any]:
        if state.get("question_type") == "geometry":
            return self._geometry_tools(state)
        try:
            tool = run_math_tool(state["question"])
        except Exception as error:  # noqa: BLE001
            logger.warning("math tool failed: %s", type(error).__name__)
            tool = None
        return {
            "tool_result": tool.to_dict() if hasattr(tool, "to_dict") else tool,
            "nodes_executed": [*state.get("nodes_executed", []), "math_tools"],
        }

    def _geometry_tools(self, state: dict[str, Any]) -> dict[str, Any]:
        tool_dict: dict[str, Any] | None = None
        geo_problem_dict: dict[str, Any] | None = None
        geo_solution_dict: dict[str, Any] | None = None
        geo_verif_dict: dict[str, Any] | None = None
        try:
            from ai_engine.geometry import (
                GeometryParser,
                GeometrySolver,
                GeometryVerifier,
                SOLVED,
                VERIFIED,
            )

            geo_problem = GeometryParser().parse(state["question"])
            geo_solution = GeometrySolver().solve(geo_problem)
            geo_verif = GeometryVerifier().verify(geo_problem, geo_solution)
            geo_problem_dict = geo_problem.to_dict()
            geo_solution_dict = geo_solution.to_dict()
            geo_verif_dict = geo_verif.to_dict()
            extraction = getattr(geo_problem, "target_extraction", None)
            target_ok = True
            if extraction is not None:
                target_ok = bool(extraction.solver_eligible and extraction.requested_targets and extraction.target_confidence >= 0.55)
            if geo_solution.status == SOLVED and geo_verif.status == VERIFIED and target_ok:
                tool_dict = {
                    "kind": "geometry_verified",
                    "answer": geo_solution.exact_expr or geo_solution.final_answer,
                    "method": geo_solution.method,
                    "steps": list(geo_solution.steps),
                    "expression": geo_solution.exact_expr,
                    "certain": True,
                    "data": {
                        "unit": geo_solution.unit,
                        "formulas": geo_solution.formulas,
                        "final_answer": geo_solution.final_answer,
                    },
                }
        except Exception as error:  # noqa: BLE001
            logger.warning("geometry tool failed: %s", type(error).__name__)
        return {
            "tool_result": tool_dict,
            "geometry_problem": geo_problem_dict,
            "geometry_solution": geo_solution_dict,
            "geometry_verification": geo_verif_dict,
            "nodes_executed": [*state.get("nodes_executed", []), "math_tools"],
        }

    # ------------------------------------------------------------------
    def _call_local(self, state: dict[str, Any], *, retry: bool = False) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "question": state["question"],
            "use_rag": bool(state.get("use_rag", True)),
            "use_cache": False if retry else bool(state.get("use_cache", True)),
            "providers": ["local"],
            "temperature": state.get("temperature"),
            "max_tokens": state.get("max_tokens"),
            "draw": False,
            "mode": state.get("mode", "solve"),
            "source": "v2_local",
            "prefetched_documents": state.get("retrieved_documents"),
            "prefetched_difficulty": state.get("difficulty"),
            "prefetched_tool_result": (
                state.get("tool_result")
                if _is_tool_reference(state.get("tool_result"))
                else None
            ),
        }
        if retry and kwargs["max_tokens"]:
            kwargs["max_tokens"] = int(kwargs["max_tokens"]) + 512
        result = self.pipeline.answer(**kwargs)
        return _payload_dict(result)

    def local_solve(self, state: dict[str, Any]) -> dict[str, Any]:
        attempts = int(state.get("local_attempts", 0)) + 1
        started = time.perf_counter()
        try:
            payload = self._call_local(state)
        except Exception as error:  # noqa: BLE001 - lỗi local phải minh bạch
            error_state = record_error(state, error, stage="local_solve")
            evaluation = {
                "status": NEED_CLOUD_FALLBACK,
                "score": 0.0,
                "reasons": [str(error)],
                "checks": [],
                "needs_cloud": True,
                "needs_retry": False,
                "mode": state.get("mode", "solve"),
            }
            return {
                **error_state,
                "local_attempts": attempts,
                "local_payload": None,
                "local_verification": None,
                "local_evaluation": evaluation,
                "timings": {
                    **state.get("timings", {}),
                    "local_ms": round((time.perf_counter() - started) * 1000, 1),
                },
                "nodes_executed": [*state.get("nodes_executed", []), "local_solve"],
            }
        verification = _verification_dict(payload)
        return {
            "local_payload": payload,
            "local_verification": verification,
            "local_attempts": attempts,
            "local_error": "",
            "execution_status": "local_ok",
            "timings": {
                **state.get("timings", {}),
                "local_ms": round((time.perf_counter() - started) * 1000, 1),
            },
            "nodes_executed": [*state.get("nodes_executed", []), "local_solve"],
        }

    # ------------------------------------------------------------------
    def evaluate_local(self, state: dict[str, Any]) -> dict[str, Any]:
        if state.get("local_error") or not state.get("local_payload"):
            evaluation = {
                "status": NEED_CLOUD_FALLBACK,
                "score": 0.0,
                "reasons": [state.get("local_error", "local không trả kết quả")],
                "checks": [],
                "needs_cloud": True,
                "needs_retry": False,
                "mode": state.get("mode", "solve"),
            }
        else:
            payload = state["local_payload"] or {}
            result = evaluate(
                question=state["question"],
                answer=payload.get("answer", ""),
                final_answer=payload.get("final_answer", ""),
                verification=state.get("local_verification"),
                mode=state.get("mode", "solve"),
                truncated=bool(payload.get("truncated", False)),
                tool_result=state.get("tool_result"),
                retry_count=int(state.get("retry_count", 0)),
                max_retries=self.settings.max_local_retries,
                min_steps=self.settings.evaluator_min_steps,
            )
            evaluation = result.to_dict()
        return {
            "local_evaluation": evaluation,
            "nodes_executed": [*state.get("nodes_executed", []), "evaluate_local"],
        }

    # ------------------------------------------------------------------
    def retry_local(self, state: dict[str, Any]) -> dict[str, Any]:
        retry_count = int(state.get("retry_count", 0)) + 1
        started = time.perf_counter()
        try:
            payload = self._call_local(state, retry=True)
            return {
                "local_payload": payload,
                "local_verification": _verification_dict(payload),
                "local_attempts": int(state.get("local_attempts", 1)) + 1,
                "retry_count": retry_count,
                "local_error": "",
                "timings": {
                    **state.get("timings", {}),
                    "retry_ms": round((time.perf_counter() - started) * 1000, 1),
                },
                "nodes_executed": [*state.get("nodes_executed", []), "retry_local"],
            }
        except Exception as error:  # noqa: BLE001
            return {
                **record_error(state, error, stage="local_retry"),
                "retry_count": retry_count,
                "nodes_executed": [*state.get("nodes_executed", []), "retry_local"],
            }

    def evaluate_retry(self, state: dict[str, Any]) -> dict[str, Any]:
        result = self.evaluate_local(state)
        result["nodes_executed"] = [
            *state.get("nodes_executed", []),
            "evaluate_retry",
        ]
        return result

    # ------------------------------------------------------------------
    def self_correct(self, state: dict[str, Any]) -> dict[str, Any]:
        """Tự sửa lời giải khi evaluator đánh NEED_RETRY.

        Gọi ``solve_with_self_correction``: sinh lại lời giải, kiểm tra bằng
        pipeline ràng buộc, và giữ kết quả tốt nhất (PASS > UNKNOWN > FAIL).
        Chỉ được kích hoạt sau ``evaluate_local`` trả NEED_RETRY.
        """

        from math_constraints.self_correction import solve_with_self_correction

        question = str(state.get("question", ""))
        attempts = int(os.environ.get("MATH_CONSTRAINTS_SELF_CORRECT_ATTEMPTS", "1"))
        attempts = max(1, min(attempts, 3))

        def generate(prompt: str) -> str:
            try:
                result = self.pipeline.answer(
                    question=prompt,
                    use_rag=False,
                    use_cache=False,
                    providers=["local"],
                    temperature=state.get("temperature"),
                    max_tokens=state.get("max_tokens") or 512,
                    draw=False,
                    mode=state.get("mode", "solve"),
                    source="self_correction",
                )
            except Exception:  # noqa: BLE001 - self-correction lỗi thì bỏ qua
                return ""
            # pipeline.answer trả RAGAnswer (thuộc tính .answer), không phải .text
            text = getattr(result, "answer", None)
            if text is None and hasattr(result, "to_dict"):
                text = result.to_dict().get("answer")
            if text is None and isinstance(result, dict):
                text = result.get("answer")
            return str(text or "")

        try:
            correction = solve_with_self_correction(
                question,
                generate=generate,
                attempts=attempts,
            )
        except Exception as error:  # noqa: BLE001 - không để self-correction làm hỏng request
            logger.warning("self-correction failed: %s", type(error).__name__)
            return {
                **record_error(state, error, stage="self_correct"),
                "nodes_executed": [*state.get("nodes_executed", []), "self_correct"],
            }

        best_output = str(correction.get("best_output", "") or "")
        best_answer = str(correction.get("best_answer", "") or "")
        best_status = str(correction.get("best_status", "FAIL"))
        best_report = correction.get("best_report")

        new_payload = dict(state.get("local_payload") or {})
        new_payload["answer"] = best_output
        new_payload["final_answer"] = best_answer
        new_payload["provider"] = "local_self_correction"

        failure_reasons = []
        if best_report is not None:
            try:
                failure_reasons = list(best_report.get_failure_reasons())
            except Exception:  # noqa: BLE001
                failure_reasons = []

        return {
            "local_payload": new_payload,
            "local_verification": {
                "status": best_status,
                "method": "self_correction",
                "detail": "; ".join(failure_reasons),
                "retried": True,
            },
            "local_correction_result": {
                "success": bool(correction.get("success", False)),
                "attempts_used": int(correction.get("attempts_used", 0)),
                "best_status": best_status,
                "history": correction.get("history", []),
            },
            "retry_count": int(state.get("retry_count", 0)) + int(
                correction.get("attempts_used", 0)
            ),
            "local_error": "",
            "timings": {
                **state.get("timings", {}),
                "self_correct_ms": 0.0,
            },
            "nodes_executed": [*state.get("nodes_executed", []), "self_correct"],
        }

    # ------------------------------------------------------------------
    def cloud_solve(self, state: dict[str, Any]) -> dict[str, Any]:
        """Primary cloud solve (AI_MODE=cloud_first): Groq -> Gemini.

        Fallback provider chỉ xảy ra khi lỗi API (router tự xử lý).
        Nếu cloud trả lời nhưng verify/evaluator đánh giá FAIL, graph sẽ rơi xuống local.
        """
        if _is_tool_reference(state.get("tool_result")):
            return {
                "cloud_skipped": "tool_reference",
                "nodes_executed": [*state.get("nodes_executed", []), "cloud_solve"],
            }

        try:
            import router as router_module

            chain = [p for p in router_module.provider_order() if p not in {"local", "ollama"}]
        except Exception:  # noqa: BLE001
            chain = []
        if not chain:
            chain = ["groq", "gemini"]

        base: dict[str, Any] = {
            "fallback_reason": "cloud_primary",
            "fallback_decision": {
                "allowed": True,
                "reason": "cloud_primary",
                "detail": "cloud_first: thử provider cloud trước local.",
                "requires_confirmation": False,
                "providers": chain,
                "model": "",
            },
            "nodes_executed": [*state.get("nodes_executed", []), "cloud_solve"],
        }

        started = time.perf_counter()
        try:
            result = self.pipeline.answer(
                question=state["question"],
                use_rag=bool(state.get("use_rag", True)),
                use_cache=bool(state.get("use_cache", True)),
                providers=chain,
                model=None,  # để từng provider tự chọn model của chính nó
                temperature=state.get("temperature"),
                max_tokens=state.get("max_tokens"),
                draw=False,
                mode=state.get("mode", "solve"),
                source="v2_cloud_primary",
                prefetched_documents=state.get("retrieved_documents"),
                prefetched_difficulty=state.get("difficulty"),
                prefetched_tool_result=(
                    state.get("tool_result")
                    if _is_tool_reference(state.get("tool_result"))
                    else None
                ),
            )
            payload = _payload_dict(result)
            verification = _verification_dict(payload)
            evaluation = evaluate_cloud(
                question=state["question"],
                answer=payload.get("answer", ""),
                final_answer=payload.get("final_answer", ""),
                verification=verification,
                mode=state.get("mode", "solve"),
                truncated=bool(payload.get("truncated", False)),
            ).to_dict()
            return {
                **base,
                "cloud_payload": payload,
                "cloud_verification": verification,
                "cloud_evaluation": evaluation,
                "fallback_used": False,
                "execution_status": (
                    "cloud_ok" if evaluation.get("status") == PASS else "cloud_failed"
                ),
                "timings": {
                    **state.get("timings", {}),
                    "cloud_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            }
        except Exception as error:  # noqa: BLE001
            logger.warning("cloud primary solve failed: %s", type(error).__name__)
            return {
                **base,
                "cloud_payload": None,
                "cloud_verification": None,
                "cloud_evaluation": {
                    "status": FAILED,
                    "score": 0.0,
                    "reasons": [str(error)],
                    "checks": [],
                    "needs_cloud": False,
                    "needs_retry": False,
                    "mode": state.get("mode", "solve"),
                },
                "cloud_error": f"{type(error).__name__}: {error}",
                "fallback_used": True,
                "execution_status": "cloud_error",
            }

    # ------------------------------------------------------------------
    def cloud_fallback(self, state: dict[str, Any]) -> dict[str, Any]:
        evaluation = state.get("local_evaluation") or {}
        reason = "low_confidence"
        if state.get("local_error"):
            reason = "local_server_error"
        elif (state.get("local_verification") or {}).get("status") == "failed":
            reason = "verification_failed"
        elif not (state.get("local_payload") or {}).get("final_answer"):
            reason = "missing_answer"
        elif evaluation.get("status") == NEED_CLOUD_FALLBACK:
            reason = "retry_exhausted" if int(state.get("retry_count", 0)) else "low_confidence"

        decision = cloud_fallback.decide(
            reason=reason,
            local_attempts=int(state.get("local_attempts", 0)),
            user_confirmed=bool(state.get("user_confirmed_cloud", False)),
            local_server_error=bool(state.get("local_error")),
            settings=self.settings,
        )
        base = {
            "fallback_decision": decision.to_dict(),
            "fallback_reason": reason,
            "nodes_executed": [*state.get("nodes_executed", []), "cloud_fallback"],
        }
        if not decision.allowed:
            return {
                **base,
                "cloud_payload": None,
                "cloud_verification": None,
                "cloud_evaluation": None,
                "execution_status": (
                    "needs_cloud_confirmation"
                    if decision.requires_confirmation
                    else "fallback_blocked"
                ),
            }
        started = time.perf_counter()
        try:
            result = self.pipeline.answer(
                question=state["question"],
                use_rag=bool(state.get("use_rag", True)),
                use_cache=False,
                providers=decision.providers,
                model=None,  # để từng provider tự chọn model của chính nó
                temperature=state.get("temperature"),
                max_tokens=state.get("max_tokens"),
                draw=False,
                mode=state.get("mode", "solve"),
                source="v2_cloud",
                prefetched_documents=state.get("retrieved_documents"),
                prefetched_difficulty=state.get("difficulty"),
                prefetched_tool_result=(
                    state.get("tool_result")
                    if _is_tool_reference(state.get("tool_result"))
                    else None
                ),
            )
            payload = _payload_dict(result)
            verification = _verification_dict(payload)
            evaluation = evaluate_cloud(
                question=state["question"],
                answer=payload.get("answer", ""),
                final_answer=payload.get("final_answer", ""),
                verification=verification,
                mode=state.get("mode", "solve"),
                truncated=bool(payload.get("truncated", False)),
            ).to_dict()
            return {
                **base,
                "cloud_payload": payload,
                "cloud_verification": verification,
                "cloud_evaluation": evaluation,
                "fallback_used": True,
                "execution_status": "cloud_ok" if evaluation.get("status") == PASS else "cloud_failed",
                "timings": {
                    **state.get("timings", {}),
                    "cloud_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            }
        except Exception as error:  # noqa: BLE001
            logger.warning("cloud fallback failed: %s", type(error).__name__)
            return {
                **base,
                "cloud_payload": None,
                "cloud_verification": None,
                "cloud_evaluation": {
                    "status": FAILED,
                    "score": 0.0,
                    "reasons": [str(error)],
                    "checks": [],
                    "needs_cloud": False,
                    "needs_retry": False,
                    "mode": state.get("mode", "solve"),
                },
                "cloud_error": f"{type(error).__name__}: {error}",
                "fallback_used": True,
                "execution_status": "cloud_error",
            }

    # ------------------------------------------------------------------
    def verify(self, state: dict[str, Any]) -> dict[str, Any]:
        local_payload = state.get("local_payload") or {}
        cloud_payload = state.get("cloud_payload") or {}
        cloud_eval = state.get("cloud_evaluation") or {}
        use_cloud = bool(cloud_payload) and cloud_eval.get("status") == PASS
        payload = cloud_payload if use_cloud else local_payload
        if not payload and _is_tool_reference(state.get("tool_result")):
            tool = state.get("tool_result") or {}
            steps = tool.get("steps") or []
            answer_text = "\n".join(str(step) for step in steps)
            boxed = _boxed_answer_latex(str(tool.get("answer", "")))
            if answer_text:
                answer_text += f"\n\nĐáp án: \\boxed{{{boxed}}}"
            else:
                answer_text = f"Đáp án: \\boxed{{{boxed}}}"
            payload = {
                "answer": answer_text,
                "final_answer": str(tool.get("answer", "")),
                "provider": "math_tools",
                "model": str(tool.get("method", "math_tool")),
                "verification": {
                    "status": "verified",
                    "method": str(tool.get("method", "math_tool")),
                    "detail": "Đáp án do math tool tất định tính trực tiếp.",
                    "retried": False,
                },
                "used_rag": bool(state.get("retrieved_documents")),
                "difficulty": state.get("difficulty", "easy"),
                "truncated": False,
            }
        verification = _verification_dict(payload) if payload else None
        final_answer = str(payload.get("final_answer", "") or "") if payload else ""
        geo_verif_out = state.get("geometry_verification")
        if (
            state.get("question_type") == "geometry"
            and payload
            and final_answer
            and self.settings.math_verification_enabled
        ):
            try:
                from ai_engine.geometry import (
                    FAILED as GEO_FAILED,
                    GeometryParser,
                    GeometrySolver,
                    GeometryVerifier,
                    VERIFIED as GEO_VERIFIED,
                )

                geo_problem = GeometryParser().parse(state["question"])
                geo_solution = GeometrySolver().solve(geo_problem)
                geo_verif = GeometryVerifier().verify(
                    geo_problem,
                    geo_solution,
                    llm_answer=str(payload.get("answer", "")),
                    llm_final_answer=final_answer,
                )
                geo_verif_out = geo_verif.to_dict()
                if geo_verif.status == GEO_VERIFIED:
                    verification = {
                        "status": "verified",
                        "method": f"geometry_{geo_solution.method or 'verifier'}",
                        "detail": geo_verif.detail,
                        "retried": bool((verification or {}).get("retried", False)),
                    }
                    payload["verification"] = verification
                elif geo_verif.status == GEO_FAILED:
                    verification = {
                        "status": "failed",
                        "method": f"geometry_{geo_solution.method or 'verifier'}",
                        "detail": geo_verif.detail,
                        "retried": bool((verification or {}).get("retried", False)),
                    }
                    payload["verification"] = verification
            except Exception as error:  # noqa: BLE001
                logger.warning("geometry verify failed: %s", type(error).__name__)
        if (
            payload
            and final_answer
            and self.settings.math_verification_enabled
            and (not verification or verification.get("status") in {"", "unverified"})
        ):
            try:
                from verifier import verify_answer

                solution_text = str(
                    payload.get("answer") or payload.get("solution") or ""
                )
                result = verify_answer(
                    state["question"], solution_text, final_answer
                )
                verification = result.to_dict()
                payload["verification"] = verification
            except Exception as error:  # noqa: BLE001
                logger.warning("verify failed: %s", type(error).__name__)
        cloud_primary_mode = (
            state.get("fallback_reason") == "cloud_primary"
            or "cloud_solve" in (state.get("nodes_executed") or [])
        )
        fallback_used = bool(state.get("fallback_used")) if cloud_primary_mode else use_cloud
        return {
            "final_payload": payload or None,
            "final_answer": final_answer,
            "geometry_verification": geo_verif_out,
            "provider_used": str(payload.get("provider", "")) if payload else "",
            "model_used": str(payload.get("model", "")) if payload else "",
            "fallback_used": fallback_used,
            "nodes_executed": [*state.get("nodes_executed", []), "verify"],
        }

    # ------------------------------------------------------------------
    def format_response(self, state: dict[str, Any]) -> dict[str, Any]:
        payload = state.get("final_payload") or {}
        tool = state.get("tool_result") or {}
        provider = state.get("provider_used") or payload.get("provider", "") or "none"
        model = state.get("model_used") or payload.get("model", "") or ""
        cloud_primary_mode = (
            state.get("fallback_reason") == "cloud_primary"
            or "cloud_solve" in (state.get("nodes_executed") or [])
        )
        if cloud_primary_mode:
            cloud_failed = bool(
                state.get("cloud_error")
                or (state.get("cloud_evaluation") or {}).get("status") == FAILED
            )
            fallback_used = bool(state.get("fallback_used")) or (
                provider == "local" and cloud_failed
            )
        else:
            fallback_used = bool(state.get("fallback_used") or state.get("cloud_payload"))
        if provider == "local":
            model_source = (
                "Qwen3-4B Local + Math Tools"
                if _is_tool_reference(tool)
                else "Qwen3-4B Local"
            )
        elif provider in {"groq", "gemini", "openrouter", "mistral", "cloudflare", "qwen"}:
            if fallback_used and not cloud_primary_mode:
                model_source = "Cloud LLM Fallback"
            else:
                model_source = "Cloud LLM"
        elif provider == "math_tools":
            model_source = "Math Tools (local, deterministic)"
        elif provider == "retrieval":
            model_source = "Retrieval only"
        elif fallback_used:
            model_source = "Cloud LLM Fallback"
        else:
            model_source = provider or "unknown"

        evaluation = (
            state.get("cloud_evaluation")
            if fallback_used and state.get("cloud_evaluation")
            else state.get("local_evaluation")
        ) or {}
        error = state.get("local_error") or state.get("cloud_error") or state.get("error") or ""
        answer = str(payload.get("answer", "") or "")
        final_answer = str(payload.get("final_answer", "") or "")
        execution_status = str(state.get("execution_status", ""))
        if not answer:
            execution_status = "failed" if not execution_status else execution_status
            if error:
                answer = (
                    "Không thể giải bằng model local. Chi tiết kỹ thuật: "
                    f"{error}"
                )
            else:
                answer = "Không tạo được lời giải đáng tin cậy."
        elif execution_status in {"", "local_ok", "cloud_ok"}:
            execution_status = "ok"
        elif execution_status in {"cloud_failed", "cloud_error"} and provider == "local" and final_answer:
            execution_status = "ok"

        timings = dict(payload.get("timings") or {})
        timings.update(state.get("timings") or {})
        from ai_engine.llm.model_manager import runtime_device_info

        runtime = runtime_device_info()
        hardware_device = runtime.get("device") or detect_hardware().selected_device
        result = {
            "question": state.get("question", ""),
            "answer": answer,
            "final_answer": final_answer,
            "sources": payload.get("sources", []),
            "provider": provider,
            "model": model,
            "cached": bool(payload.get("cached", False)),
            "used_rag": bool(payload.get("used_rag", False)),
            "truncated": bool(payload.get("truncated", False)),
            "verification": payload.get("verification"),
            "figure": payload.get("figure"),
            "explanation": payload.get("explanation", ""),
            "difficulty": state.get("difficulty", payload.get("difficulty", "easy")),
            "latency": round(_total_latency_ms(timings) / 1000.0, 3),
            "top_k": int((state.get("retrieval_info") or {}).get("top_k", 0)),
            "reasoning_effort": payload.get("reasoning_effort", ""),
            "usage": payload.get("usage", {}),
            "attempts": payload.get("attempts", []),
            "timings": timings,
            "evaluation": evaluation,
            "orchestration": {
                "framework": "langgraph",
                "ai_mode": self.settings.ai_mode,
                "nodes_executed": state.get("nodes_executed", []),
                "local_attempts": int(state.get("local_attempts", 0)),
                "retry_count": int(state.get("retry_count", 0)),
                "retrieval": state.get("retrieval_info", {}),
                "tool": tool or None,
                "geometry": (
                    {
                        "problem": state.get("geometry_problem"),
                        "solution": state.get("geometry_solution"),
                        "verification": state.get("geometry_verification"),
                    }
                    if state.get("question_type") == "geometry"
                    else None
                ),
                "fallback": state.get("fallback_decision"),
            },
            "model_source": model_source,
            "inference_device": hardware_device,
            "hardware": {
                "device": hardware_device,
                "gpu_name": runtime.get("gpu_name", ""),
                "gpu_layers": runtime.get("gpu_layers", 0),
                "vram_free_mb": runtime.get("vram_free_mb", 0),
                "source": runtime.get("source", "detection"),
                "cpu_threads": detect_hardware().cpu_threads,
            },
            "fallback_used": fallback_used,
            "fallback_reason": state.get("fallback_reason", ""),
            "cloud_confirmation_required": bool(
                (state.get("fallback_decision") or {}).get("requires_confirmation")
            ),
            "execution_status": execution_status,
            "error": error,
            "question_type": state.get("question_type", "general"),
        }
        if state.get("cloud_error"):
            result["cloud_error"] = state["cloud_error"]
        checkpoint.save(state)
        return {
            "response": result,
            "execution_status": execution_status,
            "final_answer": final_answer,
            "evaluation": evaluation,
            "timings": timings,
        }
