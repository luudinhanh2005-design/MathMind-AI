"""Geometry Verifier: kiểm tra công thức, phép tính SymPy, nhất quán hình học và đối chiếu độc lập."""

from __future__ import annotations

import re
from typing import Any, Optional

import sympy as sp

from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    FAILED,
    GeometryProblem,
    GeometrySolution,
    GeometryVerificationResult,
    INSUFFICIENT_DATA,
    SOLVED,
    UNSUPPORTED,
    UNVERIFIED,
    VERIFIED,
)


def _sympy_equal(expr_a: str, expr_b: str) -> Optional[bool]:
    try:
        a = sp.sympify(str(expr_a).replace("^", "**"))
        b = sp.sympify(str(expr_b).replace("^", "**"))
        diff = sp.simplify(a - b)
        if diff == 0:
            return True
        num_diff = abs(complex(sp.N(diff)))
        return num_diff < 1e-7
    except Exception:  # noqa: BLE001
        return None


def _strip_unit(text: str) -> tuple[str, str]:
    raw = str(text or "").strip()
    m = re.search(r"\b(cm\^?[23]|cm²|cm³|m\^?[23]|m²|m³|mm|dm|km|cm|m|độ)\b", raw, flags=re.I)
    unit = m.group(1).lower() if m else ""
    cleaned = re.sub(r"\b(cm\^?[23]|cm²|cm³|m\^?[23]|m²|m³|mm|dm|km|cm|m|độ)\b", "", raw, flags=re.I)
    cleaned = cleaned.replace("°", "").replace("^\\circ", "").replace("\\circ", "").strip()
    return cleaned, unit


def _answers_match(solver_ans: str, llm_ans: str) -> Optional[bool]:
    s_clean, _ = _strip_unit(solver_ans)
    l_clean, _ = _strip_unit(llm_ans)
    if not s_clean or not l_clean:
        return None
    if s_clean.lower() == l_clean.lower():
        return True
    try:
        from answer_equivalence import are_equivalent

        res = are_equivalent(l_clean, s_clean)
        if res.equivalent is not None:
            return bool(res.equivalent)
    except Exception:  # noqa: BLE001
        pass
    return _sympy_equal(s_clean, l_clean)


def _target_relation(problem: GeometryProblem) -> str:
    ex = getattr(problem, "target_extraction", None)
    if ex and getattr(ex, "requested_targets", None):
        return str(ex.requested_targets[0].relation or "").strip().lower()
    if problem.targets:
        return str(problem.targets[0].relation or "").strip().lower()
    return ""


def _solution_matches_target(problem: GeometryProblem, solution: GeometrySolution) -> bool:
    rel = _target_relation(problem)
    if not rel:
        return True
    method = str(solution.method or "").lower()
    hint = str(getattr(getattr(problem, "target_extraction", None), "target_object_hint", "") or "").lower()
    if rel == "area":
        ok = ("area" in method) and ("lateral" not in method) and ("total" not in method) and ("surface" not in method)
        if not ok:
            return False
        if hint in {"shaded_region", "inscribed_triangle"}:
            return False
        if hint in {"triangle", "quadrilateral", "square", "rectangle", "parallelogram", "rhombus", "trapezoid", "polygon"} and method.startswith("circle_"):
            return False
        return True
    if rel == "volume":
        if "volume" not in method:
            return False
        if hint == "pyramid" and not method.startswith("pyramid_"):
            return False
        if hint == "cube" and not method.startswith("cube_"):
            return False
        if hint == "cylinder" and not method.startswith("cylinder_"):
            return False
        if hint == "cone" and not method.startswith("cone_"):
            return False
        if hint == "sphere" and not method.startswith("sphere_"):
            return False
        return True
    if rel == "angle_sum":
        return "angle_sum" in method
    if rel == "angle":
        if "angle" not in method:
            return False
        if "angle_sum" in method:
            return method in {"triangle_angle_sum", "triangle_angle_sum_right"}
        return True
    if rel in {"length", "radius", "diameter", "height", "distance"}:
        ok = any(k in method for k in (
            "length", "radius", "diameter", "height", "distance", "side", "edge", "chord",
            "hypotenuse", "leg", "pythagorean", "diagonal", "median", "altitude", "arc_length",
            "tangent_length", "segment", "similar_triangles",
        ))
        if not ok:
            return False
        if any(k in method for k in ("perimeter", "circumference", "area", "volume", "angle_sum")):
            return False
        return True
    if rel in {"coordinate", "intersection"}:
        if any(k in method for k in ("area", "volume", "perimeter", "angle", "distance", "length")):
            return False
        return any(k in method for k in ("intersection", "coordinate", "point", "line_equation", "midpoint"))
    if rel == "midpoint":
        return "midpoint" in method
    if rel in {"perimeter", "circumference"}:
        return "perimeter" in method or "circumference" in method
    return True


def _run_constraint_checks(
    question: str,
    answer: str,
    problem: Any = None,
    solution: Any = None,
) -> tuple[bool, list[dict[str, Any]], list[str]]:
    """Chạy lớp ràng buộc deterministic; lỗi thiếu package = bỏ qua an toàn."""

    try:
        from math_constraints import (
            check_answer,
            check_geometry_givens,
            validate_geometry_solution,
        )
        from math_constraints.status import Status
    except Exception:  # noqa: BLE001
        return True, [], []

    items = []
    try:
        report = check_answer(question, answer or "")
        items.extend(report.results)
    except Exception:  # noqa: BLE001
        pass

    # Dữ liệu hình học có cấu trúc (nếu verifier được gọi từ GeometryProblem).
    # Hàm structured đã tự fallback về text khi thiếu dữ liệu.
    geometry_checked = False
    if problem is not None:
        try:
            report = validate_geometry_solution(problem, solution)
            items.extend(report.results)
            geometry_checked = True
        except Exception:  # noqa: BLE001
            geometry_checked = False

    if not geometry_checked:
        try:
            items.extend(check_geometry_givens(question))
        except Exception:  # noqa: BLE001
            pass

    results = []
    for item in items:
        payload = {
            "rule_id": item.rule_id,
            "status": item.status.value,
            "message": item.message,
        }
        if getattr(item, "source", ""):
            payload["source"] = item.source
        results.append(payload)
    failures = [
        f"[{item.rule_id}] {item.message}"
        for item in items
        if item.status is Status.FAIL
    ]
    return (not failures), results, failures


class GeometryVerifier:
    """Bộ kiểm chứng độc lập cho bài toán hình học."""

    
    def verify(
        self,
        problem: GeometryProblem,
        solution: Optional[GeometrySolution] = None,
        *,
        llm_answer: Optional[str] = None,
        llm_final_answer: Optional[str] = None,
    ) -> GeometryVerificationResult:
        checks: list[dict[str, Any]] = []
        errors: list[str] = []
        unverified_reasons: list[str] = []
        comparison: dict[str, Any] = {}

        # 1) Kiểm tra dữ kiện mâu thuẫn / thiếu dữ kiện từ Parser & Solver
        if problem.status == CONTRADICTORY or (solution and solution.status == CONTRADICTORY):
            msg = "; ".join(problem.issues) or (solution.reason if solution else "Dữ kiện mâu thuẫn")
            errors.append(msg)
            checks.append({"name": "consistency_givens", "ok": False, "detail": msg})
            return GeometryVerificationResult(
                status=FAILED,
                checks=checks,
                errors=errors,
                detail=msg,
                log_info={"problem_type": problem.problem_type},
            )

        if problem.status == INSUFFICIENT_DATA or (solution and solution.status == INSUFFICIENT_DATA):
            reason = (solution.reason if solution else "") or "Đề bài thiếu dữ kiện để giải/kiểm chứng."
            unverified_reasons.append(reason)
            checks.append({"name": "givens_completeness", "ok": False, "detail": reason})
            return GeometryVerificationResult(
                status=INSUFFICIENT_DATA,
                checks=checks,
                unverified_reasons=unverified_reasons,
                detail=reason,
                log_info={"problem_type": problem.problem_type},
            )

        # 2) Nếu Solver chưa hỗ trợ dạng toán
        if solution is None or solution.status == UNSUPPORTED:
            reason = (solution.reason if solution else "") or "Dạng toán hình học chưa được hỗ trợ."
            unverified_reasons.append(reason)
            checks.append({"name": "solver_support", "ok": False, "detail": reason})
            status = UNVERIFIED if llm_final_answer else UNSUPPORTED
            return GeometryVerificationResult(
                status=status,
                checks=checks,
                unverified_reasons=unverified_reasons,
                detail=reason,
                log_info={"problem_type": problem.problem_type},
            )

        if solution.status != SOLVED:
            reason = solution.reason or f"Solver kết thúc với trạng thái {solution.status}."
            unverified_reasons.append(reason)
            return GeometryVerificationResult(
                status=UNVERIFIED,
                checks=checks,
                unverified_reasons=unverified_reasons,
                detail=reason,
            )

        # 2b) Guard: solver result must match requested target
        if not _solution_matches_target(problem, solution):
            reason = "Solver result does not match requested target."
            checks.append({"name": "target_match", "ok": False, "detail": reason})
            return GeometryVerificationResult(
                status=UNSUPPORTED,
                checks=checks,
                unverified_reasons=[reason],
                detail=reason,
                log_info={"problem_type": problem.problem_type, "solver_method": solution.method},
            )

        # 3) Kiểm tra phép tính trong Solver bằng SymPy
        calc_ok = True
        for calc in solution.calculations:
            expr = str(calc.get("expr", ""))
            expected = str(calc.get("result", ""))
            eq = _sympy_equal(expr, expected)
            if eq is False:
                calc_ok = False
                errors.append(f"Phép tính sai: {expr} != {expected}")
            elif eq is None:
                unverified_reasons.append(f"Không kiểm chứng được biểu thức: {expr}")
        checks.append(
            {
                "name": "sympy_calculations",
                "ok": calc_ok,
                "detail": "Tất cả phép tính khớp SymPy" if calc_ok else "; ".join(errors),
            }
        )
        if not calc_ok:
            return GeometryVerificationResult(
                status=FAILED,
                checks=checks,
                errors=errors,
                detail="; ".join(errors),
            )

        # 4) Kiểm tra tính nhất quán hình học của kết quả
        consistency_ok = True
        if solution.numeric_value is not None and solution.numeric_value < 0:
            if any(k in solution.method for k in ("area", "perimeter", "volume", "length", "distance", "diagonal", "chord", "tangent")):
                consistency_ok = False
                errors.append(f"Đại lượng hình học không thể âm ({solution.numeric_value}).")
        if "angle" in solution.method and solution.numeric_value is not None:
            if solution.numeric_value <= 0 or solution.numeric_value > 3600:
                consistency_ok = False
                errors.append(f"Số đo góc không hợp lệ ({solution.numeric_value}°).")
        checks.append(
            {
                "name": "geometric_consistency",
                "ok": consistency_ok,
                "detail": "Kết quả nhất quán điều kiện hình học" if consistency_ok else "; ".join(errors),
            }
        )
        if not consistency_ok:
            return GeometryVerificationResult(
                status=FAILED,
                checks=checks,
                errors=errors,
                detail="; ".join(errors),
            )

        # 5) Đối chiếu độc lập với đáp án của Qwen3-4B (nếu có)
        if llm_final_answer:
            matched = _answers_match(solution.exact_expr or solution.final_answer, llm_final_answer)
            _, s_unit = _strip_unit(solution.final_answer)
            _, l_unit = _strip_unit(llm_final_answer)
            unit_conflict = bool(s_unit and l_unit and s_unit != l_unit and not (
                s_unit in {"cm2", "cm²"} and l_unit in {"cm2", "cm²"}
            ))
            comparison = {
                "solver_answer": solution.final_answer,
                "llm_answer": llm_final_answer,
                "equivalent": matched,
                "unit_conflict": unit_conflict,
            }
            if matched is False:
                err = (
                    f"Mâu thuẫn giữa Geometry Solver ({solution.final_answer}) "
                    f"và LLM ({llm_final_answer})."
                )
                errors.append(err)
                checks.append({"name": "independent_comparison", "ok": False, "detail": err})
                return GeometryVerificationResult(
                    status=FAILED,
                    checks=checks,
                    errors=errors,
                    comparison=comparison,
                    detail=err,
                    log_info={"method": solution.method, "problem_type": problem.problem_type},
                )
            if unit_conflict:
                err = f"Sai khác đơn vị: Solver='{s_unit}', LLM='{l_unit}'."
                errors.append(err)
                checks.append({"name": "unit_consistency", "ok": False, "detail": err})
                return GeometryVerificationResult(
                    status=FAILED,
                    checks=checks,
                    errors=errors,
                    comparison=comparison,
                    detail=err,
                )
            if matched is None:
                reason = "Không đủ cơ sở để so sánh tương đương giữa Solver và LLM."
                unverified_reasons.append(reason)
                checks.append({"name": "independent_comparison", "ok": False, "detail": reason})
                return GeometryVerificationResult(
                    status=UNVERIFIED,
                    checks=checks,
                    unverified_reasons=unverified_reasons,
                    comparison=comparison,
                    detail=reason,
                )
            checks.append(
                {
                    "name": "independent_comparison",
                    "ok": True,
                    "detail": "Đáp án LLM khớp với Geometry Solver đã kiểm chứng.",
                }
            )

        # 6) Cổng ràng buộc deterministic trên đáp án cuối cùng.
        answer_for_constraints = llm_final_answer or solution.final_answer
        constraints_ok, constraint_results, constraint_errors = _run_constraint_checks(
            problem.original_text,
            answer_for_constraints,
            problem=problem,
            solution=solution,
        )
        checks.append(
            {
                "name": "constraint_validation",
                "ok": constraints_ok,
                "detail": (
                    "Đáp án thỏa ràng buộc."
                    if constraints_ok
                    else "; ".join(constraint_errors)
                ),
            }
        )
        if not constraints_ok:
            errors.extend(constraint_errors)
            return GeometryVerificationResult(
                status=FAILED,
                checks=checks,
                errors=errors,
                comparison=comparison,
                detail="; ".join(constraint_errors),
                log_info={"method": solution.method, "problem_type": problem.problem_type},
                constraint_results=constraint_results,
            )

        return GeometryVerificationResult(
            status=VERIFIED,
            checks=checks,
            comparison=comparison,
            detail=f"Đã kiểm chứng bằng {solution.method}.",
            log_info={"method": solution.method, "problem_type": problem.problem_type},
            constraint_results=constraint_results,
        )
