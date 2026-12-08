"""Quadrilateral Solver: hình vuông, chữ nhật, bình hành, thoi, thang."""

from __future__ import annotations

import re
from typing import Optional

import sympy as sp

from ai_engine.geometry.schemas import GeometryProblem, GeometrySolution
from ai_engine.geometry.solvers.base import fmt, make_solved, to_sympy

_NUM = r"(\d+(?:[.,]\d+)?)"


def _first_val(problem: GeometryProblem, relation: str) -> Optional[sp.Expr]:
    for g in problem.givens:
        if g.relation == relation and g.value is not None:
            return to_sympy(g.value)
    return None


def solve_quadrilateral(problem: GeometryProblem) -> Optional[GeometrySolution]:
    lowered = problem.original_text.lower()
    ptype = problem.problem_type
    unit = problem.unit

    # 1) Hình vuông
    if ptype == "square" or "hình vuông" in lowered:
        side = _first_val(problem, "side")
        diag = _first_val(problem, "diagonal")
        if side is not None:
            if "diện tích" in lowered:
                area = sp.simplify(side**2)
                return make_solved(
                    method="square_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích hình vuông: S = a² = {fmt(side)}² = {fmt(area)}"],
                    formulas=["S = a^2"],
                    calculations=[{"expr": f"{fmt(side)}^2", "result": fmt(area)}],
                )
            if "chu vi" in lowered:
                perim = sp.simplify(4 * side)
                return make_solved(
                    method="square_perimeter",
                    expr=perim,
                    unit=unit,
                    steps=[f"Chu vi hình vuông: C = 4a = 4 × {fmt(side)} = {fmt(perim)}"],
                    formulas=["C = 4 * a"],
                    calculations=[{"expr": f"4 * {fmt(side)}", "result": fmt(perim)}],
                )
            if "đường chéo" in lowered:
                d = sp.simplify(side * sp.sqrt(2))
                return make_solved(
                    method="square_diagonal",
                    expr=d,
                    unit=unit,
                    steps=[f"Đường chéo hình vuông: d = a√2 = {fmt(d)}"],
                    formulas=["d = a * sqrt(2)"],
                    calculations=[{"expr": f"{fmt(side)} * sqrt(2)", "result": fmt(d)}],
                )
        if diag is not None and "diện tích" in lowered:
            area = sp.simplify(diag**2 / 2)
            return make_solved(
                method="square_area_from_diagonal",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[f"Diện tích hình vuông từ đường chéo: S = d² / 2 = {fmt(diag)}² / 2 = {fmt(area)}"],
                formulas=["S = d^2 / 2"],
                calculations=[{"expr": f"{fmt(diag)}^2 / 2", "result": fmt(area)}],
            )

    # 2) Hình chữ nhật
    if ptype == "rectangle" or "hình chữ nhật" in lowered:
        length = _first_val(problem, "length_side")
        width = _first_val(problem, "width_side")
        if length is not None and width is not None:
            if "diện tích" in lowered:
                area = sp.simplify(length * width)
                return make_solved(
                    method="rectangle_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích hình chữ nhật: S = {fmt(length)} × {fmt(width)} = {fmt(area)}"],
                    formulas=["S = a * b"],
                    calculations=[{"expr": f"{fmt(length)} * {fmt(width)}", "result": fmt(area)}],
                )
            if "chu vi" in lowered:
                perim = sp.simplify(2 * (length + width))
                return make_solved(
                    method="rectangle_perimeter",
                    expr=perim,
                    unit=unit,
                    steps=[f"Chu vi hình chữ nhật: C = 2 × ({fmt(length)} + {fmt(width)}) = {fmt(perim)}"],
                    formulas=["C = 2 * (a + b)"],
                    calculations=[{"expr": f"2 * ({fmt(length)} + {fmt(width)})", "result": fmt(perim)}],
                )
            if "đường chéo" in lowered:
                d = sp.simplify(sp.sqrt(length**2 + width**2))
                return make_solved(
                    method="rectangle_diagonal",
                    expr=d,
                    unit=unit,
                    steps=[f"Đường chéo hình chữ nhật: d = √({fmt(length)}² + {fmt(width)}²) = {fmt(d)}"],
                    formulas=["d = sqrt(a^2 + b^2)"],
                    calculations=[{"expr": f"sqrt({fmt(length)}^2 + {fmt(width)}^2)", "result": fmt(d)}],
                )

    # 3) Hình bình hành
    if ptype == "parallelogram" or "hình bình hành" in lowered:
        base = _first_val(problem, "base") or _first_val(problem, "side")
        height = _first_val(problem, "height")
        if "diện tích" in lowered and base is not None and height is not None:
            area = sp.simplify(base * height)
            return make_solved(
                method="parallelogram_area",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[f"Diện tích hình bình hành: S = đáy × chiều cao = {fmt(base)} × {fmt(height)} = {fmt(area)}"],
                formulas=["S = a * h"],
                calculations=[{"expr": f"{fmt(base)} * {fmt(height)}", "result": fmt(area)}],
            )
        m2 = re.search(rf"hai\s+cạnh[^0-9]*{_NUM}\s*(?:cm|mm|dm|m)?\s*(?:và|,|;)\s*{_NUM}", lowered)
        if "chu vi" in lowered and m2:
            a, b = to_sympy(m2.group(1)), to_sympy(m2.group(2))
            perim = sp.simplify(2 * (a + b))
            return make_solved(
                method="parallelogram_perimeter",
                expr=perim,
                unit=unit,
                steps=[f"Chu vi hình bình hành: C = 2 × ({fmt(a)} + {fmt(b)}) = {fmt(perim)}"],
                formulas=["C = 2 * (a + b)"],
                calculations=[{"expr": f"2 * ({fmt(a)} + {fmt(b)})", "result": fmt(perim)}],
            )

    # 4) Hình thoi
    if ptype == "rhombus" or "hình thoi" in lowered:
        diags = [to_sympy(g.value) for g in problem.givens if g.relation == "diagonal" and g.value is not None]
        if len(diags) < 2:
            m_d = re.search(
                rf"(?:hai\s+)?đường\s+chéo[^0-9]*{_NUM}\s*(?:cm|mm|dm|m)?\s*(?:và|,|;)\s*{_NUM}",
                lowered,
            )
            if m_d:
                diags = [to_sympy(m_d.group(1)), to_sympy(m_d.group(2))]
        if len(diags) >= 2:
            d1, d2 = diags[0], diags[1]
            if "diện tích" in lowered:
                area = sp.simplify(d1 * d2 / 2)
                return make_solved(
                    method="rhombus_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích hình thoi: S = (d₁ × d₂) / 2 = ({fmt(d1)} × {fmt(d2)}) / 2 = {fmt(area)}"],
                    formulas=["S = (d1 * d2) / 2"],
                    calculations=[{"expr": f"({fmt(d1)} * {fmt(d2)}) / 2", "result": fmt(area)}],
                )
            if "cạnh" in lowered or "chu vi" in lowered:
                side = sp.simplify(sp.sqrt((d1 / 2) ** 2 + (d2 / 2) ** 2))
                if "chu vi" in lowered:
                    perim = sp.simplify(4 * side)
                    return make_solved(
                        method="rhombus_perimeter_from_diagonals",
                        expr=perim,
                        unit=unit,
                        steps=[
                            f"Cạnh hình thoi: a = √((d₁/2)² + (d₂/2)²) = {fmt(side)}",
                            f"Chu vi: C = 4a = {fmt(perim)}",
                        ],
                        formulas=["a = sqrt((d1/2)^2 + (d2/2)^2)", "C = 4 * a"],
                        calculations=[{"expr": f"4 * sqrt(({fmt(d1)}/2)^2 + ({fmt(d2)}/2)^2)", "result": fmt(perim)}],
                    )
                return make_solved(
                    method="rhombus_side_from_diagonals",
                    expr=side,
                    unit=unit,
                    steps=[f"Cạnh hình thoi: a = √((d₁/2)² + (d₂/2)²) = {fmt(side)}"],
                    formulas=["a = sqrt((d1/2)^2 + (d2/2)^2)"],
                    calculations=[{"expr": f"sqrt(({fmt(d1)}/2)^2 + ({fmt(d2)}/2)^2)", "result": fmt(side)}],
                )
        side = _first_val(problem, "side")
        if side is not None and "chu vi" in lowered:
            perim = sp.simplify(4 * side)
            return make_solved(
                method="rhombus_perimeter",
                expr=perim,
                unit=unit,
                steps=[f"Chu vi hình thoi: C = 4 × {fmt(side)} = {fmt(perim)}"],
                formulas=["C = 4 * a"],
                calculations=[{"expr": f"4 * {fmt(side)}", "result": fmt(perim)}],
            )

    # 5) Hình thang
    if ptype == "trapezoid" or "hình thang" in lowered:
        height = _first_val(problem, "height")
        m_b1 = re.search(rf"đáy\s+lớn\s*(?:là|bằng|=)?\s*{_NUM}", lowered)
        m_b2 = re.search(rf"đáy\s+(?:nhỏ|bé)\s*(?:là|bằng|=)?\s*{_NUM}", lowered)
        b1, b2 = None, None
        if m_b1 and m_b2:
            b1, b2 = to_sympy(m_b1.group(1)), to_sympy(m_b2.group(1))
        else:
            m_two = re.search(
                rf"hai\s+đáy[^0-9]*{_NUM}\s*(?:cm|mm|dm|m)?\s*(?:và|,|;)\s*{_NUM}",
                lowered,
            )
            if m_two:
                b1, b2 = to_sympy(m_two.group(1)), to_sympy(m_two.group(2))
        if "diện tích" in lowered and b1 is not None and b2 is not None and height is not None:
            area = sp.simplify((b1 + b2) * height / 2)
            return make_solved(
                method="trapezoid_area",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[
                    f"Đáy lớn = {fmt(b1)}, đáy nhỏ = {fmt(b2)}, chiều cao = {fmt(height)}.",
                    f"S = (a + b) × h / 2 = ({fmt(b1)} + {fmt(b2)}) × {fmt(height)} / 2 = {fmt(area)}",
                ],
                formulas=["S = (a + b) * h / 2"],
                calculations=[{"expr": f"({fmt(b1)} + {fmt(b2)}) * {fmt(height)} / 2", "result": fmt(area)}],
            )

    return None
