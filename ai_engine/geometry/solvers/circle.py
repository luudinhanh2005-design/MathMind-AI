"""Circle Solver: chu vi, diện tích, bán kính/đường kính, dây cung, góc nội tiếp/ở tâm, cung, tiếp tuyến."""

from __future__ import annotations

import re
from typing import Optional

import sympy as sp

from ai_engine.geometry.schemas import CONTRADICTORY, GeometryProblem, GeometrySolution
from ai_engine.geometry.solvers.base import fmt, make_solved, make_status, to_sympy

_NUM = r"(\d+(?:[.,]\d+)?)"


def _get_radius(problem: GeometryProblem) -> Optional[sp.Expr]:
    for g in problem.givens:
        if g.relation == "radius" and g.value is not None:
            return to_sympy(g.value)
    for g in problem.givens:
        if g.relation == "diameter" and g.value is not None:
            return sp.simplify(to_sympy(g.value) / 2)
    return None


def solve_circle(problem: GeometryProblem) -> Optional[GeometrySolution]:
    lowered = problem.original_text.lower()
    if problem.problem_type != "circle" and not any(
        kw in lowered for kw in ("hình tròn", "đường tròn", "vòng tròn")
    ):
        return None

    unit = problem.unit
    r = _get_radius(problem)

    # 1) Góc ở tâm và góc nội tiếp cùng chắn 1 cung
    central = next((to_sympy(g.value) for g in problem.givens if g.relation == "central_angle" and g.value is not None), None)
    inscribed = next((to_sympy(g.value) for g in problem.givens if g.relation == "inscribed_angle" and g.value is not None), None)
    if central is not None and "góc nội tiếp" in lowered:
        if central <= 0 or central >= 360:
            return make_status(CONTRADICTORY, "Góc ở tâm phải nằm trong (0°, 360°).")
        ans = sp.simplify(central / 2)
        return make_solved(
            method="inscribed_angle_theorem",
            expr=ans,
            unit="độ",
            steps=[
                "Góc nội tiếp bằng nửa số đo góc ở tâm cùng chắn một cung:",
                f"Góc nội tiếp = {fmt(central)}° / 2 = {fmt(ans)}°",
            ],
            formulas=["inscribed = central / 2"],
            calculations=[{"expr": f"{fmt(central)} / 2", "result": fmt(ans)}],
        )
    if inscribed is not None and "góc ở tâm" in lowered:
        if inscribed <= 0 or inscribed >= 180:
            return make_status(CONTRADICTORY, "Góc nội tiếp phải nằm trong (0°, 180°).")
        ans = sp.simplify(2 * inscribed)
        return make_solved(
            method="central_angle_theorem",
            expr=ans,
            unit="độ",
            steps=[
                "Góc ở tâm bằng hai lần góc nội tiếp cùng chắn một cung:",
                f"Góc ở tâm = 2 × {fmt(inscribed)}° = {fmt(ans)}°",
            ],
            formulas=["central = 2 * inscribed"],
            calculations=[{"expr": f"2 * {fmt(inscribed)}", "result": fmt(ans)}],
        )

    # 2) Độ dài dây cung khi biết bán kính R và khoảng cách d từ tâm đến dây
    chord = next((to_sympy(g.value) for g in problem.givens if g.relation == "chord_length" and g.value is not None), None)
    dist_match = re.search(rf"khoảng\s+cách(?:\s+từ\s+tâm[^0-9]*)?\s*(?:là|bằng|=)?\s*{_NUM}", lowered)
    if r is not None and dist_match and ("dây cung" in lowered or "độ dài dây" in lowered):
        d = to_sympy(dist_match.group(1))
        if d >= r:
            return make_status(CONTRADICTORY, f"Khoảng cách từ tâm ({fmt(d)}) >= bán kính ({fmt(r)}).")
        ans = sp.simplify(2 * sp.sqrt(r**2 - d**2))
        return make_solved(
            method="circle_chord_length",
            expr=ans,
            unit=unit,
            steps=[
                f"Bán kính R = {fmt(r)}, khoảng cách từ tâm đến dây d = {fmt(d)}.",
                f"Độ dài dây cung = 2√(R² - d²) = 2√({fmt(r)}² - {fmt(d)}²) = {fmt(ans)}",
            ],
            formulas=["L = 2 * sqrt(R^2 - d^2)"],
            calculations=[{"expr": f"2 * sqrt({fmt(r)}^2 - {fmt(d)}^2)", "result": fmt(ans)}],
        )
    if r is not None and chord is not None and "khoảng cách" in lowered:
        if chord > 2 * r:
            return make_status(CONTRADICTORY, f"Dây cung ({fmt(chord)}) > đường kính ({fmt(2*r)}).")
        d = sp.simplify(sp.sqrt(r**2 - (chord / 2) ** 2))
        return make_solved(
            method="circle_chord_distance",
            expr=d,
            unit=unit,
            steps=[f"Khoảng cách từ tâm đến dây: d = √(R² - (AB/2)²) = {fmt(d)}"],
            formulas=["d = sqrt(R^2 - (c/2)^2)"],
            calculations=[{"expr": f"sqrt({fmt(r)}^2 - ({fmt(chord)}/2)^2)", "result": fmt(d)}],
        )

    # 3) Tiếp tuyến từ điểm ngoài M: MT = sqrt(OM^2 - R^2)
    if r is not None and "tiếp tuyến" in lowered:
        om_match = re.search(rf"(?:OM|khoảng\s+cách\s+từ\s+tâm\s+đến\s+[A-Z])\s*(?:là|bằng|=)?\s*{_NUM}", problem.original_text)
        if om_match:
            om = to_sympy(om_match.group(1))
            if om <= r:
                return make_status(CONTRADICTORY, f"Điểm ngoài phải có OM ({fmt(om)}) > R ({fmt(r)}).")
            mt = sp.simplify(sp.sqrt(om**2 - r**2))
            return make_solved(
                method="circle_tangent_length",
                expr=mt,
                unit=unit,
                steps=[
                    "Tiếp tuyến vuông góc với bán kính tại tiếp điểm (tam giác OTM vuông tại T).",
                    f"MT = √(OM² - R²) = √({fmt(om)}² - {fmt(r)}²) = {fmt(mt)}",
                ],
                formulas=["MT = sqrt(OM^2 - R^2)"],
                calculations=[{"expr": f"sqrt({fmt(om)}^2 - {fmt(r)}^2)", "result": fmt(mt)}],
            )

    # 4) Độ dài cung / diện tích hình quạt khi biết góc alpha và R
    if r is not None and (central is not None or any(g.relation == "angle" for g in problem.givens)):
        alpha = central if central is not None else to_sympy(next(g.value for g in problem.givens if g.relation == "angle"))
        if "độ dài cung" in lowered:
            arc_len = sp.simplify(sp.pi * r * alpha / 180)
            return make_solved(
                method="circle_arc_length",
                expr=arc_len,
                unit=unit,
                steps=[f"Độ dài cung tròn: l = π·R·α / 180 = π·{fmt(r)}·{fmt(alpha)} / 180 = {fmt(arc_len)}"],
                formulas=["l = pi * R * alpha / 180"],
                calculations=[{"expr": f"pi * {fmt(r)} * {fmt(alpha)} / 180", "result": fmt(arc_len)}],
            )
        if "hình quạt" in lowered and "diện tích" in lowered:
            sector = sp.simplify(sp.pi * r**2 * alpha / 360)
            return make_solved(
                method="circle_sector_area",
                expr=sector,
                unit=f"{unit}²" if unit else "",
                steps=[f"Diện tích hình quạt: S = π·R²·α / 360 = {fmt(sector)}"],
                formulas=["S = pi * R^2 * alpha / 360"],
                calculations=[{"expr": f"pi * {fmt(r)}^2 * {fmt(alpha)} / 360", "result": fmt(sector)}],
            )

    # 4b) Bán kính đường tròn nội tiếp tam giác khi biết 3 cạnh (Heron + r=S/p)
    if r is None and ("nội tiếp" in lowered or "noi tiep" in lowered) and "tam giác" in lowered:
        lengths = []
        seen = set()
        for g in problem.givens:
            if g.relation == "length" and len(g.objects) == 2 and g.value is not None:
                k = "".join(sorted(g.objects))
                if k not in seen:
                    seen.add(k)
                    lengths.append(to_sympy(g.value))
        if len(lengths) == 3:
            a, b, c = lengths
            if a + b > c and a + c > b and b + c > a:
                p = sp.simplify((a + b + c) / 2)
                area = sp.simplify(sp.sqrt(p * (p - a) * (p - b) * (p - c)))
                rin = sp.simplify(area / p)
                return make_solved(
                    method="triangle_inradius_heron",
                    expr=rin,
                    unit=unit,
                    steps=[
                        f"Ba cạnh tam giác: a={fmt(a)}, b={fmt(b)}, c={fmt(c)}.",
                        f"Nửa chu vi p = (a+b+c)/2 = {fmt(p)}.",
                        f"Diện tích Heron S = sqrt(p(p-a)(p-b)(p-c)) = {fmt(area)}.",
                        f"Bán kính nội tiếp r = S/p = {fmt(rin)}.",
                    ],
                    formulas=["p=(a+b+c)/2", "S=sqrt(p(p-a)(p-b)(p-c))", "r=S/p"],
                    calculations=[
                        {"expr": f"({fmt(a)}+{fmt(b)}+{fmt(c)})/2", "result": fmt(p)},
                        {"expr": "sqrt(p*(p-a)*(p-b)*(p-c))", "result": fmt(area)},
                        {"expr": f"{fmt(area)}/{fmt(p)}", "result": fmt(rin)},
                    ],
                    intermediates={"p": fmt(p), "S": fmt(area)},
                )

    # 5) Diện tích & Chu vi hình tròn từ bán kính / đường kính
    if r is not None:
        if "diện tích" in lowered:
            area = sp.simplify(sp.pi * r**2)
            return make_solved(
                method="circle_area",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[
                    f"Bán kính r = {fmt(r)}.",
                    f"Diện tích hình tròn: S = πr² = π × {fmt(r)}² = {fmt(area)}",
                ],
                formulas=["S = pi * r^2"],
                calculations=[{"expr": f"pi * {fmt(r)}^2", "result": fmt(area)}],
            )
        if "chu vi" in lowered:
            circ = sp.simplify(2 * sp.pi * r)
            return make_solved(
                method="circle_circumference",
                expr=circ,
                unit=unit,
                steps=[
                    f"Bán kính r = {fmt(r)}.",
                    f"Chu vi hình tròn: C = 2πr = 2π × {fmt(r)} = {fmt(circ)}",
                ],
                formulas=["C = 2 * pi * r"],
                calculations=[{"expr": f"2 * pi * {fmt(r)}", "result": fmt(circ)}],
            )

    return None
