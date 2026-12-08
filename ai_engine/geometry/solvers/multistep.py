"""Multi-step Geometry Solver và Facade ``GeometrySolver``."""

from __future__ import annotations

from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    GeometryProblem,
    GeometrySolution,
    INSUFFICIENT_DATA,
    SOLVED,
    TIMEOUT,
    UNSUPPORTED,
)
from ai_engine.geometry.solvers.base import SolverBudget, make_status
from ai_engine.geometry.solvers.circle import solve_circle
from ai_engine.geometry.solvers.coordinate import solve_coordinate
from ai_engine.geometry.solvers.polygon import solve_polygon
from ai_engine.geometry.solvers.quadrilateral import solve_quadrilateral
from ai_engine.geometry.solvers.solid import solve_solid
from ai_engine.geometry.solvers.triangle import solve_triangle


def _target_relation(problem: GeometryProblem) -> str:
    ex = problem.target_extraction
    if ex and ex.requested_targets:
        return str(ex.requested_targets[0].relation or "").strip().lower()
    if problem.targets:
        return str(problem.targets[0].relation or "").strip().lower()
    return ""


def _target_object_hint(problem: GeometryProblem) -> str:
    ex = problem.target_extraction
    return str((ex.target_object_hint if ex else "") or "").strip().lower()


def _is_solver_eligible(problem: GeometryProblem) -> tuple[bool, str]:
    ex = problem.target_extraction
    if ex is None:
        # Backward compat: callers without extraction.
        return (True, "") if problem.targets else (False, "Khong xac dinh duoc requested target.")
    if ex.is_proof:
        return False, ex.solver_ineligibility_reason or "Bai toan chung minh."
    if not ex.requested_targets:
        return False, ex.solver_ineligibility_reason or "Khong xac dinh duoc requested target."
    if ex.is_multi_target:
        return False, ex.solver_ineligibility_reason or "Nhieu muc tieu; can giai tung phan."
    if ex.target_confidence < 0.55:
        return False, ex.solver_ineligibility_reason or "Target confidence thap."
    rel = _target_relation(problem)
    if not rel:
        return False, "Requested target khong ro loai dai luong."
    hint = _target_object_hint(problem)
    # Composite/shaded regions are risky for deterministic solvers.
    if rel == "area" and hint in {"shaded_region", "inscribed_triangle"}:
        return False, "Muc tieu vung/hinh ghep phuc tap; solver deterministic chua ho tro an toan."
    return True, ""


def _solution_matches_target(problem: GeometryProblem, solution: GeometrySolution) -> bool:
    rel = _target_relation(problem)
    if not rel:
        return False
    method = str(solution.method or "").lower()
    hint = _target_object_hint(problem)

    if rel == "area":
        is_area = ("area" in method or "heron" in method or "shoelace" in method) and ("lateral" not in method) and ("total" not in method) and ("surface" not in method)
        if not is_area:
            return False
        # Object-hint guard: don't let circle area answer a non-circle target.
        if hint in {"shaded_region", "inscribed_triangle"}:
            return False
        if hint in {"triangle", "quadrilateral", "square", "rectangle", "parallelogram", "rhombus", "trapezoid", "polygon"}:
            if method.startswith("circle_"):
                return False
        if hint == "circle":
            # circle target can be solved by circle_area
            return method.startswith("circle_") or "polygon" not in method
        # If hint is empty, allow but be conservative for circle_area when problem also has non-circle polygon coords? handled by solver choice.
        return True
    if rel == "lateral_area":
        return "lateral_area" in method
    if rel == "total_area":
        return "total_area" in method or "surface_area" in method
    if rel == "volume":
        if "volume" not in method:
            return False
        if hint in {"pyramid"} and not method.startswith("pyramid_"):
            return False
        if hint in {"cube"} and not method.startswith("cube_"):
            return False
        if hint in {"rectangular_prism"} and not method.startswith(("box_", "rectangular_prism_", "prism_")):
            return False
        if hint in {"cylinder"} and not method.startswith("cylinder_"):
            return False
        if hint in {"cone"} and not method.startswith("cone_"):
            return False
        if hint in {"sphere"} and not method.startswith("sphere_"):
            return False
        return True
    if rel in {"perimeter", "circumference"}:
        return "perimeter" in method or "circumference" in method
    if rel == "angle_sum":
        return "angle_sum" in method
    if rel == "angle":
        if "angle" not in method:
            return False
        if "angle_sum" in method:
            # triangle_angle_sum computes a missing angle (acceptable); polygon_interior_angle_sum computes a sum (not acceptable)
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
        if any(k in method for k in ("area", "volume", "angle_sum", "angle", "perimeter", "circumference")):
            # angle_sum/perimeter etc are not length; but allow "angle_bisector"? no such method now
            # keep explicit: reject obvious non-length
            if "angle" in method and "triangle" not in method:
                return False
            if "perimeter" in method or "circumference" in method or "area" in method or "volume" in method or "angle_sum" in method:
                return False
        return True
    if rel in {"coordinate", "intersection"}:
        if any(k in method for k in ("area", "volume", "perimeter", "angle", "distance", "length")):
            return False
        return any(k in method for k in ("intersection", "coordinate", "point", "line_equation", "midpoint"))
    if rel == "midpoint":
        return "midpoint" in method
    if rel == "count":
        return "count" in method
    return False


class GeometrySolver:
    "Bo giai hinh hoc deterministic theo kien truc modular + budget."

    def solve(
        self,
        problem: GeometryProblem,
        *,
        max_steps: int = 20,
        timeout_s: float = 2.0,
    ) -> GeometrySolution:
        budget = SolverBudget(max_steps=max_steps, timeout_s=timeout_s)

        if problem.status == CONTRADICTORY:
            return make_status(
                CONTRADICTORY,
                "; ".join(problem.issues) or "Du lieu mau thuan.",
            )

        if not problem.givens and not problem.objects and not problem.relations:
            return make_status(
                INSUFFICIENT_DATA,
                "Khong co du kien hinh hoc de giai.",
            )

        eligible, reason = _is_solver_eligible(problem)
        if not eligible:
            return make_status(
                UNSUPPORTED,
                reason or "Solver khong du dieu kien an toan de kich hoat.",
            )

        for solver_fn in (
            solve_coordinate,
            solve_circle,
            solve_polygon,
            solve_triangle,
            solve_quadrilateral,
            solve_solid,
        ):
            if budget.is_expired():
                return make_status(
                    TIMEOUT,
                    "Vuot budget suy luan khi giai toan hinh hoc.",
                    problem_type=problem.problem_type,
                )
            
            sol = solver_fn(problem)
            if sol is None:
                continue
            if sol.status == SOLVED:
                if not _solution_matches_target(problem, sol):
                    continue
                if not sol.elapsed_ms:
                    sol.elapsed_ms = round(budget.elapsed_ms(), 3)
                return sol
            if sol.status in {CONTRADICTORY, INSUFFICIENT_DATA}:
                if not sol.elapsed_ms:
                    sol.elapsed_ms = round(budget.elapsed_ms(), 3)
                return sol

        return make_status(
            UNSUPPORTED,
            "Chua co solver phu hop cho requested target nay.",
        )
