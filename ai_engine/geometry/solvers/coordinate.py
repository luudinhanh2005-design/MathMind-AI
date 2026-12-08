"""Coordinate Geometry Solver: khoảng cách, trung điểm, đường thẳng, giao điểm, Shoelace, đường tròn."""

from __future__ import annotations

import re
from typing import Optional

import sympy as sp

from ai_engine.geometry.schemas import CONTRADICTORY, GeometryProblem, GeometrySolution
from ai_engine.geometry.solvers.base import fmt, make_solved, make_status, to_sympy


def _extract_points(problem: GeometryProblem) -> list[tuple[str, sp.Expr, sp.Expr]]:
    pts: list[tuple[str, sp.Expr, sp.Expr]] = []
    seen: set[str] = set()
    for g in problem.givens:
        if g.relation == "point_coordinates" and g.objects and isinstance(g.value, (list, tuple)) and len(g.value) == 2:
            pid = g.objects[0]
            if pid not in seen:
                seen.add(pid)
                pts.append((pid, to_sympy(g.value[0]), to_sympy(g.value[1])))
    return pts


def _extract_lines(problem: GeometryProblem) -> list[tuple[str, sp.Expr, sp.Expr]]:
    lines: list[tuple[str, sp.Expr, sp.Expr]] = []
    for g in problem.givens:
        if g.relation == "line_slope_intercept" and isinstance(g.value, dict):
            lid = g.objects[0] if g.objects else "d"
            lines.append((lid, to_sympy(g.value["m"]), to_sympy(g.value["b"])))
    return lines


def solve_coordinate(problem: GeometryProblem) -> Optional[GeometrySolution]:
    lowered = problem.original_text.lower()
    pts = _extract_points(problem)
    lines = _extract_lines(problem)

    # 1) Hai đường thẳng: giao điểm / song song / vuông góc
    if len(lines) >= 2:
        (l1, m1, b1), (l2, m2, b2) = lines[0], lines[1]
        if "giao điểm" in lowered or "cắt nhau tại" in lowered:
            if sp.simplify(m1 - m2) == 0:
                if sp.simplify(b1 - b2) == 0:
                    return make_status(CONTRADICTORY, f"Hai đường thẳng {l1} và {l2} trùng nhau.")
                return make_status(CONTRADICTORY, f"Hai đường thẳng {l1} và {l2} song song, không có giao điểm.")
            x_int = sp.simplify((b2 - b1) / (m1 - m2))
            y_int = sp.simplify(m1 * x_int + b1)
            ans = f"({fmt(x_int)}, {fmt(y_int)})"
            return make_solved(
                method="line_intersection",
                expr=ans,
                steps=[
                    f"Giải phương trình hoành độ giao điểm: {fmt(m1)}x + ({fmt(b1)}) = {fmt(m2)}x + ({fmt(b2)})",
                    f"Suy ra x = {fmt(x_int)}, y = {fmt(y_int)}",
                    f"Giao điểm là {ans}",
                ],
                formulas=["m1*x + b1 = m2*x + b2"],
                calculations=[{"expr": f"({fmt(b2)} - {fmt(b1)}) / ({fmt(m1)} - {fmt(m2)})", "result": fmt(x_int)}],
            )
        if "song song" in lowered:
            is_par = sp.simplify(m1 - m2) == 0 and sp.simplify(b1 - b2) != 0
            return make_solved(
                method="line_parallel_check",
                expr="Có" if is_par else "Không",
                steps=[f"Hệ số góc m1 = {fmt(m1)}, m2 = {fmt(m2)}, b1 = {fmt(b1)}, b2 = {fmt(b2)}."],
                formulas=["m1 == m2 and b1 != b2"],
            )
        if "vuông góc" in lowered:
            is_perp = sp.simplify(m1 * m2 + 1) == 0
            return make_solved(
                method="line_perpendicular_check",
                expr="Có" if is_perp else "Không",
                steps=[f"Tích hệ số góc m1 × m2 = {fmt(m1)} × {fmt(m2)} = {fmt(sp.simplify(m1 * m2))}."],
                formulas=["m1 * m2 == -1"],
            )

    # 2) Khoảng cách, trung điểm, phương trình đường thẳng qua 2 điểm
    if len(pts) == 2:
        (n1, x1, y1), (n2, x2, y2) = pts[0], pts[1]
        if "trung điểm" in lowered:
            mx = sp.simplify((x1 + x2) / 2)
            my = sp.simplify((y1 + y2) / 2)
            ans = f"({fmt(mx)}, {fmt(my)})"
            return make_solved(
                method="coordinate_midpoint",
                expr=ans,
                steps=[
                    f"Trung điểm của {n1}({fmt(x1)}, {fmt(y1)}) và {n2}({fmt(x2)}, {fmt(y2)}):",
                    f"x_M = ({fmt(x1)} + {fmt(x2)})/2 = {fmt(mx)}, y_M = ({fmt(y1)} + {fmt(y2)})/2 = {fmt(my)}",
                ],
                formulas=["M = ((x1 + x2)/2, (y1 + y2)/2)"],
            )
        if "hệ số góc" in lowered:
            if sp.simplify(x2 - x1) == 0:
                return make_status(CONTRADICTORY, "Đường thẳng thẳng đứng (x1 = x2), không xác định hệ số góc.")
            slope = sp.simplify((y2 - y1) / (x2 - x1))
            return make_solved(
                method="coordinate_slope",
                expr=slope,
                steps=[f"Hệ số góc k = ({fmt(y2)} - {fmt(y1)}) / ({fmt(x2)} - {fmt(x1)}) = {fmt(slope)}"],
                formulas=["k = (y2 - y1) / (x2 - x1)"],
                calculations=[{"expr": f"({fmt(y2)} - {fmt(y1)}) / ({fmt(x2)} - {fmt(x1)})", "result": fmt(slope)}],
            )
        if "phương trình đường thẳng" in lowered:
            if sp.simplify(x2 - x1) == 0:
                return make_solved(
                    method="coordinate_line_equation",
                    expr=f"x = {fmt(x1)}",
                    steps=[f"Hai điểm cùng hoành độ x = {fmt(x1)}, phương trình đường thẳng: x = {fmt(x1)}"],
                    formulas=["x = x1"],
                )
            m = sp.simplify((y2 - y1) / (x2 - x1))
            b = sp.simplify(y1 - m * x1)
            eq_str = f"y = {fmt(m)}*x + {fmt(b)}" if b >= 0 else f"y = {fmt(m)}*x - {fmt(-b)}"
            return make_solved(
                method="coordinate_line_equation",
                expr=eq_str,
                steps=[
                    f"Hệ số góc m = {fmt(m)}, tung độ gốc b = {fmt(b)}.",
                    f"Phương trình đường thẳng: {eq_str}",
                ],
                formulas=["y = m*x + b"],
            )
        if any(kw in lowered for kw in ("khoảng cách", "độ dài", "đoạn thẳng")):
            dist = sp.simplify(sp.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2))
            return make_solved(
                method="coordinate_distance",
                expr=dist,
                steps=[
                    f"Khoảng cách giữa {n1}({fmt(x1)}, {fmt(y1)}) và {n2}({fmt(x2)}, {fmt(y2)}):",
                    f"d = √(({fmt(x2)} - {fmt(x1)})² + ({fmt(y2)} - {fmt(y1)})²) = {fmt(dist)}",
                ],
                formulas=["d = sqrt((x2 - x1)^2 + (y2 - y1)^2)"],
                calculations=[{"expr": f"sqrt(({fmt(x2)}-{fmt(x1)})^2 + ({fmt(y2)}-{fmt(y1)})^2)", "result": fmt(dist)}],
            )

    # 3) Diện tích tam giác / đa giác bằng công thức Shoelace (N >= 3 điểm)
    if len(pts) >= 3 and "diện tích" in lowered:
        n = len(pts)
        shoelace_sum = sp.Integer(0)
        for i in range(n):
            _, xi, yi = pts[i]
            _, xj, yj = pts[(i + 1) % n]
            shoelace_sum += xi * yj - xj * yi
        area = sp.simplify(sp.Abs(shoelace_sum) / 2)
        if area == 0:
            return make_status(CONTRADICTORY, "Các điểm thẳng hàng, diện tích đa giác bằng 0.")
        return make_solved(
            method="coordinate_shoelace_area",
            expr=area,
            steps=[
                f"Áp dụng công thức Shoelace cho {n} đỉnh:",
                f"S = 1/2 |Σ(x_i y_{{i+1}} - x_{{i+1}} y_i)| = {fmt(area)}",
            ],
            formulas=["S = 1/2 * |sum(x_i*y_{i+1} - x_{i+1}*y_i)|"],
            calculations=[{"expr": f"abs({fmt(shoelace_sum)}) / 2", "result": fmt(area)}],
        )

    return None
