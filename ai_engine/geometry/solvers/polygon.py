"""Polygon Solver: tổng góc trong/ngoài, đa giác đều, tìm số cạnh."""

from __future__ import annotations

import re
from typing import Optional

import sympy as sp

from ai_engine.geometry.schemas import CONTRADICTORY, GeometryProblem, GeometrySolution
from ai_engine.geometry.solvers.base import fmt, make_solved, make_status, to_sympy

_POLYGON_SIDES = {
    "tam giác": 3,
    "tứ giác": 4,
    "ngũ giác": 5,
    "lục giác": 6,
    "thất giác": 7,
    "bát giác": 8,
    "cửu giác": 9,
    "thập giác": 10,
}


def _extract_n_sides(problem: GeometryProblem) -> Optional[int]:
    for obj in problem.objects:
        if obj.type == "polygon" and obj.properties.get("sides"):
            return int(obj.properties["sides"])
    lowered = problem.original_text.lower()
    m = re.search(r"(\d+)\s+cạnh", lowered)
    if m:
        return int(m.group(1))
    for name, n in _POLYGON_SIDES.items():
        if name in lowered:
            return n
    return None


def solve_polygon(problem: GeometryProblem) -> Optional[GeometrySolution]:
    lowered = problem.original_text.lower()
    n = _extract_n_sides(problem)
    unit = problem.unit

    # Tổng góc ngoài đa giác lồi luôn là 360°
    if "tổng" in lowered and "góc ngoài" in lowered and ("đa giác" in lowered or n is not None):
        return make_solved(
            method="polygon_exterior_angle_sum",
            expr=sp.Integer(360),
            unit="độ",
            steps=["Tổng các góc ngoài của một đa giác lồi bất kỳ luôn bằng 360°."],
            formulas=["sum_ext = 360"],
            calculations=[{"expr": "360", "result": "360"}],
        )

    if n is None:
        return None
    if n < 3:
        return make_status(CONTRADICTORY, f"Đa giác phải có ít nhất 3 cạnh (nhận n={n}).")

    # Tổng góc trong đa giác n cạnh
    if "tổng" in lowered and ("góc trong" in lowered or "các góc" in lowered):
        total = sp.Integer((n - 2) * 180)
        return make_solved(
            method="polygon_interior_angle_sum",
            expr=total,
            unit="độ",
            steps=[
                f"Đa giác có n = {n} cạnh (chia được thành {n - 2} tam giác).",
                f"Tổng các góc trong = (n - 2) × 180° = ({n} - 2) × 180° = {fmt(total)}°",
            ],
            formulas=["S_angles = (n - 2) * 180"],
            calculations=[{"expr": f"({n} - 2) * 180", "result": fmt(total)}],
        )

    is_regular = "đều" in lowered
    if is_regular:
        if "mỗi góc" in lowered or "một góc trong" in lowered or "góc trong" in lowered:
            ang = sp.simplify(sp.Rational((n - 2) * 180, n))
            return make_solved(
                method="regular_polygon_interior_angle",
                expr=ang,
                unit="độ",
                steps=[f"Mỗi góc trong của đa giác đều {n} cạnh = ({n}-2)×180° / {n} = {fmt(ang)}°"],
                formulas=["alpha = (n - 2) * 180 / n"],
                calculations=[{"expr": f"({n} - 2) * 180 / {n}", "result": fmt(ang)}],
            )
        if "góc ngoài" in lowered:
            ext = sp.simplify(sp.Rational(360, n))
            return make_solved(
                method="regular_polygon_exterior_angle",
                expr=ext,
                unit="độ",
                steps=[f"Mỗi góc ngoài của đa giác đều {n} cạnh = 360° / {n} = {fmt(ext)}°"],
                formulas=["ext = 360 / n"],
                calculations=[{"expr": f"360 / {n}", "result": fmt(ext)}],
            )
        side = next((to_sympy(g.value) for g in problem.givens if g.relation == "side" and g.value is not None), None)
        if side is not None:
            if "chu vi" in lowered:
                perim = sp.simplify(n * side)
                return make_solved(
                    method="regular_polygon_perimeter",
                    expr=perim,
                    unit=unit,
                    steps=[f"Chu vi đa giác đều {n} cạnh: C = {n} × {fmt(side)} = {fmt(perim)}"],
                    formulas=["C = n * a"],
                    calculations=[{"expr": f"{n} * {fmt(side)}", "result": fmt(perim)}],
                )
            if "diện tích" in lowered:
                area = sp.simplify(n * side**2 / (4 * sp.tan(sp.pi / n)))
                return make_solved(
                    method="regular_polygon_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích đa giác đều {n} cạnh: S = n·a² / (4·tan(π/n)) = {fmt(area)}"],
                    formulas=["S = n * a^2 / (4 * tan(pi / n))"],
                    calculations=[{"expr": f"{n} * {fmt(side)}^2 / (4 * tan(pi / {n}))", "result": fmt(area)}],
                )

    return None
