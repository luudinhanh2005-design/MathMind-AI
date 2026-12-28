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
    try:
        # Nạp trước SymPy/parser của lớp ràng buộc để request đầu không bị
        # chậm thêm vài chục ms khi kiểm tra nghiệm phương trình.
        from math_constraints import warmup as warmup_constraints

        warmup_constraints()
    except Exception:  # noqa: BLE001 - warmup ràng buộc lỗi thì bỏ qua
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


def _normalize_calc_text(text: str) -> str:
    s = (text or "").strip()
    if not s:
        return ""
    s = s.replace("$", "")
    # common unicode/math symbols
    repl = {
        "−": "-",
        "×": "*",
        "·": "*",
        "÷": "/",
        "＝": "=",
        "：": ":",
        "，": ",",
        "π": "pi",
    }
    for k, v in repl.items():
        s = s.replace(k, v)
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("\\div", "/")
    s = s.replace("\\pi", "pi")
    # remove LaTeX spacing
    s = re.sub(r"\\[,;! ]", "", s)
    # fractions: \frac{a}{b} -> ((a)/(b))
    for _ in range(6):
        m = re.search(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", s)
        if not m:
            break
        s = s[: m.start()] + f"(({m.group(1)})/({m.group(2)}))" + s[m.end() :]
    # sqrt: \sqrt{x} -> sqrt(x), \sqrt[n]{x} -> root(x,n)
    for _ in range(6):
        m = re.search(r"\\sqrt\[([^\]]+)\]\{([^{}]+)\}", s)
        if not m:
            break
        s = s[: m.start()] + f"root(({m.group(2)}),({m.group(1)}))" + s[m.end() :]
    for _ in range(6):
        m = re.search(r"\\sqrt\{([^{}]+)\}", s)
        if not m:
            break
        s = s[: m.start()] + f"sqrt({m.group(1)})" + s[m.end() :]
    # powers with braces: x^{2} -> x**(2)
    s = re.sub(r"\^\{([^{}]+)\}", r"**(\1)", s)
    # simple power: x^2 -> x**2
    s = re.sub(r"\^([0-9A-Za-z]+)", r"**\1", s)
    # remove remaining braces used as grouping in simple cases
    s = s.replace("{", "(").replace("}", ")")
    # trailing equation marker from user input
    s = re.sub(r"\s*=\s*\?$", "", s)
    s = s.strip()
    if s.endswith("="):
        s = s[:-1].strip()
    return s


def _try_matrix_answer(question: str) -> dict | None:
    """Giải ma trận bằng SymPy: định thức, nghịch đảo, hạng.

    Chấp nhận r"\begin{pmatrix} ... \end{pmatrix}" (từ OCR/VLM) hoặc "[[...]]".
    Chạy deterministic, không gọi LLM, không tốn quota.
    """
    import sympy as sp

    text = question.strip()
    m = re.search(r"\\begin\{(pmatrix|bmatrix|vmatrix|matrix)\}(.*?)\\end\{\1\}", text, re.S)
    if not m:
        m = re.search(r"\[\[\s*(.*?)\s*\]\]", text, re.S)
        if not m:
            return None
        inner = m.group(1)
        row_strs = [r.strip() for r in re.split(r"\]\s*\s*\[" , inner) if r.strip()]
    else:
        inner = m.group(2)
        row_strs = [r.strip() for r in inner.split("\\\\") if r.strip()]

    if not row_strs:
        return None

    matrix_rows = []
    ncols = None
    for row in row_strs:
        cells = [c.strip() for c in row.split("&") if c.strip()]
        if ncols is None:
            ncols = len(cells)
        elif len(cells) != ncols:
            return None
        try:
            matrix_rows.append([sp.sympify(c) for c in cells])
        except Exception:
            return None

    if not matrix_rows or ncols is None or ncols < 1:
        return None

    try:
        mat = sp.Matrix(matrix_rows)
    except Exception:
        return None

    lower = text.lower()
    is_det = any(k in lower for k in ("định thức", "determinant", "det "))
    is_inv = any(k in lower for k in ("nghịch đảo", "inverse"))
    is_rank = any(k in lower for k in ("hạng", "rank"))

    if not (is_det or is_inv or is_rank):
        # Mặc định: nếu chỉ có ma trận và số, tính định thức (ma trận vuông)
        if mat.rows == mat.cols and not any(k in lower for k in ("cộng", "nhân", "trừ", "chia")):
            is_det = True

    try:
        if is_det:
            val = mat.det()
            final = sp.sstr(val)
        elif is_inv:
            if mat.det() == 0:
                final = "Ma trận không khả nghịch (định thức = 0)"
            else:
                final = sp.sstr(mat.inv())
        elif is_rank:
            final = sp.sstr(mat.rank())
        else:
            return None
    except Exception:
        return None

    return _calculator_payload(question, final)


def _calculator_payload(question: str, final: str) -> dict:
    return {
        "question": question,
        "answer": final,
        "final_answer": final,
        "provider": "calculator",
        "model": "sympy",
        "sources": [],
        "difficulty": "easy",
        "verification": {
            "status": "pass",
            "method": "sympy",
            "detail": "Tính toán trực tiếp bằng SymPy",
            "retried": False,
            "constraint_results": [],
        },
        "explanation": "",
        "graph_svg": None,
        "graph_series": [],
        "graph_kind": None,
        "graph_points": [],
        "graph_parameter": None,
        "graph_explain": "",
        "graph_url": None,
        "graph_links": [],
        "graph_mode": "off",
        "graph_payload": None,
        "timings": {"calculator_ms": 0.0},
        "cache_hit": False,
        "retrieval_only": False,
        "mode": "solve",
        "used_context_chars": 0,
        "budget": {},
        "pipeline": "calculator",
        "orchestration": {"strategy": "calculator"},
        "math_tool": {"name": "sympy", "ok": True},
        "used_math_tool": True,
        "self_consistency": False,
        "consistency_runs": 0,
        "consistency_agreement": 0.0,
        "consistency_samples": [],
        "answer_kind": "math",
        "scope": {"is_math": True, "confidence": 1.0, "reason": "calculator"},
        "solution": {},
    }


def _looks_like_math_query(text: str) -> bool:
    s = _normalize_calc_text(text)
    if not s:
        return False
    # has math chars
    if not re.search(r"[0-9+\-*/^=().,%]|sqrt|sin|cos|tan|log|ln|pi", s.lower()):
        return False
    # avoid long natural-language questions
    letters = re.findall(r"[A-Za-zÀ-ỹ]", text)
    if len(letters) > 24 and not re.search(r"[=^]|sqrt|frac|\\|pmatrix|matrix", text):
        # likely sentence; still allow if contains equation
        if "=" not in s:
            return False
    return True


def _try_calculator_answer(question: str) -> dict | None:
    raw = (question or "").strip()
    if not raw:
        return None
    if not _looks_like_math_query(raw):
        return None

    # Ma trận: định thức / nghịch đảo / hạng (deterministic, không gọi LLM).
    mat = _try_matrix_answer(raw)
    if mat is not None:
        return mat

    expr_text = _normalize_calc_text(raw)
    if not expr_text:
        return None
    # block obviously unsafe chars
    if re.search(r"[^0-9A-Za-z_+\-*/().,= <>\s]", expr_text):
        # allow only simple math tokens after normalization
        return None

    try:
        import sympy as sp
        from sympy.parsing.sympy_parser import (
            implicit_multiplication_application,
            parse_expr,
            standard_transformations,
        )

        transformations = standard_transformations + (implicit_multiplication_application,)
        local = {
            "sqrt": sp.sqrt,
            "root": lambda x, n: sp.root(x, n),
            "pi": sp.pi,
            "sin": sp.sin,
            "cos": sp.cos,
            "tan": sp.tan,
            "cot": sp.cot,
            "log": sp.log,
            "ln": sp.log,
            "abs": sp.Abs,
        }

        def _parse(s: str):
            return parse_expr(s, local_dict=local, transformations=transformations, evaluate=True)

        answer_text = None
        if "=" in expr_text:
            left_s, right_s = expr_text.split("=", 1)
            left_s, right_s = left_s.strip(), right_s.strip()
            if left_s and right_s:
                left = _parse(left_s)
                right = _parse(right_s)
                symbols = sorted((left.free_symbols | right.free_symbols), key=lambda x: x.name)
                if symbols:
                    sol = sp.solve(sp.Eq(left, right), symbols, dict=True)
                    if sol is not None:
                        if len(sol) == 0:
                            answer_text = "Vô nghiệm"
                        elif len(sol) == 1 and len(symbols) == 1:
                            sym = symbols[0]
                            val = sol[0].get(sym)
                            answer_text = f"{sym.name} = {sp.sstr(val)}" if val is not None else str(sol[0])
                        else:
                            parts = []
                            for item in sol:
                                part = ", ".join(f"{sp.sstr(k)} = {sp.sstr(v)}" for k, v in item.items())
                                parts.append(part)
                            answer_text = "; ".join(parts)
                else:
                    # numeric equality check
                    val = sp.simplify(left - right)
                    answer_text = "Đúng" if val == 0 else "Sai"
        else:
            node = _parse(expr_text)
            simplified = sp.simplify(node)
            # keep exact when possible; also show decimal for numeric
            if simplified.free_symbols:
                answer_text = sp.sstr(simplified)
            else:
                exact = sp.sstr(simplified)
                try:
                    approx = sp.N(simplified, 12)
                    approx_s = sp.sstr(approx)
                    if approx_s != exact and approx.is_number:
                        answer_text = exact
                    else:
                        answer_text = exact
                except Exception:
                    answer_text = exact

        if not answer_text:
            return None
        # make a clean final answer
        final = answer_text.strip()
        return {
            "question": raw,
            "answer": final,
            "final_answer": final,
            "provider": "calculator",
            "model": "sympy",
            "sources": [],
            "difficulty": "easy",
            "verification": {
                "status": "pass",
                "method": "sympy",
                "detail": "Tính toán trực tiếp bằng SymPy",
                "retried": False,
                "constraint_results": [],
            },
            "explanation": "",
            "graph_svg": None,
            "graph_series": [],
            "graph_kind": None,
            "graph_points": [],
            "graph_parameter": None,
            "graph_explain": "",
            "graph_url": None,
            "graph_links": [],
            "graph_mode": "off",
            "graph_payload": None,
            "query_variants": [],
            "retrieval_scores": [],
            "timings": {"calculator_ms": 0.0},
            "cache_hit": False,
            "retrieval_only": False,
            "mode": "solve",
            "used_context_chars": 0,
            "budget": {},
            "pipeline": "calculator",
            "orchestration": {"strategy": "calculator"},
            "math_tool": {"name": "sympy", "ok": True},
            "used_math_tool": True,
            "self_consistency": False,
            "consistency_runs": 0,
            "consistency_agreement": 0.0,
            "consistency_samples": [],
            "answer_kind": "math",
            "scope": {"is_math": True, "confidence": 1.0, "reason": "calculator"},
            "solution": {},
        }
    except Exception:
        return None


def _deterministic_geometry_solution(question: str) -> dict | None:
    """Lời giải tất định cho bài hình học phẳng nhận dạng được.

    Tránh đẩy cả bài chứng minh + tính toán (mà model local hay tính sai) sang
    LLM khi builder đã có lời giải chính xác bằng SymPy.
    """
    try:
        from geometry_pipeline import is_plane_geometry_problem

        if not is_plane_geometry_problem(question):
            return None
        from ai_engine.steps import build_solution

        solution = build_solution(question)
    except Exception:  # noqa: BLE001 - lỗi builder thì rơi về luồng thường
        return None
    if solution and solution.get("source") == "sympy":
        return solution
    return None


def _deterministic_geometry_payload(question: str, solution: dict, started: float) -> dict:
    conclusion = str(solution.get("conclusion") or "")
    elapsed = round(time.perf_counter() - started, 3)
    timings = {"builder_ms": round(elapsed * 1000, 1), "total_ms": round(elapsed * 1000, 1)}
    return {
        "question": question,
        "answer": conclusion,
        "final_answer": conclusion,
        "sources": [],
        "provider": "deterministic_steps",
        "model": "sympy_steps",
        "cached": False,
        "used_rag": False,
        "truncated": False,
        "verification": {
            "status": "verified",
            "method": "sympy_steps",
            "detail": "Lời giải dựng tất định và kiểm tra bằng SymPy.",
            "retried": False,
            "constraint_results": [],
        },
        "figure": None,
        "explanation": "",
        "difficulty": "easy",
        "latency": elapsed,
        "top_k": 0,
        "reasoning_effort": "",
        "usage": {},
        "attempts": [],
        "timings": timings,
        "constraint_violations": [],
        "evaluation": {
            "status": "PASS",
            "score": 1.0,
            "reasons": [],
            "checks": [],
            "needs_cloud": False,
        },
        "model_source": "deterministic",
        "inference_device": "",
        "fallback_used": False,
        "fallback_reason": "",
        "execution_status": "ok",
        "question_type": "geometry",
        "scope": {
            "is_math": True,
            "confidence": 1.0,
            "reason": "geometry_step_builder",
        },
        "solution": solution,
        "visualizations": _build_visualizations(solution, question),
    }


def _build_visualizations(solution: dict | None, question: str = "") -> list[dict]:
    """Build VisualizationSpec v1 from verified solution graph (legacy adapter)."""
    if not isinstance(solution, dict):
        return []
    specs = solution.get("visualizations")
    if isinstance(specs, list) and specs:
        try:
            from app.schemas.visualization import VisualizationSpec
            from app.services.visualization_engine import validate_spec

            validated: list[dict] = []
            for raw_spec in specs:
                try:
                    spec = VisualizationSpec.model_validate(raw_spec)
                except Exception:  # noqa: BLE001
                    continue
                if validate_spec(spec):
                    continue
                validated.append(spec.model_dump(mode="json"))
            if validated:
                return validated
        except Exception:  # noqa: BLE001 - visualization failure must not break solving
            pass
    graph = solution.get("graph")
    if not isinstance(graph, dict):
        return []
    try:
        from app.services.visualization_engine import spec_from_legacy_graph

        step_ids = [
            str(item.get("id"))
            for item in (solution.get("steps") or [])
            if isinstance(item, dict) and item.get("id")
        ]
        spec = spec_from_legacy_graph(
            graph,
            title=str(solution.get("title") or "Đồ thị hàm số"),
            step_ids=step_ids,
        )
        if spec is None:
            return []
        return [spec.model_dump(mode="json")]
    except Exception:  # noqa: BLE001 - visualization failure must not break solving
        return []


def _attach_verification_checklist(result: dict, question: str) -> dict:
    """Gắn checklist kiểm chứng 4 nhóm vào ``result["verification"]``.

    Chạy cho mọi đường trả kết quả (math tools, orchestrator, pipeline) để
    giao diện luôn có bằng chứng kiểm chứng cạnh lời giải.
    """
    if not isinstance(result, dict):
        return result
    verification = result.get("verification")
    if not isinstance(verification, dict):
        return result
    try:
        from math_constraints.checklist import ensure_verification_checklist

        ensure_verification_checklist(
            verification,
            question=question,
            answer=str(result.get("final_answer") or result.get("answer") or ""),
            solution=result.get("solution") or "",
        )
    except Exception:  # noqa: BLE001 - checklist lỗi không được làm hỏng việc giải
        pass
    return result


def _attach_solution(result: dict, question: str) -> dict:
    """Gắn lời giải từng bước vào payload mà không làm thay đổi ``answer``.

    Builder tất định chạy trước; nếu không nhận dạng được dạng bài thì tách
    các bước đã có trong lời giải model. Không gọi thêm LLM, không bịa bước.
    """
    if not isinstance(result, dict):
        return result
    if result.get("solution"):
        if "visualizations" not in result:
            result["visualizations"] = _build_visualizations(
                result.get("solution"), question
            )
        return _attach_verification_checklist(result, question)
    if str(result.get("provider", "")) == "scope_guard":
        result["solution"] = {}
        result["visualizations"] = []
        return result
    try:
        from ai_engine.steps import build_solution

        solution = build_solution(question, str(result.get("answer", "") or ""))
    except Exception:  # noqa: BLE001 - step builder lỗi không được làm hỏng request
        solution = None
    result["solution"] = solution or {}
    result["visualizations"] = _build_visualizations(solution, question)
    # Lời giải dựng tất định bằng SymPy là nguồn đáng tin hơn câu trả lời model
    # (model local từng tính sai 45° và chèn mã vẽ hình). Ghi đè answer/final_answer
    # để không còn đáp án sai lọt ra ngoài, kể cả khi frontend không dùng steps.
    if (
        solution
        and solution.get("source") == "sympy"
        and str(result.get("provider", "")) != "scope_guard"
    ):
        conclusion = str(solution.get("conclusion") or "").strip()
        if conclusion:
            result["answer"] = conclusion
            result["final_answer"] = conclusion
    return _attach_verification_checklist(result, question)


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
        blocked["visualizations"] = []
        return blocked

    calc = _try_calculator_answer(question)
    if calc is not None:
        elapsed = time.perf_counter() - started
        calc["latency"] = round(elapsed, 3)
        timings = dict(calc.get("timings") or {})
        timings["total_ms"] = round(elapsed * 1000, 1)
        calc["timings"] = timings
        return _attach_solution(calc, question)

    if provider is None and not explain:
        det_solution = _deterministic_geometry_solution(question)
        if det_solution is not None:
            return _attach_verification_checklist(
                _deterministic_geometry_payload(question, det_solution, started),
                question,
            )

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
            "visualizations": [],
        }
        return

    if provider is None:
        started = time.perf_counter()
        det_solution = _deterministic_geometry_solution(question)
        if det_solution is not None:
            payload = _attach_verification_checklist(
                _deterministic_geometry_payload(question, det_solution, started),
                question,
            )
            yield {"type": "stage", "stage": "classify"}
            yield {
                "type": "sources",
                "sources": [],
                "used_rag": False,
            }
            yield {
                "type": "stage",
                "stage": "generate",
                "provider": payload["provider"],
                "model": payload["model"],
                "model_source": payload["model_source"],
                "inference_device": "",
            }
            yield {"type": "delta", "text": payload["answer"]}
            yield {
                "type": "verification",
                "verification": payload["verification"],
            }
            yield {
                "type": "done",
                "answer": payload["answer"],
                "final_answer": payload["final_answer"],
                "provider": payload["provider"],
                "model": payload["model"],
                "latency": payload["latency"],
                "difficulty": payload["difficulty"],
                "used_rag": False,
                "attempts": [],
                "verification": payload["verification"],
                "evaluation": payload["evaluation"],
                "model_source": payload["model_source"],
                "inference_device": "",
                "fallback_used": False,
                "fallback_reason": "",
                "execution_status": "ok",
                "cloud_confirmation_required": False,
                "scope": payload["scope"],
                "solution": payload["solution"],
                "visualizations": payload.get("visualizations", []),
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
            "visualizations": result.get("visualizations", []),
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
            _attach_solution(event, question)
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
        "constraint_results": list(result.constraint_results),
        "checklist": list(result.checklist),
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
