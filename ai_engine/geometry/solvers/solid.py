"""Solid Geometry Solver: lập phương, hộp chữ nhật, lăng trụ, chóp, trụ, nón, cầu."""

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


def solve_solid(problem: GeometryProblem) -> Optional[GeometrySolution]:
    lowered = problem.original_text.lower()
    ptype = problem.problem_type
    unit = problem.unit

    # 1) Hình lập phương
    if ptype == "solid_cube" or "lập phương" in lowered:
        a = _first_val(problem, "side")
        if a is None:
            return None
        if "thể tích" in lowered:
            vol = sp.simplify(a**3)
            return make_solved(
                method="cube_volume",
                expr=vol,
                unit=f"{unit}³" if unit else "",
                steps=[f"Thể tích hình lập phương: V = a³ = {fmt(a)}³ = {fmt(vol)}"],
                formulas=["V = a^3"],
                calculations=[{"expr": f"{fmt(a)}^3", "result": fmt(vol)}],
            )
        if "diện tích xung quanh" in lowered:
            s_xq = sp.simplify(4 * a**2)
            return make_solved(
                method="cube_lateral_area",
                expr=s_xq,
                unit=f"{unit}²" if unit else "",
                steps=[f"Diện tích xung quanh hình lập phương: S_xq = 4a² = {fmt(s_xq)}"],
                formulas=["S_xq = 4 * a^2"],
                calculations=[{"expr": f"4 * {fmt(a)}^2", "result": fmt(s_xq)}],
            )
        if "diện tích toàn phần" in lowered:
            s_tp = sp.simplify(6 * a**2)
            return make_solved(
                method="cube_total_area",
                expr=s_tp,
                unit=f"{unit}²" if unit else "",
                steps=[f"Diện tích toàn phần hình lập phương: S_tp = 6a² = {fmt(s_tp)}"],
                formulas=["S_tp = 6 * a^2"],
                calculations=[{"expr": f"6 * {fmt(a)}^2", "result": fmt(s_tp)}],
            )

    # 2) Hình hộp chữ nhật
    if ptype == "solid_rectangular_prism" or "hộp chữ nhật" in lowered:
        a = _first_val(problem, "length_side")
        b = _first_val(problem, "width_side")
        h = _first_val(problem, "height")
        if a is None or b is None or h is None:
            m3 = re.search(
                rf"kích\s+thước[^0-9]*{_NUM}\s*[,;]\s*{_NUM}\s*(?:,|;|và)\s*{_NUM}",
                lowered,
            )
            if m3:
                a, b, h = to_sympy(m3.group(1)), to_sympy(m3.group(2)), to_sympy(m3.group(3))
        if a is not None and b is not None and h is not None:
            if "thể tích" in lowered:
                vol = sp.simplify(a * b * h)
                return make_solved(
                    method="rectangular_prism_volume",
                    expr=vol,
                    unit=f"{unit}³" if unit else "",
                    steps=[f"Thể tích hình hộp chữ nhật: V = a·b·h = {fmt(a)}×{fmt(b)}×{fmt(h)} = {fmt(vol)}"],
                    formulas=["V = a * b * h"],
                    calculations=[{"expr": f"{fmt(a)} * {fmt(b)} * {fmt(h)}", "result": fmt(vol)}],
                )
            if "diện tích xung quanh" in lowered:
                s_xq = sp.simplify(2 * (a + b) * h)
                return make_solved(
                    method="rectangular_prism_lateral_area",
                    expr=s_xq,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích xung quanh: S_xq = 2(a + b)h = {fmt(s_xq)}"],
                    formulas=["S_xq = 2 * (a + b) * h"],
                    calculations=[{"expr": f"2 * ({fmt(a)} + {fmt(b)}) * {fmt(h)}", "result": fmt(s_xq)}],
                )
            if "diện tích toàn phần" in lowered:
                s_tp = sp.simplify(2 * (a * b + b * h + a * h))
                return make_solved(
                    method="rectangular_prism_total_area",
                    expr=s_tp,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích toàn phần: S_tp = 2(ab + bh + ah) = {fmt(s_tp)}"],
                    formulas=["S_tp = 2 * (a*b + b*h + a*h)"],
                    calculations=[{"expr": f"2 * ({fmt(a)}*{fmt(b)} + {fmt(b)}*{fmt(h)} + {fmt(a)}*{fmt(h)})", "result": fmt(s_tp)}],
                )

    # 3) Hình lăng trụ & Hình chóp (diện tích đáy B + chiều cao h)
    if ptype in {"solid_prism", "solid_pyramid"} or "lăng trụ" in lowered or "hình chóp" in lowered:
        m_base_area = re.search(rf"diện\s+tích\s+đáy\s*(?:là|bằng|=)?\s*{_NUM}", lowered)
        h = _first_val(problem, "height")
        if m_base_area and h is not None and "thể tích" in lowered:
            b_area = to_sympy(m_base_area.group(1))
            if "chóp" in lowered or ptype == "solid_pyramid":
                vol = sp.simplify(b_area * h / 3)
                return make_solved(
                    method="pyramid_volume",
                    expr=vol,
                    unit=f"{unit}³" if unit else "",
                    steps=[f"Thể tích hình chóp: V = 1/3 · B · h = 1/3 × {fmt(b_area)} × {fmt(h)} = {fmt(vol)}"],
                    formulas=["V = B * h / 3"],
                    calculations=[{"expr": f"{fmt(b_area)} * {fmt(h)} / 3", "result": fmt(vol)}],
                )
            vol = sp.simplify(b_area * h)
            return make_solved(
                method="prism_volume",
                expr=vol,
                unit=f"{unit}³" if unit else "",
                steps=[f"Thể tích hình lăng trụ: V = B · h = {fmt(b_area)} × {fmt(h)} = {fmt(vol)}"],
                formulas=["V = B * h"],
                calculations=[{"expr": f"{fmt(b_area)} * {fmt(h)}", "result": fmt(vol)}],
            )

    # 4) Hình trụ
    if ptype == "solid_cylinder" or "hình trụ" in lowered:
        r = _first_val(problem, "radius")
        if r is None:
            d = _first_val(problem, "diameter")
            if d is not None:
                r = sp.simplify(d / 2)
        h = _first_val(problem, "height")
        if r is not None and h is not None:
            if "thể tích" in lowered:
                vol = sp.simplify(sp.pi * r**2 * h)
                return make_solved(
                    method="cylinder_volume",
                    expr=vol,
                    unit=f"{unit}³" if unit else "",
                    steps=[f"Thể tích hình trụ: V = πr²h = π × {fmt(r)}² × {fmt(h)} = {fmt(vol)}"],
                    formulas=["V = pi * r^2 * h"],
                    calculations=[{"expr": f"pi * {fmt(r)}^2 * {fmt(h)}", "result": fmt(vol)}],
                )
            if "diện tích xung quanh" in lowered:
                s_xq = sp.simplify(2 * sp.pi * r * h)
                return make_solved(
                    method="cylinder_lateral_area",
                    expr=s_xq,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích xung quanh hình trụ: S_xq = 2πrh = {fmt(s_xq)}"],
                    formulas=["S_xq = 2 * pi * r * h"],
                    calculations=[{"expr": f"2 * pi * {fmt(r)} * {fmt(h)}", "result": fmt(s_xq)}],
                )
            if "diện tích toàn phần" in lowered:
                s_tp = sp.simplify(2 * sp.pi * r * (r + h))
                return make_solved(
                    method="cylinder_total_area",
                    expr=s_tp,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích toàn phần hình trụ: S_tp = 2πr(r + h) = {fmt(s_tp)}"],
                    formulas=["S_tp = 2 * pi * r * (r + h)"],
                    calculations=[{"expr": f"2 * pi * {fmt(r)} * ({fmt(r)} + {fmt(h)})", "result": fmt(s_tp)}],
                )

    # 5) Hình nón
    if ptype == "solid_cone" or "hình nón" in lowered:
        r = _first_val(problem, "radius")
        if r is None:
            d = _first_val(problem, "diameter")
            if d is not None:
                r = sp.simplify(d / 2)
        h = _first_val(problem, "height")
        if r is not None and h is not None:
            if "thể tích" in lowered:
                vol = sp.simplify(sp.pi * r**2 * h / 3)
                return make_solved(
                    method="cone_volume",
                    expr=vol,
                    unit=f"{unit}³" if unit else "",
                    steps=[f"Thể tích hình nón: V = 1/3 · πr²h = {fmt(vol)}"],
                    formulas=["V = pi * r^2 * h / 3"],
                    calculations=[{"expr": f"pi * {fmt(r)}^2 * {fmt(h)} / 3", "result": fmt(vol)}],
                )
            l_slant = sp.simplify(sp.sqrt(r**2 + h**2))
            if "diện tích xung quanh" in lowered:
                s_xq = sp.simplify(sp.pi * r * l_slant)
                return make_solved(
                    method="cone_lateral_area",
                    expr=s_xq,
                    unit=f"{unit}²" if unit else "",
                    steps=[
                        f"Đường sinh l = √(r² + h²) = {fmt(l_slant)}",
                        f"Diện tích xung quanh hình nón: S_xq = πrl = {fmt(s_xq)}",
                    ],
                    formulas=["l = sqrt(r^2 + h^2)", "S_xq = pi * r * l"],
                    calculations=[{"expr": f"pi * {fmt(r)} * sqrt({fmt(r)}^2 + {fmt(h)}^2)", "result": fmt(s_xq)}],
                    intermediates={"l": fmt(l_slant)},
                )
            if "diện tích toàn phần" in lowered:
                s_tp = sp.simplify(sp.pi * r * (r + l_slant))
                return make_solved(
                    method="cone_total_area",
                    expr=s_tp,
                    unit=f"{unit}²" if unit else "",
                    steps=[
                        f"Đường sinh l = √(r² + h²) = {fmt(l_slant)}",
                        f"Diện tích toàn phần hình nón: S_tp = πr(r + l) = {fmt(s_tp)}",
                    ],
                    formulas=["l = sqrt(r^2 + h^2)", "S_tp = pi * r * (r + l)"],
                    calculations=[{"expr": f"pi * {fmt(r)} * ({fmt(r)} + sqrt({fmt(r)}^2 + {fmt(h)}^2))", "result": fmt(s_tp)}],
                )

    # 6) Hình cầu / Mặt cầu
    if ptype == "solid_sphere" or "hình cầu" in lowered or "mặt cầu" in lowered:
        r = _first_val(problem, "radius")
        if r is None:
            d = _first_val(problem, "diameter")
            if d is not None:
                r = sp.simplify(d / 2)
        if r is not None:
            if "thể tích" in lowered:
                vol = sp.simplify(sp.Rational(4, 3) * sp.pi * r**3)
                return make_solved(
                    method="sphere_volume",
                    expr=vol,
                    unit=f"{unit}³" if unit else "",
                    steps=[f"Thể tích hình cầu: V = 4/3 · πr³ = {fmt(vol)}"],
                    formulas=["V = 4/3 * pi * r^3"],
                    calculations=[{"expr": f"4/3 * pi * {fmt(r)}^3", "result": fmt(vol)}],
                )
            if "diện tích" in lowered:
                area = sp.simplify(4 * sp.pi * r**2)
                return make_solved(
                    method="sphere_surface_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[f"Diện tích mặt cầu: S = 4πr² = {fmt(area)}"],
                    formulas=["S = 4 * pi * r^2"],
                    calculations=[{"expr": f"4 * pi * {fmt(r)}^2", "result": fmt(area)}],
                )

    return None
