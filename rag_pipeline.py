"""Pipeline RAG: retrieve -> prompt -> LLM -> trích đáp án."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import cache as cache_module
import router
import config as project_config
from config import (
    CACHE_DIR,
    CACHE_TTL_DAYS,
    classify_difficulty,
    GEOMETRY_ENABLED,
    HARD_PROVIDERS,
    MAX_CONTEXT_CHARS,
    MAX_CONTEXT_CHARS_HARD,
    MAX_RAG_CONTEXT_CHARS,
    MAX_OUTPUT_TOKENS,
    MODE_MAX_TOKENS,
    REPAIR_MAX_TOKENS,
    MIN_SCORE,
    RAG_CONTEXT_SHOW_ANSWERS,
    RAG_GATE_COSINE,
    SOLVER_FIRST_ENABLED,
    GEOMETRY_SOLVER_ENABLED,
    QUESTION_CACHE_MAXSIZE,
    REASONING_EFFORT,
    REASONING_EFFORT_HARD,
    RETRIEVAL_ONLY,
    SELF_CONSISTENCY,
    SELF_CONSISTENCY_AUTO_HARD,
    SELF_CONSISTENCY_N,
    TOP_K,
    TOP_K_MAX,
    VERIFY_ENABLED,
    VERIFY_MAX_RETRIES,
    VERIFY_MODE,
)
from math_utils import (
    answers_equivalent,
    extract_boxed,
    normalize_question,
    replace_final_boxed,
    strip_diagram_code,
    wrap_math_segments,
)
from observability import build_record, config_hash, log_run
from prompts import PROMPT_VERSION, build_messages, build_repair_messages
from retrieval import Document, Retriever, get_retriever
from verifier import (
    STATUS_FAILED,
    STATUS_UNVERIFIED,
    STATUS_VERIFIED,
    VerificationResult,
    verify_answer,
)


def _fit_documents_to_context(
    documents: list[Document],
    max_total_chars: int,
    max_solution_chars: int,
    include_answer: bool = True,
) -> tuple[list[Document], str]:
    """Drop lowest-ranked documents until the RAG context fits the token budget.

    A per-document cap alone is not enough: 16 hard-question documents at 900
    chars each overflow a 4K llama.cpp slot, the local call fails, and the
    pipeline silently returns retrieval-only text.  Trimming whole documents
    keeps every retained solution intact and predictable.
    """
    selected = list(documents)
    context = ""
    while selected:
        context = Retriever.format_context(
            selected,
            max_solution_chars=max_solution_chars,
            include_answer=include_answer,
        )
        if len(context) <= max_total_chars:
            break
        selected.pop()
    if not selected:
        return [], ""
    return selected, context


@dataclass
class Source:
    id: int
    problem: str
    solution_excerpt: str
    score: float
    cosine_score: float
    labels: list[str] = field(default_factory=list)
    subject: str = ""
    type: str = ""
    level: str = ""
    has_diagram: bool = False


@dataclass
class RAGAnswer:
    question: str
    answer: str
    final_answer: str
    sources: list[Source]
    provider: str
    model: str
    cached: bool = False
    used_rag: bool = False
    truncated: bool = False
    verification: VerificationResult | None = None
    attempts: list[dict] = field(default_factory=list)
    figure: dict | None = None
    explanation: str = ""
    difficulty: str = "easy"
    latency: float = 0.0
    top_k: int = 0
    reasoning_effort: str = ""
    usage: dict = field(default_factory=dict)
    timings: dict = field(default_factory=dict)
    geometry_trace: dict = field(default_factory=dict)
    constraint_violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        verification = None
        if self.verification:
            verification = {
                "status": self.verification.status,
                "method": self.verification.method,
                "detail": self.verification.detail,
                "retried": self.verification.retried,
            }
            constraint_results = getattr(self.verification, "constraint_results", None)
            if constraint_results:
                verification["constraint_results"] = list(constraint_results)

        return {
            "question": self.question,
            "answer": self.answer,
            "final_answer": self.final_answer,
            "provider": self.provider,
            "model": self.model,
            "cached": self.cached,
            "used_rag": self.used_rag,
            "truncated": self.truncated,
            "sources": [
                {
                    "id": source.id,
                    "problem": source.problem,
                    "solution_excerpt": source.solution_excerpt,
                    "score": round(source.score, 4),
                    "cosine_score": round(source.cosine_score, 4),
                    "labels": source.labels,
                    "subject": source.subject,
                    "type": source.type,
                    "level": source.level,
                    "has_diagram": source.has_diagram,
                }
                for source in self.sources
            ],
            "verification": verification,
            "figure": self.figure,
            "explanation": self.explanation,
            "difficulty": self.difficulty,
            "latency": self.latency,
            "top_k": self.top_k,
            "reasoning_effort": self.reasoning_effort,
            "usage": self.usage,
            "attempts": self.attempts,
            "timings": self.timings,
            "geometry_trace": self.geometry_trace,
            "constraint_violations": list(self.constraint_violations),
        }


def _clean_answer_text(text: str) -> str:
    """Bỏ mã vẽ hình model chèn vào rồi bọc LaTeX trần vào $...$."""
    return wrap_math_segments(strip_diagram_code(text or ""))


# Chỉ những dạng solver tất định thật sự đáng tin mới được phép ghi đè đáp án
# của model. Bài hình học / word problem KHÔNG nằm trong danh sách này: solver
# hình học cũ đoán sai 31/32 câu và biến đáp án đúng thành sai.
SOLVER_OVERRIDE_KINDS = frozenset(
    {"equation", "system", "inequality", "derivative", "simplify", "math_tool"}
)


def _solver_first_reference(question: str) -> dict | None:
    """Giải trực tiếp bài chắc chắn bằng SymPy; None nếu không chắc chắn."""
    try:
        from solver_first import try_solve

        result = try_solve(question)
    except Exception:  # noqa: BLE001 - solver lỗi: pipeline chạy thường
        return None
    if not result:
        return None
    if result.get("kind") not in SOLVER_OVERRIDE_KINDS:
        return None
    return result


def _apply_solver_first(text: str, det_result: dict | None):
    r"""Thay \\boxed{...} cuối bằng đáp án tất định nếu model đưa khác.

    Trả về (new_text, det_answer, was_corrected).
    """
    if not det_result:
        return text, "", False
    if det_result.get("kind") not in SOLVER_OVERRIDE_KINDS:
        # Dạng không đủ tin cậy: giữ nguyên đáp án model đã đưa.
        return text, extract_boxed(text), False
    det_answer = str(det_result["answer"]).strip()
    extracted = extract_boxed(text)
    if extracted and answers_equivalent(extracted, det_answer):
        return text, extracted, False
    return replace_final_boxed(text, det_answer), det_answer, True


def _retrieval_only_text(sources: list[Source]) -> str:
    """Nội dung trả về khi không gọi LLM: danh sách bài tương tự."""
    if not sources:
        return (
            "Chưa sinh được lời giải mới và không tìm thấy bài tương tự. "
            "Hãy kiểm tra kết nối/provider hoặc thử lại sau."
        )
    lines = [
        "Chưa sinh được lời giải mới. Dưới đây là các bài tương tự để tham khảo:",
        "",
    ]
    for index, source in enumerate(sources, start=1):
        meta = "/".join(
            item for item in (source.subject, source.type, source.level) if item
        )
        lines.append(f"[{index}]" + (f" {meta}" if meta else ""))
        lines.append(f"Đề: {' '.join(source.problem.split())}")
        if source.solution_excerpt:
            lines.append(
                f"Lời giải mẫu: {' '.join(source.solution_excerpt.split())}"
            )
        lines.append("")
    lines.append("Lưu ý: đây là bài mẫu, không phải lời giải mới cho đề của bạn.")
    return "\n".join(lines)


def _retrieval_answer(
    *,
    question: str,
    sources: list[Source],
    difficulty: str,
    started: float,
    effective_top_k: int,
    source: str,
    reason: str = "",
) -> RAGAnswer:
    """Tạo ``RAGAnswer`` cho chế độ chỉ tra cứu và ghi log."""
    elapsed = time.perf_counter() - started
    log_run(
        build_record(
            source=source,
            question=question[:800],
            provider="retrieval",
            model="retrieval-only",
            latency=round(elapsed, 2),
            llm_latency=0.0,
            cached=False,
            used_rag=bool(sources),
            num_sources=len(sources),
            truncated=False,
            difficulty=difficulty,
            top_k=effective_top_k,
            reasoning_effort="",
            self_consistency=False,
            prompt_version=PROMPT_VERSION,
            final_answer="",
            verification=None,
            verification_method=None,
            verification_retried=False,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
        )
    )
    text = _retrieval_only_text(sources)
    text = wrap_math_segments(f"{reason}\n\n{text}" if reason else text)
    return RAGAnswer(
        question=question,
        answer=text,
        final_answer="",
        sources=sources,
        provider="retrieval",
        model="retrieval-only",
        cached=False,
        used_rag=bool(sources),
        truncated=False,
        verification=None,
        figure=None,
        attempts=[],
        difficulty=difficulty,
        latency=round(elapsed, 2),
        top_k=effective_top_k,
        reasoning_effort="",
        usage={},
    )


class RAGPipeline:
    def __init__(self, retriever: Retriever | None = None, generator=None):
        self.retriever = retriever or get_retriever()
        self.generator = generator or router.generate
        # Cache ở tầng câu hỏi hoàn chỉnh: không phụ thuộc provider, chỉ bỏ qua
        # khi đề bài (sau chuẩn hoá) giống hệt và cấu hình không đổi.
        self._answer_mem: dict[str, dict] = {}
        self._answer_lock = threading.Lock()
        self._answer_disk: cache_module.ResponseCache | None = None

    # ------------------------------------------------------------------
    # Answer cache (RAM + disk)
    # ------------------------------------------------------------------
    def _disk_cache(self) -> cache_module.ResponseCache:
        if self._answer_disk is None:
            self._answer_disk = cache_module.ResponseCache(
                CACHE_DIR / "answers", ttl_days=CACHE_TTL_DAYS
            )
        return self._answer_disk

    @staticmethod
    def _answer_cache_key(question: str, mode: str, top_k: int) -> str:
        payload = {
            "q": normalize_question(question),
            "mode": mode,
            "top_k": int(top_k),
            "prompt_version": PROMPT_VERSION,
            "config_hash": config_hash(),
        }
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def _answer_from_payload(payload: dict) -> "RAGAnswer":
        verification = None
        ver = payload.get("verification")
        if ver:
            verification = VerificationResult(
                status=ver.get("status", "unverified"),
                method=ver.get("method", "none"),
                detail=ver.get("detail", ""),
                retried=bool(ver.get("retried", False)),
            )
        sources = [
            Source(
                id=item.get("id", 0),
                problem=item.get("problem", ""),
                solution_excerpt=item.get("solution_excerpt", ""),
                score=item.get("score", 0.0),
                cosine_score=item.get("cosine_score", 0.0),
                labels=item.get("labels", []),
                subject=item.get("subject", ""),
                type=item.get("type", ""),
                level=item.get("level", ""),
                has_diagram=item.get("has_diagram", False),
            )
            for item in payload.get("sources", [])
        ]
        timings = dict(payload.get("timings") or {})
        timings["cache_hit_ms"] = round(payload.get("retrieval_cache_ms", 0.0), 1)
        return RAGAnswer(
            question=payload.get("question", ""),
            answer=_clean_answer_text(payload.get("answer", "")),
            final_answer=_clean_answer_text(payload.get("final_answer", "")),
            sources=sources,
            provider=payload.get("provider", "cache"),
            model=payload.get("model", "cache"),
            cached=True,
            used_rag=payload.get("used_rag", False),
            truncated=False,
            verification=verification,
            attempts=payload.get("attempts", []),
            figure=None,
            explanation=payload.get("explanation", ""),
            difficulty=payload.get("difficulty", "easy"),
            latency=0.0,
            top_k=payload.get("top_k", TOP_K),
            reasoning_effort=payload.get("reasoning_effort", ""),
            usage=payload.get("usage", {}),
            timings=timings,
        )

    def _answer_cache_get(self, key: str) -> "RAGAnswer | None":
        with self._answer_lock:
            payload = self._answer_mem.get(key)
        if payload is None:
            payload = self._disk_cache().get(key)
            if payload is not None:
                with self._answer_lock:
                    if len(self._answer_mem) >= QUESTION_CACHE_MAXSIZE:
                        self._answer_mem.pop(next(iter(self._answer_mem)))
                    self._answer_mem[key] = payload
        if payload is not None:
            return self._answer_from_payload(payload)
        return None

    def _answer_cache_set(self, key: str, result: "RAGAnswer") -> None:
        if result.truncated or result.provider == "retrieval":
            return
        payload = result.to_dict()
        with self._answer_lock:
            if len(self._answer_mem) >= QUESTION_CACHE_MAXSIZE:
                self._answer_mem.pop(next(iter(self._answer_mem)))
            self._answer_mem[key] = payload
        self._disk_cache().set(key, payload)

    def answer(
        self,
        question: str,
        top_k: int = TOP_K,
        min_score: float | None = None,
        use_rag: bool = True,
        use_cache: bool = True,
        providers: list[str] | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        draw: bool = True,
        reasoning_effort: str | None = None,
        self_consistency: bool | None = None,
        source: str = "cli",
        retrieval_only: bool | None = None,
        mode: str = "solve",
        prefetched_documents: list[Document] | None = None,
        prefetched_difficulty: str | None = None,
        prefetched_tool_result: dict | None = None,
    ) -> RAGAnswer:
        question = str(question).strip()
        if not question:
            raise ValueError("Câu hỏi rỗng")
        started = time.perf_counter()
        timings: dict = {}

        # Cổng ràng buộc trước khi giải: chỉ chặn khi dữ kiện chắc chắn vô lý
        # (ví dụ ba cạnh vi phạm bất đẳng thức tam giác). Không gọi LLM.
        pre_solve_report = None
        try:
            from math_constraints import check_pre_solve
            from math_constraints.status import Status as ConstraintStatus

            pre_solve_report = check_pre_solve(question)
        except Exception:  # noqa: BLE001 - thiếu package/lỗi thì bỏ qua cổng
            pre_solve_report = None

        if (
            pre_solve_report is not None
            and pre_solve_report.overall_status is ConstraintStatus.FAIL
        ):
            reasons = [
                item.message
                for item in pre_solve_report.results
                if item.status is ConstraintStatus.FAIL
            ]
            message = "Không tồn tại hình thỏa mãn dữ kiện đề bài."
            if reasons:
                message = f"{message} {' '.join(reasons)}"
            elapsed = time.perf_counter() - started
            presolve_answer = RAGAnswer(
                question=question,
                answer=message,
                final_answer=message,
                sources=[],
                provider="math_constraints",
                model="pre_solve",
                used_rag=False,
                difficulty=classify_difficulty(question),
                latency=round(elapsed, 3),
                top_k=top_k,
                timings={
                    "pre_solve_ms": round(pre_solve_report.latency_ms, 2),
                    "total_ms": round(elapsed * 1000, 1),
                },
                geometry_trace={
                    "pre_solve": [
                        {
                            "rule_id": item.rule_id,
                            "status": item.status.value,
                            "message": item.message,
                        }
                        for item in pre_solve_report.results
                    ]
                },
            )
            log_run(
                build_record(
                    source=source,
                    question=question[:800],
                    provider=presolve_answer.provider,
                    model=presolve_answer.model,
                    latency=round(elapsed, 2),
                    llm_latency=0.0,
                    cached=False,
                    used_rag=False,
                    num_sources=0,
                    truncated=False,
                    difficulty=presolve_answer.difficulty,
                    top_k=top_k,
                    reasoning_effort="",
                    self_consistency=False,
                    prompt_version=PROMPT_VERSION,
                    final_answer=message[:200],
                    verification=None,
                    verification_method=None,
                    verification_retried=False,
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    timings=presolve_answer.timings,
                )
            )
            return presolve_answer

        # Answer cache: trả kết quả hoàn chỉnh, bỏ qua retrieval + LLM.
        answer_cache_key = ""
        if use_cache and getattr(project_config, "CACHE_ENABLED", True):
            answer_cache_key = self._answer_cache_key(question, mode, top_k)
            cached_answer = self._answer_cache_get(answer_cache_key)
            if cached_answer is not None:
                elapsed = time.perf_counter() - started
                cached_answer.latency = round(elapsed, 3)
                cached_answer.timings = {
                    "cache_hit_ms": round(elapsed * 1000, 1),
                    "total_ms": round(elapsed * 1000, 1),
                }
                log_run(
                    build_record(
                        source=source,
                        question=question[:800],
                        provider=cached_answer.provider,
                        model=cached_answer.model,
                        latency=round(elapsed, 2),
                        llm_latency=0.0,
                        cached=True,
                        used_rag=cached_answer.used_rag,
                        num_sources=len(cached_answer.sources),
                        truncated=False,
                        difficulty=cached_answer.difficulty,
                        top_k=cached_answer.top_k,
                        reasoning_effort=cached_answer.reasoning_effort,
                        self_consistency=False,
                        prompt_version=PROMPT_VERSION,
                        final_answer=cached_answer.final_answer[:200],
                        verification=(
                            cached_answer.verification.status
                            if cached_answer.verification
                            else None
                        ),
                        verification_method=(
                            cached_answer.verification.method
                            if cached_answer.verification
                            else None
                        ),
                        verification_retried=(
                            cached_answer.verification.retried
                            if cached_answer.verification
                            else False
                        ),
                        prompt_tokens=0,
                        completion_tokens=0,
                        total_tokens=0,
                        timings=cached_answer.timings,
                    )
                )
                return cached_answer

        # Chế độ chỉ tra cứu: True = luôn, False = tắt, None = theo .env.
        if retrieval_only is True:
            retrieval_mode = "always"
        elif retrieval_only is False:
            retrieval_mode = "off"
        else:
            retrieval_mode = RETRIEVAL_ONLY

        # --- Phân loại độ khó ---
        t_classify = time.perf_counter()
        difficulty = prefetched_difficulty or classify_difficulty(question)
        is_hard = difficulty == "hard"
        timings["classify_ms"] = round((time.perf_counter() - t_classify) * 1000, 1)

        # Điều chỉnh top_k cho bài khó: lấy nhiều ngữ cảnh hơn, có trần để
        # tránh prompt phình to làm chậm và loãng ngữ cảnh.
        effective_top_k = min(top_k * 2, TOP_K_MAX) if is_hard else top_k

        t_retrieval = time.perf_counter()
        documents: list[Document] = []
        if prefetched_documents is not None:
            # V2 orchestration đã retrieve ở node riêng; không retrieve lần 2.
            documents = list(prefetched_documents) if use_rag else []
        elif use_rag:
            documents = self.retriever.retrieve(
                question,
                top_k=effective_top_k,
                min_score=min_score if min_score is not None else MIN_SCORE,
            )
        timings["retrieve_ms"] = round((time.perf_counter() - t_retrieval) * 1000, 1)

        # RAG relevance gate: bài tham khảo cosine thấp = sai dạng, dễ
        # làm model neo đáp án sai -> xét bỏ context.
        if documents and RAG_GATE_COSINE > 0:
            max_cosine = max(d.cosine_score for d in documents)
            if max_cosine < RAG_GATE_COSINE:
                documents = []
                timings["gate_dropped"] = 1

        documents_retrieved = len(documents)
        documents, context = _fit_documents_to_context(
            documents,
            MAX_RAG_CONTEXT_CHARS,
            MAX_CONTEXT_CHARS_HARD if is_hard else MAX_CONTEXT_CHARS,
            include_answer=RAG_CONTEXT_SHOW_ANSWERS,
        )
        timings["context_docs_retrieved"] = documents_retrieved
        timings["context_docs_used"] = len(documents)
        timings["context_chars"] = len(context)
        if documents_retrieved > len(documents):
            timings["context_trimmed"] = documents_retrieved - len(documents)

        sources = [
            Source(
                id=doc.id,
                problem=doc.problem,
                solution_excerpt=doc.solution[:300].strip(),
                score=doc.score,
                cosine_score=doc.cosine_score,
                labels=list(doc.labels),
                subject=doc.subject,
                type=doc.type,
                level=doc.level,
                has_diagram=doc.has_diagram,
            )
            for doc in documents
        ]

        # Chế độ "always": không gọi LLM, chỉ trả bài tương tự.
        if retrieval_mode == "always":
            return _retrieval_answer(
                question=question,
                sources=sources,
                difficulty=difficulty,
                started=started,
                effective_top_k=effective_top_k,
                source=source,
            )

        # Solver-first: SymPy giải trực tiếp bài chắc chắn; LLM chỉ viết
        # lời giải dẫn tới đáp án đã biết. Đây là nguồn chính của độ
        # chính xác cao ở Sprint 2.
        det_started = time.perf_counter()
        det_result = None
        geometry_trace: dict = {
            "geometry_detected": False,
            "question_type": "",
            "parser_status": "NOT_RUN",
            "target_relation": "",
            "target_confidence": None,
            "solver_eligible": None,
            "eligibility_reason": "",
            "selected_solver": "",
            "solver_executed": False,
            "solver_status": "NOT_RUN",
            "solver_result": "",
            "verifier_status": "NOT_RUN",
            "verifier_reason": "",
            "solver_promoted": False,
            "final_source": "LOCAL_LLM",
            "fallback_reason": "",
            "elapsed_ms": 0.0,
        }
        if SOLVER_FIRST_ENABLED and mode == "solve":
            det_result = _solver_first_reference(question)
        # V2 math tools (calculus/probability/number theory...) có thể cung cấp
        # đáp án tất định đã được kiểm tra; dùng làm reference cho LLM.
        if det_result is None and prefetched_tool_result:
            tool_answer = str(prefetched_tool_result.get("answer", "") or "").strip()
            if tool_answer and prefetched_tool_result.get("certain", True):
                det_result = {
                    "kind": "math_tool",
                    "answer": tool_answer,
                    "method": prefetched_tool_result.get("method", "math_tool"),
                }
        if GEOMETRY_SOLVER_ENABLED and det_result is None and prefetched_tool_result is None and mode == "solve":
            try:
                from ai_engine.orchestration.conditions import analyze_question

                _analysis = analyze_question(question)
                geometry_trace["question_type"] = str(_analysis.get("question_type", ""))
                if _analysis.get("question_type") == "geometry":
                    geometry_trace["geometry_detected"] = True
                    from ai_engine.geometry import (
                        GeometryParser,
                        GeometrySolver,
                        GeometryVerifier,
                        SOLVED,
                        VERIFIED,
                    )

                    geo_prob = GeometryParser().parse(question)
                    geometry_trace["parser_status"] = str(getattr(geo_prob, "status", "UNKNOWN"))
                    extraction = getattr(geo_prob, "target_extraction", None)
                    if extraction is not None:
                        targets = getattr(extraction, "requested_targets", None) or []
                        geometry_trace["target_relation"] = str(getattr(targets[0], "relation", "")) if targets else ""
                        geometry_trace["target_confidence"] = getattr(extraction, "target_confidence", None)
                        geometry_trace["solver_eligible"] = bool(getattr(extraction, "solver_eligible", False))
                        geometry_trace["eligibility_reason"] = str(getattr(extraction, "solver_ineligibility_reason", "") or "")
                    geo_sol = GeometrySolver().solve(geo_prob)
                    geometry_trace["solver_executed"] = True
                    geometry_trace["selected_solver"] = str(getattr(geo_sol, "method", "") or "")
                    geometry_trace["solver_status"] = str(getattr(geo_sol, "status", "UNKNOWN"))
                    geometry_trace["solver_result"] = str(getattr(geo_sol, "final_answer", "") or getattr(geo_sol, "exact_expr", "") or "")[:500]
                    geo_ver = GeometryVerifier().verify(geo_prob, geo_sol)
                    geometry_trace["verifier_status"] = str(getattr(geo_ver, "status", "UNKNOWN"))
                    geometry_trace["verifier_reason"] = str(getattr(geo_ver, "detail", "") or "")[:500]
                    target_ok = True
                    if extraction is not None:
                        target_ok = bool(extraction.solver_eligible and extraction.requested_targets and extraction.target_confidence >= 0.55)
                    if geo_sol.status == SOLVED and geo_ver.status == VERIFIED and target_ok:
                        det_result = {
                            "kind": "math_tool",
                            "answer": geo_sol.exact_expr or geo_sol.final_answer,
                            "method": geo_sol.method,
                        }
                        geometry_trace["solver_promoted"] = True
                        geometry_trace["final_source"] = "GEOMETRY_SOLVER_REFERENCE"
                    else:
                        geometry_trace["solver_promoted"] = False
                        geometry_trace["final_source"] = "LOCAL_LLM"
                        if not target_ok:
                            geometry_trace["fallback_reason"] = "target_not_ok"
                        elif geo_sol.status != SOLVED:
                            geometry_trace["fallback_reason"] = f"solver_{str(geo_sol.status).lower()}"
                        elif geo_ver.status != VERIFIED:
                            geometry_trace["fallback_reason"] = f"verifier_{str(geo_ver.status).lower()}"
                        else:
                            geometry_trace["fallback_reason"] = "not_promoted"
            except Exception as error:  # noqa: BLE001 - lỗi geometry tool không làm hỏng pipeline
                geometry_trace["fallback_reason"] = f"exception:{type(error).__name__}"
        timings["solver_first_ms"] = round((time.perf_counter() - det_started) * 1000, 1)
        geometry_trace["elapsed_ms"] = round((time.perf_counter() - det_started) * 1000, 1)

        messages = build_messages(
            question,
            context,
            mode,
            reference_answer=(det_result or {}).get("answer"),
        )

        # Bài khó có thể được đẩy lên provider mạnh hơn (nếu cấu hình).
        generation_providers = providers
        if providers is None and is_hard and HARD_PROVIDERS:
            generation_providers = HARD_PROVIDERS

        kwargs = {
            "providers": generation_providers,
            "model": model,
            "use_cache": use_cache,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        else:
            # Giới hạn output theo mode: gợi ý 3 dòng không cần 3000 tokens.
            kwargs["max_tokens"] = MODE_MAX_TOKENS.get(mode, MAX_OUTPUT_TOKENS)
        # Reasoning: ưu tiên giá trị người dùng truyền, sau đó cấu hình chung,
        # cuối cùng là mức riêng cho bài khó. Chuỗi rỗng = không gửi tham số.
        effective_reasoning = (
            reasoning_effort or REASONING_EFFORT or (
                REASONING_EFFORT_HARD if is_hard else ""
            )
        )
        if effective_reasoning:
            kwargs["reasoning_effort"] = effective_reasoning

        # Quyết định có dùng self-consistency hay không.
        if self_consistency is None:
            use_self_consistency = SELF_CONSISTENCY or (
                is_hard and SELF_CONSISTENCY_AUTO_HARD
            )
        else:
            use_self_consistency = bool(self_consistency)
        use_self_consistency = use_self_consistency and SELF_CONSISTENCY_N > 1

        # Nếu dùng self-consistency, chạy generator N lần và bỏ phiếu đáp án.
        try:
            if use_self_consistency:
                # Chạy song song N lần: wall-time = max thay vì sum.
                all_results: list = []
                with ThreadPoolExecutor(
                    max_workers=min(SELF_CONSISTENCY_N, 4)
                ) as pool:
                    futures = [
                        pool.submit(self.generator, messages, **kwargs)
                        for _ in range(SELF_CONSISTENCY_N)
                    ]
                    all_results = [future.result() for future in futures]

                # Gom phiếu theo đáp án tương đương (0.5 và \frac{1}{2} là một),
                # tránh chia phiếu chỉ vì khác cách viết.
                votes: list[tuple[str, int]] = []
                for candidate in all_results:
                    boxed = extract_boxed(candidate.text)
                    if not boxed:
                        continue
                    for position, (representative, count) in enumerate(votes):
                        if answers_equivalent(boxed, representative):
                            votes[position] = (representative, count + 1)
                            break
                    else:
                        votes.append((boxed, 1))

                if votes:
                    representative, _ = max(votes, key=lambda item: item[1])
                    result = next(
                        candidate
                        for candidate in all_results
                        if extract_boxed(candidate.text)
                        and answers_equivalent(
                            extract_boxed(candidate.text), representative
                        )
                    )
                else:
                    result = all_results[0]
            else:
                result = self.generator(messages, **kwargs)
            # Lọc mã vẽ hình + gói LaTeX trần tả vào $...$ để Web UI render đúng.
            result.text = _clean_answer_text(result.text)
        except router.AllProvidersFailed:
            # Hết quota/mất mạng: nếu cấu hình cho phép, trả bài tương tự thay
            # vì làm hỏng cả câu trả lời.
            if retrieval_mode in {"always", "fallback"}:
                return _retrieval_answer(
                    question=question,
                    sources=sources,
                    difficulty=difficulty,
                    started=started,
                    effective_top_k=effective_top_k,
                    source=source,
                    reason="Không gọi được LLM nào (hết quota hoặc lỗi kết nối).",
                )
            raise

        # --- BƯỚC XÁC MINH TỰ ĐỘNG ---
        final_answer = extract_boxed(result.text)
        verification = None
        verify_started = time.perf_counter()

        # Solver-first: đáp án đã biết -> override boxed và gắn verified.
        if det_result:
            try:
                result_text, det_answer, corrected = _apply_solver_first(
                    result.text, det_result
                )
                result.text = result_text
                final_answer = det_answer
                verification = VerificationResult(
                    STATUS_VERIFIED,
                    "sympy_solve",
                    (
                        "Đáp án được SymPy giải trực tiếp từ đề bài"
                        + (
                            " — model đưa đáp án khác, đã thay."
                            if corrected
                            else "."
                        )
                    ),
                    retried=corrected,
                )
            except Exception:  # noqa: BLE001 - không chắc: verify thường
                det_result = None

        # Answer linter: chỉ báo lỗi chắc chắn (xác suất > 100%, đại lượng âm...).
        linter_started = time.perf_counter()
        linter_issues: list[str] = []
        if final_answer:
            try:
                from answer_linter import lint_answer

                linter_issues = lint_answer(question, final_answer)
            except Exception:  # noqa: BLE001
                linter_issues = []
        timings["linter_ms"] = round((time.perf_counter() - linter_started) * 1000, 1)

        if verification is None:
            if final_answer and VERIFY_ENABLED and VERIFY_MODE != "off":
                verification = verify_answer(question, result.text, final_answer)

        # Repair: kích hoạt khi verifier chắc chắn fail hoặc linter chắc chắn.
        repair_reason = ""
        if verification is not None and verification.status == STATUS_FAILED:
            repair_reason = verification.detail
        elif (
            linter_issues
            and VERIFY_ENABLED
            and VERIFY_MODE != "off"
            and (verification is None or verification.status != STATUS_VERIFIED)
        ):
            repair_reason = "Đáp án có vấn đề: " + "; ".join(linter_issues)

        # Chỉ sửa lời giải khi repar được phép (không khi đáp án tất định đã đúng).
        if repair_reason and VERIFY_MAX_RETRIES > 0 and not det_result:
            repair_started = time.perf_counter()
            if verification is None:
                verification = VerificationResult(
                    STATUS_UNVERIFIED, "linter", repair_reason, retried=True
                )
            else:
                verification.retried = True
            try:
                repair_messages = build_repair_messages(
                    question,
                    result.text,
                    repair_reason,
                    context,
                )
                repair_kwargs = dict(kwargs, max_tokens=REPAIR_MAX_TOKENS)
                repaired = self.generator(repair_messages, **repair_kwargs)
            except Exception:  # noqa: BLE001 - giữ lời giải cũ nếu retry lỗi
                repaired = None
            timings["repair_ms"] = round((time.perf_counter() - repair_started) * 1000, 1)

            if repaired is not None:
                repaired.text = _clean_answer_text(repaired.text)
            repaired_answer = (
                extract_boxed(repaired.text) if repaired is not None else ""
            )
            if repaired is not None and repaired_answer:
                repaired_verification = verify_answer(
                    question, repaired.text, repaired_answer
                )
                repaired_verification.retried = True
                result = repaired
                final_answer = repaired_answer
                verification = repaired_verification
        timings["verify_ms"] = round((time.perf_counter() - verify_started) * 1000, 1)

        # Thiếu \boxed{} (model không đưa đáp án cuối): chạy một lần repair
        # CHỈ để lấy lại đáp án — nguồn lỗi phổ biến nhất ở bài Level 4-5.
        if (
            not final_answer
            and not det_result
            and VERIFY_MAX_RETRIES > 0
        ):
            repair_started = time.perf_counter()
            try:
                if getattr(result, "truncated", False):
                    # Bị cắt vì hết token: xin viết tiếp thật ngắn, không gửi
                    # lại context RAG để tránh model lan man tiếp.
                    tail = (result.text or "")[-600:]
                    repair_messages = [
                        {
                            "role": "system",
                            "content": (
                                "Bạn là MathMind. Hãy viết tiếp lời giải ĐANG DỞ "
                                "một cách ngắn gọn và kết thúc bằng đúng một "
                                "\\boxed{...} chứa đáp án cuối cùng."
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"Đề bài:\n{question}\n\n"
                                f"Phần lời giải đang viết dở (có thể bị cắt):\n...{tail}\n\n"
                                "Viết tiếp thật ngắn, không giải lại từ đầu, "
                                "kết thúc bằng đúng một \\boxed{...}."
                            ),
                        },
                    ]
                    repair_tokens = min(REPAIR_MAX_TOKENS, 320)
                else:
                    repair_messages = build_repair_messages(
                        question,
                        result.text,
                        "Thiếu đáp án cuối cùng trong \\boxed{}.",
                        context,
                    )
                    repair_tokens = REPAIR_MAX_TOKENS
                repair_kwargs = dict(kwargs, max_tokens=repair_tokens)
                repaired = self.generator(repair_messages, **repair_kwargs)
                if repaired is not None:
                    repaired.text = _clean_answer_text(repaired.text)
                repaired_answer = (
                    extract_boxed(repaired.text) if repaired is not None else ""
                )
                if repaired is not None and repaired_answer:
                    result = repaired
                    final_answer = repaired_answer
                    verification = (
                        verify_answer(question, repaired.text, repaired_answer)
                        if VERIFY_ENABLED and VERIFY_MODE != "off"
                        else VerificationResult(
                            STATUS_UNVERIFIED,
                            "none",
                            "Verifier đang tắt.",
                            retried=True,
                        )
                    )
                    verification.retried = True
                    timings["repair_ms"] = round(
                        (time.perf_counter() - repair_started) * 1000, 1
                    )
            except Exception:  # noqa: BLE001 - repair lỗi: giữ nguyên lời giải
                pass
        # Gói LaTeX trần tả trong chi tiết kiểm chứng vào $...$
        if verification is not None and verification.detail:
            verification.detail = wrap_math_segments(verification.detail)
        # -------------------------------------

        # --- VẼ HÌNH 2D (on-demand, không chặn câu trả lời) ---
        figure = None
        geometry_started = time.perf_counter()
        if draw and GEOMETRY_ENABLED:
            try:
                from geometry import is_3d_geometry_problem, is_geometry_problem
                from geometry_pipeline import create_figure

                if not is_3d_geometry_problem(question) and is_geometry_problem(
                    question
                ):
                    figure = create_figure(
                        question,
                        result.text,
                        output_path=None,
                        providers=providers,
                        model=model,
                        use_cache=use_cache,
                    )
            except Exception:  # noqa: BLE001 - không làm hỏng câu trả lời chính
                figure = None
        timings["geometry_ms"] = round((time.perf_counter() - geometry_started) * 1000, 1)
        # ------------------------------------

        elapsed = time.perf_counter() - started
        usage = getattr(result, "usage", {}) or {}
        timings["total_ms"] = round(elapsed * 1000, 1)
        timings["llm_ms"] = round(getattr(result, "latency", 0.0) * 1000, 1)
        final_result = RAGAnswer(
            question=question,
            answer=result.text,
            final_answer=wrap_math_segments(final_answer),
            sources=sources,
            provider=result.provider,
            model=result.model,
            cached=result.cached,
            used_rag=bool(documents),
            truncated=getattr(result, "truncated", False),
            verification=verification,
            figure=figure,
            attempts=getattr(result, "attempts", []),
            difficulty=difficulty,
            latency=round(elapsed, 2),
            top_k=effective_top_k,
            reasoning_effort=effective_reasoning or "",
            usage=usage,
            timings=timings,
            geometry_trace=locals().get("geometry_trace", {}),
        )
        if answer_cache_key:
            try:
                self._answer_cache_set(answer_cache_key, final_result)
            except Exception:  # noqa: BLE001 - cache lỗi không làm hỏng câu trả lời
                answer_cache_key = ""
        log_run(
            build_record(
                source=source,
                question=question[:800],
                provider=result.provider,
                model=result.model,
                latency=round(elapsed, 2),
                llm_latency=round(getattr(result, "latency", 0.0), 2),
                cached=result.cached,
                used_rag=bool(documents),
                num_sources=len(documents),
                truncated=getattr(result, "truncated", False),
                difficulty=difficulty,
                top_k=effective_top_k,
                reasoning_effort=effective_reasoning or "",
                self_consistency=bool(use_self_consistency),
                prompt_version=PROMPT_VERSION,
                solver_first=bool(det_result),
                final_answer=final_answer[:200],
                verification=verification.status if verification else None,
                verification_method=verification.method if verification else None,
                verification_retried=(
                    verification.retried if verification else False
                ),
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                total_tokens=usage.get("total_tokens", 0),
                timings=timings,
            )
        )
        return final_result

    def answer_stream(
        self,
        question: str,
        top_k: int = TOP_K,
        min_score: float | None = None,
        use_rag: bool = True,
        providers: list[str] | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        reasoning_effort: str | None = None,
        source: str = "web",
        mode: str = "solve",
    ):
        """Stream từng bước giải cho UI.

        Thứ tự event: ``stage`` (classify) → ``sources`` → ``stage`` (generate)
        → ``stage``/meta (provider) → nhiều ``delta`` → ``verification``
        → ``done``. Nếu hết LLM: ``fallback`` → ``delta`` → ``done``.
        """
        question = str(question).strip()
        if not question:
            raise ValueError("Câu hỏi rỗng")
        started = time.perf_counter()

        difficulty = classify_difficulty(question)
        is_hard = difficulty == "hard"
        effective_top_k = min(top_k * 2, TOP_K_MAX) if is_hard else top_k
        yield {
            "type": "stage",
            "stage": "classify",
            "difficulty": difficulty,
            "top_k": effective_top_k,
        }

        documents: list[Document] = []
        if use_rag:
            documents = self.retriever.retrieve(
                question,
                top_k=effective_top_k,
                min_score=min_score if min_score is not None else MIN_SCORE,
            )
        documents, context = _fit_documents_to_context(
            documents,
            MAX_RAG_CONTEXT_CHARS,
            MAX_CONTEXT_CHARS_HARD if is_hard else MAX_CONTEXT_CHARS,
        )
        sources = [
            Source(
                id=doc.id,
                problem=doc.problem,
                solution_excerpt=doc.solution[:300].strip(),
                score=doc.score,
                cosine_score=doc.cosine_score,
                labels=list(doc.labels),
                subject=doc.subject,
                type=doc.type,
                level=doc.level,
                has_diagram=doc.has_diagram,
            )
            for doc in documents
        ]
        source_payload = [
            {
                "id": item.id,
                "problem": item.problem,
                "solution_excerpt": item.solution_excerpt,
                "score": round(item.score, 4),
                "cosine_score": round(item.cosine_score, 4),
                "labels": item.labels,
                "subject": item.subject,
                "type": item.type,
                "level": item.level,
                "has_diagram": item.has_diagram,
            }
            for item in sources
        ]
        yield {
            "type": "sources",
            "sources": source_payload,
            "used_rag": bool(documents),
        }

        det_started = time.perf_counter()
        det_result = None
        if SOLVER_FIRST_ENABLED and mode == "solve":
            det_result = _solver_first_reference(question)
        stream_timings = {
            "solver_first_ms": round((time.perf_counter() - det_started) * 1000, 1)
        }
        messages = build_messages(
            question,
            context,
            mode,
            reference_answer=(det_result or {}).get("answer"),
        )

        generation_providers = providers
        if providers is None and is_hard and HARD_PROVIDERS:
            generation_providers = HARD_PROVIDERS
        effective_reasoning = (
            reasoning_effort or REASONING_EFFORT or (
                REASONING_EFFORT_HARD if is_hard else ""
            )
        )
        yield {
            "type": "stage",
            "stage": "generate",
            "reasoning_effort": effective_reasoning or "",
        }

        effective_max_tokens = (
            max_tokens if max_tokens is not None
            else MODE_MAX_TOKENS.get(mode, MAX_OUTPUT_TOKENS)
        )
        collected: list[str] = []
        resolved_provider = ""
        resolved_model = ""
        attempts: list = []
        latency = 0.0
        try:
            stream = router.generate_stream(
                messages,
                providers=generation_providers,
                model=model,
                temperature=temperature,
                max_tokens=effective_max_tokens,
                reasoning_effort=effective_reasoning or None,
            )
            for event in stream:
                kind = event.get("type")
                if kind == "meta":
                    resolved_provider = event.get("provider", "")
                    resolved_model = event.get("model", "")
                    yield {
                        "type": "stage",
                        "stage": "generate",
                        "provider": resolved_provider,
                        "model": resolved_model,
                        "latency": event.get("latency", 0),
                    }
                elif kind == "delta":
                    collected.append(event.get("text") or "")
                    yield event
                elif kind == "error":
                    yield event
                elif kind == "done":
                    attempts = event.get("attempts", [])
                    latency = float(event.get("latency", 0.0) or 0.0)
        except router.AllProvidersFailed as error:
            if RETRIEVAL_ONLY in {"always", "fallback"}:
                text = wrap_math_segments(
                    "Không gọi được LLM nào (hết quota hoặc lỗi kết nối).\n\n"
                    + _retrieval_only_text(sources)
                )
                elapsed = time.perf_counter() - started
                log_run(
                    build_record(
                        source=source,
                        question=question[:800],
                        provider="retrieval",
                        model="retrieval-only",
                        latency=round(elapsed, 2),
                        llm_latency=0.0,
                        cached=False,
                        used_rag=bool(documents),
                        num_sources=len(sources),
                        truncated=False,
                        difficulty=difficulty,
                        top_k=effective_top_k,
                        reasoning_effort="",
                        self_consistency=False,
                        prompt_version=PROMPT_VERSION,
                        final_answer="",
                        verification=None,
                        verification_method=None,
                        verification_retried=False,
                        prompt_tokens=0,
                        completion_tokens=0,
                        total_tokens=0,
                    )
                )
                yield {
                    "type": "fallback",
                    "reason": "all_providers_failed",
                }
                yield {"type": "delta", "text": text}
                yield {
                    "type": "done",
                    "answer": text,
                    "final_answer": "",
                    "provider": "retrieval",
                    "model": "retrieval-only",
                    "latency": round(elapsed, 2),
                    "difficulty": difficulty,
                    "used_rag": bool(documents),
                    "attempts": attempts,
                    "verification": None,
                }
                return
            yield {
                "type": "error",
                "error": str(error),
                "kind": "all_providers_failed",
            }
            return

        full_text = "".join(collected)
        # Lọc mã vẽ hình + gói LaTeX trần tả vào $...$ để Web UI render đúng.
        full_text = _clean_answer_text(full_text)
        elapsed = time.perf_counter() - started

        # Solver-first: thay boxed bằng đáp án tất định nếu model đưa khác.
        if det_result:
            try:
                full_text, det_answer, corrected = _apply_solver_first(
                    full_text, det_result
                )
                final_answer = det_answer
                verification = VerificationResult(
                    STATUS_VERIFIED,
                    "sympy_solve",
                    (
                        "Đáp án được SymPy giải trực tiếp từ đề bài"
                        + (
                            " — model đưa đáp án khác, đã thay."
                            if corrected
                            else "."
                        )
                    ),
                    retried=corrected,
                )
            except Exception:  # noqa: BLE001 - fallback verify thường
                det_result = None
                final_answer = extract_boxed(full_text)
                verification = None
        else:
            final_answer = extract_boxed(full_text)
            verification = None

        # Thiếu \boxed{} (model không đưa đáp án cuối): một lượt repair ngắn
        # với tối đa REPAIR_MAX_TOKENS để lấy lại đáp án.
        if (
            verification is None
            and not final_answer
            and mode == "solve"
            and VERIFY_MAX_RETRIES > 0
        ):
            try:
                repair_effort = effective_reasoning or None
                repair_kwargs = {
                    "providers": generation_providers,
                    "model": model,
                    "temperature": temperature,
                    "max_tokens": REPAIR_MAX_TOKENS,
                    "use_cache": True,
                }
                if repair_effort:
                    repair_kwargs["reasoning_effort"] = repair_effort
                repair_messages = build_repair_messages(
                    question,
                    full_text,
                    "Thiếu đáp án cuối cùng trong \\boxed{}.",
                    context,
                )
                repaired = self.generator(repair_messages, **repair_kwargs)
                repaired_text = getattr(repaired, "text", "") or ""
                if repaired_text:
                    repaired_text = _clean_answer_text(repaired_text)
                    repaired_answer = extract_boxed(repaired_text)
                    if repaired_answer:
                        full_text = repaired_text
                        final_answer = repaired_answer
            except Exception:  # noqa: BLE001 - repair lỗi: giữ câu trả lời gốc
                pass

        if verification is None and final_answer and VERIFY_ENABLED and VERIFY_MODE != "off":
            yield {"type": "stage", "stage": "verify"}
            try:
                verification = verify_answer(question, full_text, final_answer)
            except Exception:  # noqa: BLE001 - verifier không được làm hỏng stream
                verification = None

        verification_payload = (
            {
                "status": verification.status,
                "method": verification.method,
                "detail": wrap_math_segments(verification.detail)
                if verification is not None and verification.detail
                else verification.detail,
                "retried": verification.retried,
            }
            if verification is not None
            else None
        )
        yield {"type": "verification", "verification": verification_payload}

        log_run(
            build_record(
                source=source,
                question=question[:800],
                provider=resolved_provider or "retrieval",
                model=resolved_model or "stream",
                latency=round(elapsed, 2),
                llm_latency=round(latency, 2),
                cached=False,
                used_rag=bool(documents),
                num_sources=len(sources),
                truncated=False,
                difficulty=difficulty,
                top_k=effective_top_k,
                reasoning_effort=effective_reasoning or "",
                self_consistency=False,
                prompt_version=PROMPT_VERSION,
                solver_first=bool(det_result),
                timings=stream_timings,
                final_answer=final_answer[:200] if final_answer else "",
                verification=verification.status if verification else None,
                verification_method=verification.method if verification else None,
                verification_retried=verification.retried if verification else False,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
            )
        )
        yield {
            "type": "done",
            "answer": full_text,
            "final_answer": wrap_math_segments(final_answer or ""),
            "provider": resolved_provider or "retrieval",
            "model": resolved_model or "stream",
            "latency": round(elapsed, 2),
            "difficulty": difficulty,
            "used_rag": bool(documents),
            "attempts": attempts,
            "verification": verification_payload,
        }
