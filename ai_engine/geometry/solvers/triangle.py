"""Triangle Solver: Pythagoras, tổng 3 góc, cân, đều, Heron, đường phụ, đồng dạng."""

from __future__ import annotations

import re
from typing import Optional

import sympy as sp

from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    GeometryProblem,
    GeometrySolution,
    INSUFFICIENT_DATA,
)
from ai_engine.geometry.solvers.base import fmt, make_solved, make_status, to_sympy

_NUM = r"(\d+(?:[.,]\d+)?)"


def _extract_named_segments(problem: GeometryProblem) -> dict[str, sp.Expr]:
    segs: dict[str, sp.Expr] = {}
    for g in problem.givens:
        if g.relation == "length" and len(g.objects) == 2 and g.value is not None:
            name = "".join(g.objects)
            segs[name] = to_sympy(g.value)
            segs[name[::-1]] = to_sympy(g.value)
    return segs


def _extract_right_vertex(problem: GeometryProblem) -> Optional[str]:
    for rel in [*problem.givens, *problem.relations]:
        if rel.relation == "right_angle" and len(rel.points) == 3:
            return rel.points[1]
    m = re.search(r"vuông\s+(?:cân\s+)?tại\s+([A-Z])\b", problem.original_text)
    return m.group(1) if m else None


def _extract_triangle_letters(problem: GeometryProblem) -> Optional[str]:
    for obj in problem.objects:
        if obj.type == "triangle" and len(obj.id) == 3 and obj.id.isalpha():
            return obj.id.upper()
    return None


def solve_triangle(problem: GeometryProblem) -> Optional[GeometrySolution]:
    text = problem.original_text
    lowered = text.lower()
    if problem.problem_type not in {"triangle", "right_triangle"} and "tam giác" not in lowered:
        return None

    unit = problem.unit
    segs = _extract_named_segments(problem)
    tri = _extract_triangle_letters(problem)
    right_v = _extract_right_vertex(problem)

    # 1) Tam giác vuông + Pythagoras
    if right_v and tri and right_v in tri:
        others = [c for c in tri if c != right_v]
        hyp = "".join(others)
        leg1 = f"{right_v}{others[0]}"
        leg2 = f"{right_v}{others[1]}"

        # Hỏi cạnh huyền
        target_seg = ""
        for t in problem.targets:
            if t.relation == "length" and len(t.objects) == 2:
                target_seg = "".join(t.objects)
                break

        if leg1 in segs and leg2 in segs and (target_seg in {hyp, hyp[::-1]} or not target_seg):
            a, b = segs[leg1], segs[leg2]
            c_sq = sp.simplify(a**2 + b**2)
            c = sp.simplify(sp.sqrt(c_sq))
            return make_solved(
                method="pythagorean_theorem",
                expr=c,
                unit=unit,
                steps=[
                    f"Tam giác {tri} vuông tại {right_v}, áp dụng định lý Pythagoras:",
                    f"{hyp}² = {leg1}² + {leg2}²",
                    f"{hyp}² = {fmt(a)}² + {fmt(b)}² = {fmt(c_sq)}",
                    f"{hyp} = √({fmt(c_sq)}) = {fmt(c)}" + (f" {unit}" if unit else ""),
                ],
                formulas=[f"{hyp}^2 = {leg1}^2 + {leg2}^2"],
                calculations=[
                    {"expr": f"{fmt(a)}^2 + {fmt(b)}^2", "result": fmt(c_sq)},
                    {"expr": f"sqrt({fmt(c_sq)})", "result": fmt(c)},
                ],
                intermediates={f"{hyp}^2": fmt(c_sq)},
            )

        # Hỏi 1 cạnh góc vuông khi biết cạnh huyền và cạnh góc vuông còn lại
        if hyp in segs:
            c = segs[hyp]
            known_leg, missing_leg = (
                (leg1, leg2) if leg1 in segs else ((leg2, leg1) if leg2 in segs else ("", ""))
            )
            if known_leg and missing_leg and (not target_seg or target_seg in {missing_leg, missing_leg[::-1]}):
                a = segs[known_leg]
                if a >= c:
                    return make_status(
                        CONTRADICTORY,
                        f"Cạnh góc vuông {known_leg} ({fmt(a)}) >= cạnh huyền {hyp} ({fmt(c)}).",
                    )
                b_sq = sp.simplify(c**2 - a**2)
                b = sp.simplify(sp.sqrt(b_sq))
                return make_solved(
                    method="pythagorean_theorem_leg",
                    expr=b,
                    unit=unit,
                    steps=[
                        f"Tam giác {tri} vuông tại {right_v}, áp dụng định lý Pythagoras:",
                        f"{missing_leg}² = {hyp}² - {known_leg}²",
                        f"{missing_leg}² = {fmt(c)}² - {fmt(a)}² = {fmt(b_sq)}",
                        f"{missing_leg} = √({fmt(b_sq)}) = {fmt(b)}" + (f" {unit}" if unit else ""),
                    ],
                    formulas=[f"{missing_leg}^2 = {hyp}^2 - {known_leg}^2"],
                    calculations=[
                        {"expr": f"{fmt(c)}^2 - {fmt(a)}^2", "result": fmt(b_sq)},
                        {"expr": f"sqrt({fmt(b_sq)})", "result": fmt(b)},
                    ],
                )

        # Diện tích tam giác vuông từ 2 cạnh góc vuông
        if "diện tích" in lowered and leg1 in segs and leg2 in segs:
            a, b = segs[leg1], segs[leg2]
            area = sp.simplify(a * b / 2)
            return make_solved(
                method="right_triangle_area",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[
                    f"Diện tích tam giác vuông {tri} tại {right_v}:",
                    f"S = ({leg1} × {leg2}) / 2 = ({fmt(a)} × {fmt(b)}) / 2 = {fmt(area)}",
                ],
                formulas=["S = (a * b) / 2"],
                calculations=[{"expr": f"({fmt(a)} * {fmt(b)}) / 2", "result": fmt(area)}],
            )

    # 1b) Trung tuyến ứng với cạnh huyền trong tam giác vuông: m = c/2
    if ("trung tuyến" in lowered or "trung tuyen" in lowered) and ("vuông" in lowered or right_v):
        # Try to get two legs from named segments
        leg_vals = []
        if right_v and tri and right_v in tri:
            others = [c for c in tri if c != right_v]
            leg1 = f"{right_v}{others[0]}"
            leg2 = f"{right_v}{others[1]}"
            if leg1 in segs and leg2 in segs:
                leg_vals = [segs[leg1], segs[leg2]]
        # Fallback: extract two explicit leg lengths from text
        if len(leg_vals) < 2:
            m2 = re.search(rf"cạnh(?:\s+(?:là|dài|có độ dài))?[^0-9]*{_NUM}\s*(?:và|,)\s*{_NUM}", lowered)
            if m2:
                leg_vals = [to_sympy(m2.group(1)), to_sympy(m2.group(2))]
        if len(leg_vals) == 2:
            a, b = leg_vals
            hyp = sp.simplify(sp.sqrt(a**2 + b**2))
            median = sp.simplify(hyp / 2)
            # Only answer when question asks for median to hypotenuse / opposite side
            if any(k in lowered for k in ("cạnh huyền", "huyen", "đối diện", "doi dien")):
                return make_solved(
                    method="right_triangle_median_hypotenuse",
                    expr=median,
                    unit=unit,
                    steps=[
                        f"Hai cạnh góc vuông: {fmt(a)}, {fmt(b)}.",
                        f"Cạnh huyền = sqrt({fmt(a)}^2 + {fmt(b)}^2) = {fmt(hyp)}.",
                        f"Trung tuyến ứng cạnh huyền = cạnh huyền / 2 = {fmt(median)}.",
                    ],
                    formulas=["c^2=a^2+b^2", "m_hyp=c/2"],
                    calculations=[
                        {"expr": f"sqrt({fmt(a)}^2 + {fmt(b)}^2)", "result": fmt(hyp)},
                        {"expr": f"{fmt(hyp)}/2", "result": fmt(median)},
                    ],
                    intermediates={"hypotenuse": fmt(hyp)},
                )

    # 1c) Trọng tâm (giao trung tuyến) trong tam giác vuông: CP = 2/3 * median_C
    if ("trung tuyến" in lowered or "trung tuyen" in lowered) and ("gặp nhau" in lowered or "gap nhau" in lowered):
        # Need triangle name and centroid point
        tri_m = re.search(r"tam giác\s+(?:vuông\s+)?\$?\\?triangle\s*([A-Z]{3})\$?", text)
        if not tri_m:
            tri_m = re.search(r"tam giác\s+(?:vuông\s+)?([A-Z]{3})\b", text)
        centroid_m = re.search(r"gặp nhau tại(?: điểm)?\s+\$?([A-Z])\$?", text)
        tri_name = tri_m.group(1).upper() if tri_m else (tri or "")
        centroid = centroid_m.group(1).upper() if centroid_m else ""
        # collect named segment lengths from givens + text
        def _parse_len(v):
            vv = str(v).strip().rstrip(',.')
            vv = vv.replace('\\sqrt', 'sqrt').replace('{', '(').replace('}', ')')
            vv = re.sub(r'(\d)\s*\(', r'\1*(', vv)
            vv = re.sub(r'(\d)(sqrt)', r'\1*\2', vv)
            vv = re.sub(r'\)(sqrt)', r')*\1', vv)
            vv = re.sub(r'\)(\d)', r')*\1', vv)
            return to_sympy(vv)
        seg_local = dict(segs)
        pair = re.search(r'các cạnh \$([A-Z]{2})\$ và \$([A-Z]{2})\$ có độ dài \$([^$]+)\$ và \$([^$]+)\$', text)
        if pair:
            s1, s2, v1, v2 = pair.group(1), pair.group(2), pair.group(3).rstrip(' ,.'), pair.group(4).rstrip(' ,.')
            try:
                seg_local[s1] = _parse_len(v1); seg_local[s1[::-1]] = seg_local[s1]
                seg_local[s2] = _parse_len(v2); seg_local[s2[::-1]] = seg_local[s2]
            except Exception:
                pass
        # also simple AB = 6, BC = 3\sqrt{3}
        for mm in re.finditer(r"\$([A-Z]{2})\s*=\s*([^$]+?)\$", text):
            try:
                seg_local[mm.group(1)] = _parse_len(mm.group(2)); seg_local[mm.group(1)[::-1]] = seg_local[mm.group(1)]
            except Exception:
                pass
        if tri_name and len(tri_name) == 3 and centroid:
            # Determine right angle vertex
            rv = right_v
            if not rv:
                mrv = re.search(r"vuông(?:\s+cân)?\s+tại\s+([A-Z])", text)
                if mrv: rv = mrv.group(1).upper()
            # If not explicit, infer: if two given sides share a vertex and third is missing in a right triangle, shared vertex is likely right angle
            if not rv and ("vuông" in lowered):
                # find which vertex is shared by two known sides among triangle vertices
                known = []
                for a in tri_name:
                    for b in tri_name:
                        if a < b and (a+b) in seg_local:
                            known.append(a+b)
                # try each vertex as right angle
                candidates = []
                for v in tri_name:
                    others = [c for c in tri_name if c != v]
                    leg1, leg2, hyp = v+others[0], v+others[1], others[0]+others[1]
                    if leg1 in seg_local and leg2 in seg_local:
                        candidates.append((v, leg1, leg2, hyp))
                if len(candidates) == 1:
                    rv = candidates[0][0]
            if rv and rv in tri_name:
                others = [c for c in tri_name if c != rv]
                leg1, leg2, hyp_name = rv+others[0], rv+others[1], others[0]+others[1]
                if leg1 in seg_local and leg2 in seg_local:
                    a, b = seg_local[leg1], seg_local[leg2]
                    c_hyp = sp.simplify(sp.sqrt(a**2 + b**2))
                    all_sides = {leg1: a, leg1[::-1]: a, leg2: b, leg2[::-1]: b, hyp_name: c_hyp, hyp_name[::-1]: c_hyp}
                    # target segment like CP, AP, BP
                    target_seg = ""
                    for t in problem.targets:
                        if t.relation == "length" and len(t.objects) == 2:
                            target_seg = "".join(t.objects)
                            break
                    # also detect from question text: "Độ dài của CP"
                    if not target_seg:
                        mt = re.search(r"Độ dài của\s+\$?([A-Z]{2})\$?", text)
                        if mt: target_seg = mt.group(1)
                    if len(target_seg) == 2 and centroid in target_seg:
                        vertex = target_seg.replace(centroid, "")
                        if len(vertex) == 1 and vertex in tri_name:
                            # median from vertex to midpoint of opposite side
                            opp = [x for x in tri_name if x != vertex]
                            s1 = vertex + opp[0]
                            s2 = vertex + opp[1]
                            s3 = opp[0] + opp[1]  # opposite side
                            if s1 in all_sides and s2 in all_sides and s3 in all_sides:
                                m_len = sp.simplify(sp.sqrt(2*all_sides[s1]**2 + 2*all_sides[s2]**2 - all_sides[s3]**2) / 2)
                                ans = sp.simplify(sp.Rational(2,3) * m_len)
                                return make_solved(
                                    method="triangle_centroid_median",
                                    expr=ans,
                                    unit=unit,
                                    steps=[
                                        f"Tam giác {tri_name} vuông tại {rv}: {leg1}={fmt(a)}, {leg2}={fmt(b)}, {hyp_name}={fmt(c_hyp)}.",
                                        f"Trung tuyến từ {vertex}: m = 1/2*sqrt(2*{vertex}{opp[0]}^2 + 2*{vertex}{opp[1]}^2 - {opp[0]}{opp[1]}^2) = {fmt(m_len)}.",
                                        f"Trọng tâm {centroid} chia trung tuyến theo tỉ lệ 2:1 từ đỉnh: {target_seg} = 2/3 * m = {fmt(ans)}.",
                                    ],
                                    formulas=["m_a=sqrt(2b^2+2c^2-a^2)/2", "AG=2/3*m_a"],
                                    calculations=[
                                        {"expr": f"sqrt(2*{fmt(all_sides[s1])}^2+2*{fmt(all_sides[s2])}^2-{fmt(all_sides[s3])}^2)/2", "result": fmt(m_len)},
                                        {"expr": f"2/3*{fmt(m_len)}", "result": fmt(ans)},
                                    ],
                                    intermediates={"median": fmt(m_len), "hypotenuse": fmt(c_hyp)},
                                )

    # 2) Tam giác đều
    if "tam giác đều" in lowered or re.search(r"tam\s+giác\s+[A-Z]{3}\s+đều\b", text):
        side = None
        for g in problem.givens:
            if g.relation in {"side", "length"} and g.value is not None:
                side = to_sympy(g.value)
                break
        if side is not None:
            if "diện tích" in lowered:
                area = sp.simplify(side**2 * sp.sqrt(3) / 4)
                return make_solved(
                    method="equilateral_triangle_area",
                    expr=area,
                    unit=f"{unit}²" if unit else "",
                    steps=[
                        f"Tam giác đều cạnh a = {fmt(side)}.",
                        "Áp dụng công thức S = a²√3 / 4",
                        f"S = {fmt(side)}²√3 / 4 = {fmt(area)}",
                    ],
                    formulas=["S = a^2 * sqrt(3) / 4"],
                    calculations=[{"expr": f"({fmt(side)}^2 * sqrt(3)) / 4", "result": fmt(area)}],
                )
            if "chu vi" in lowered:
                perim = sp.simplify(3 * side)
                return make_solved(
                    method="equilateral_triangle_perimeter",
                    expr=perim,
                    unit=unit,
                    steps=[f"Chu vi tam giác đều: C = 3 × {fmt(side)} = {fmt(perim)}"],
                    formulas=["C = 3 * a"],
                    calculations=[{"expr": f"3 * {fmt(side)}", "result": fmt(perim)}],
                )
            if "đường cao" in lowered or "chiều cao" in lowered:
                h = sp.simplify(side * sp.sqrt(3) / 2)
                return make_solved(
                    method="equilateral_triangle_height",
                    expr=h,
                    unit=unit,
                    steps=[f"Đường cao tam giác đều: h = a√3 / 2 = {fmt(h)}"],
                    formulas=["h = a * sqrt(3) / 2"],
                    calculations=[{"expr": f"{fmt(side)} * sqrt(3) / 2", "result": fmt(h)}],
                )

    # 3) Tổng ba góc trong tam giác
    angle_givens = [g for g in problem.givens if g.relation == "angle" and g.value is not None]
    if any(t.relation == "angle" for t in problem.targets):
        if right_v and len(angle_givens) == 1:
            a1 = to_sympy(angle_givens[0].value)
            if a1 <= 0 or a1 >= 90:
                return make_status(CONTRADICTORY, f"Góc nhọn tam giác vuông {fmt(a1)}° không hợp lệ.")
            ans = sp.simplify(90 - a1)
            return make_solved(
                method="triangle_angle_sum_right",
                expr=ans,
                unit="độ",
                steps=[
                    "Tổng ba góc trong tam giác bằng 180°, có một góc vuông 90°.",
                    f"Góc còn lại = 180° - 90° - {fmt(a1)}° = {fmt(ans)}°",
                ],
                formulas=["A + B + C = 180"],
                calculations=[{"expr": f"180 - 90 - {fmt(a1)}", "result": fmt(ans)}],
            )
        if len(angle_givens) == 2:
            a1, a2 = to_sympy(angle_givens[0].value), to_sympy(angle_givens[1].value)
            if a1 + a2 >= 180:
                return make_status(CONTRADICTORY, "Tổng hai góc trong tam giác >= 180°.")
            ans = sp.simplify(180 - a1 - a2)
            return make_solved(
                method="triangle_angle_sum",
                expr=ans,
                unit="độ",
                steps=[
                    "Tổng ba góc trong tam giác bằng 180°.",
                    f"Góc cần tìm = 180° - {fmt(a1)}° - {fmt(a2)}° = {fmt(ans)}°",
                ],
                formulas=["A + B + C = 180"],
                calculations=[{"expr": f"180 - {fmt(a1)} - {fmt(a2)}", "result": fmt(ans)}],
            )

    # 4) Tam giác với đáy + chiều cao
    bases = [to_sympy(g.value) for g in problem.givens if g.relation == "base" and g.value is not None]
    heights = [to_sympy(g.value) for g in problem.givens if g.relation == "height" and g.value is not None]
    if "diện tích" in lowered and bases and heights:
        b, h = bases[0], heights[0]
        area = sp.simplify(b * h / 2)
        return make_solved(
            method="triangle_area_base_height",
            expr=area,
            unit=f"{unit}²" if unit else "",
            steps=[
                f"Đáy = {fmt(b)}, chiều cao = {fmt(h)}.",
                f"S = (đáy × chiều cao) / 2 = ({fmt(b)} × {fmt(h)}) / 2 = {fmt(area)}",
            ],
            formulas=["S = (b * h) / 2"],
            calculations=[{"expr": f"({fmt(b)} * {fmt(h)}) / 2", "result": fmt(area)}],
        )

    # 5) 3 cạnh tam giác -> Chu vi / Heron / Trung tuyến
    # Lấy độ dài 3 cạnh phân biệt từ segs (hoặc regex "3 cạnh lần lượt là a, b, c")
    distinct_lengths: list[sp.Expr] = []
    seen_seg_keys: set[str] = set()
    for g in problem.givens:
        if g.relation == "length" and len(g.objects) == 2 and g.value is not None:
            k = "".join(sorted(g.objects))
            if k not in seen_seg_keys:
                seen_seg_keys.add(k)
                distinct_lengths.append(to_sympy(g.value))

    if len(distinct_lengths) < 3:
        m3 = re.search(
            rf"(?:ba|3)\s+cạnh[^0-9]*{_NUM}\s*[,;]\s*{_NUM}\s*(?:,|;|và)\s*{_NUM}",
            lowered,
        )
        if m3:
            distinct_lengths = [to_sympy(m3.group(1)), to_sympy(m3.group(2)), to_sympy(m3.group(3))]

    if len(distinct_lengths) == 3:
        a, b, c = distinct_lengths
        if a + b <= c or a + c <= b or b + c <= a:
            return make_status(
                CONTRADICTORY,
                f"Ba cạnh {fmt(a)}, {fmt(b)}, {fmt(c)} vi phạm bất đẳng thức tam giác.",
            )
        if "chu vi" in lowered:
            perim = sp.simplify(a + b + c)
            return make_solved(
                method="triangle_perimeter",
                expr=perim,
                unit=unit,
                steps=[f"Chu vi tam giác: C = {fmt(a)} + {fmt(b)} + {fmt(c)} = {fmt(perim)}"],
                formulas=["C = a + b + c"],
                calculations=[{"expr": f"{fmt(a)} + {fmt(b)} + {fmt(c)}", "result": fmt(perim)}],
            )
        if "diện tích" in lowered:
            p = sp.simplify((a + b + c) / 2)
            area = sp.simplify(sp.sqrt(p * (p - a) * (p - b) * (p - c)))
            return make_solved(
                method="triangle_heron",
                expr=area,
                unit=f"{unit}²" if unit else "",
                steps=[
                    f"Nửa chu vi p = ({fmt(a)} + {fmt(b)} + {fmt(c)}) / 2 = {fmt(p)}",
                    f"Áp dụng công thức Heron: S = √(p(p-a)(p-b)(p-c)) = {fmt(area)}",
                ],
                formulas=["p = (a + b + c) / 2", "S = sqrt(p*(p-a)*(p-b)*(p-c))"],
                calculations=[
                    {"expr": f"({fmt(a)} + {fmt(b)} + {fmt(c)}) / 2", "result": fmt(p)},
                    {"expr": f"sqrt({fmt(p)}*({fmt(p)}-{fmt(a)})*({fmt(p)}-{fmt(b)})*({fmt(p)}-{fmt(c)}))", "result": fmt(area)},
                ],
                intermediates={"p": fmt(p)},
            )
        if "trung tuyến" in lowered:
            # Trung tuyến ứng với cạnh thứ nhất (hoặc nếu chỉ rõ)
            m_a = sp.simplify(sp.sqrt(2 * b**2 + 2 * c**2 - a**2) / 2)
            return make_solved(
                method="triangle_median",
                expr=m_a,
                unit=unit,
                steps=[
                    f"Độ dài đường trung tuyến ứng với cạnh {fmt(a)}:",
                    f"m_a = 1/2 * √(2b² + 2c² - a²) = {fmt(m_a)}",
                ],
                formulas=["m_a = sqrt(2*b^2 + 2*c^2 - a^2) / 2"],
                calculations=[{"expr": f"sqrt(2*{fmt(b)}^2 + 2*{fmt(c)}^2 - {fmt(a)}^2) / 2", "result": fmt(m_a)}],
            )

    # 6) Hai tam giác đồng dạng: tỉ số cạnh
    sim_rels = [r for r in problem.relations if r.relation == "similar" and len(r.objects) == 2]
    if sim_rels and len(problem.targets) == 1 and problem.targets[0].relation == "length":
        t1, t2 = sim_rels[0].objects[0], sim_rels[0].objects[1]
        target_seg = "".join(problem.targets[0].objects)
        if len(t1) == 3 and len(t2) == 3 and len(target_seg) == 2:
            # Map các cạnh tương ứng
            pairs = [
                (t1[0] + t1[1], t2[0] + t2[1]),
                (t1[1] + t1[2], t2[1] + t2[2]),
                (t1[0] + t1[2], t2[0] + t2[2]),
            ]
            ratio = None
            for s1, s2 in pairs:
                if s1 in segs and s2 in segs:
                    ratio = sp.simplify(segs[s2] / segs[s1])
                    break
            if ratio is not None:
                for s1, s2 in pairs:
                    if target_seg in {s2, s2[::-1]} and s1 in segs:
                        ans = sp.simplify(segs[s1] * ratio)
                        return make_solved(
                            method="similar_triangles_ratio",
                            expr=ans,
                            unit=unit,
                            steps=[
                                f"Vì Δ{t1} ~ Δ{t2}, tỉ số đồng dạng k = {fmt(ratio)}.",
                                f"{target_seg} = {s1} × k = {fmt(segs[s1])} × {fmt(ratio)} = {fmt(ans)}",
                            ],
                            formulas=["k = s2 / s1"],
                            calculations=[{"expr": f"{fmt(segs[s1])} * {fmt(ratio)}", "result": fmt(ans)}],
                        )
                    if target_seg in {s1, s1[::-1]} and s2 in segs:
                        ans = sp.simplify(segs[s2] / ratio)
                        return make_solved(
                            method="similar_triangles_ratio",
                            expr=ans,
                            unit=unit,
                            steps=[
                                f"Vì Δ{t1} ~ Δ{t2}, tỉ số đồng dạng k = {fmt(ratio)}.",
                                f"{target_seg} = {s2} / k = {fmt(segs[s2])} / {fmt(ratio)} = {fmt(ans)}",
                            ],
                            formulas=["s1 = s2 / k"],
                            calculations=[{"expr": f"{fmt(segs[s2])} / {fmt(ratio)}", "result": fmt(ans)}],
                        )

    return None
