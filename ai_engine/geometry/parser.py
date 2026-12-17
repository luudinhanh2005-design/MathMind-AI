"""Geometry Parser cho đề toán hình học tiếng Việt.

Chuyển đề bài tiếng Việt (và khối ``[asy]`` nếu có) thành ``GeometryProblem``
có cấu trúc. Nguyên tắc:
- Không tự tạo dữ kiện không xuất hiện trong đề.
- Thiếu dữ kiện rõ ràng -> ``status = INSUFFICIENT_DATA``.
- Dữ kiện mâu thuẫn rõ ràng -> ``status = CONTRADICTORY``.
"""

from __future__ import annotations

import re
from typing import Any

from ai_engine.geometry.asy_parser import parse_asy
from ai_engine.geometry.target_extractor import extract_target
from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    GeometryObject,
    GeometryProblem,
    GeometryRelation,
    GeometryTarget,
    INSUFFICIENT_DATA,
    PARSED,
    UNSUPPORTED,
)

_NUM = r"[-+]?\d+(?:[.,]\d+)?"
_POS_NUM = r"\d+(?:[.,]\d+)?"
_UNIT_RE = r"(cm|mm|dm|km|m|đơn\s+vị(?:\s+độ\s+dài)?|độ|°|\\?\^\s*\\?circ)"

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

_SOLID_TYPES = (
    ("hình lập phương", "cube"),
    ("lập phương", "cube"),
    ("hình hộp chữ nhật", "rectangular_prism"),
    ("hình lăng trụ", "prism"),
    ("lăng trụ", "prism"),
    ("hình chóp", "pyramid"),
    ("hình trụ", "cylinder"),
    ("hình nón", "cone"),
    ("hình cầu", "sphere"),
    ("mặt cầu", "sphere"),
)


def _to_float(raw: str) -> float:
    return float(str(raw).strip().replace(",", "."))


def _clean_latex_text(text: str) -> str:
    cleaned = str(text or "")
    cleaned = cleaned.replace("$", " ")
    cleaned = re.sub(r"\\overline\s*\{([^{}]+)\}", r"\1", cleaned)
    cleaned = re.sub(r"\\triangle\s*", "tam giác ", cleaned)
    cleaned = re.sub(r"\\angle\s*", "góc ", cleaned)
    cleaned = re.sub(r"\^?\s*\\circ", " độ", cleaned)
    cleaned = cleaned.replace("°", " độ")
    cleaned = re.sub(r"\\perp\b", " vuông góc ", cleaned)
    cleaned = re.sub(r"\\parallel\b", " song song ", cleaned)
    cleaned = re.sub(r"\\sim\b", " đồng dạng ", cleaned)
    cleaned = re.sub(r"\\pi\b", "pi", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _detect_unit(text: str) -> str:
    for match in re.finditer(r"\b(cm|mm|dm|km|m)\b", text):
        return match.group(1)
    return ""


_PROOF_CLAUSE_RE = re.compile(
    r"[^.!?]*(?:chứng\s*minh|cmr|chứng\s*tỏ)[^.!?]*", re.IGNORECASE
)


def _proof_spans(text: str) -> list[tuple[int, int]]:
    """Vị trí các mệnh đề chứng minh để không thu chúng làm giả thiết."""
    return [(m.start(), m.end()) for m in _PROOF_CLAUSE_RE.finditer(text)]


def _in_spans(position: int, spans: list[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in spans)


def _has_non_proof_occurrence(
    text: str, keyword: str, spans: list[tuple[int, int]]
) -> bool:
    for match in re.finditer(re.escape(keyword), text, flags=re.IGNORECASE):
        if not _in_spans(match.start(), spans):
            return True
    return False


class GeometryParser:
    """Bộ phân tích đề toán hình học tiếng Việt."""

    def parse(self, problem: str, asy_code: str | None = None) -> GeometryProblem:
        original = str(problem or "").strip()
        if not original:
            return GeometryProblem(
                original_text="",
                problem_type="unknown",
                status=INSUFFICIENT_DATA,
                issues=["Đề bài rỗng"],
            )

        diagram = parse_asy(asy_code if asy_code else original)
        if diagram.status == UNSUPPORTED and not diagram.raw_asy:
            diagram_out = None
        else:
            diagram_out = diagram

        norm = _clean_latex_text(original)
        lowered = norm.lower()
        unit = _detect_unit(lowered)
        proof_spans = _proof_spans(norm)

        objects: list[GeometryObject] = []
        givens: list[GeometryRelation] = []
        relations: list[GeometryRelation] = []
        targets: list[GeometryTarget] = []
        issues: list[str] = []

        seen_objects: set[tuple[str, str]] = set()

        def add_object(oid: str, otype: str, **props: Any) -> None:
            key = (oid, otype)
            if key in seen_objects:
                return
            seen_objects.add(key)
            objects.append(GeometryObject(id=oid, type=otype, properties=props))

        # ------------------------------------------------------------------
        # 1. Nhận diện đối tượng hình học
        # ------------------------------------------------------------------
        # Tam giác ABC
        for m in re.finditer(r"[Tt]am\s+giác\s+(?:vuông\s+|cân\s+|đều\s+)?([A-Z]{3})\b", norm):
            tri = m.group(1)
            add_object(tri, "triangle")
            for pt in tri:
                add_object(pt, "point")

        # Tứ giác / hình thang / bình hành / thoi / chữ nhật / vuông ABCD
        for shape_kw, otype in (
            ("hình vuông", "square"),
            ("hình chữ nhật", "rectangle"),
            ("hình bình hành", "parallelogram"),
            ("hình thoi", "rhombus"),
            ("hình thang", "trapezoid"),
            ("tứ giác", "quadrilateral"),
        ):
            for m in re.finditer(rf"{shape_kw}\s+([A-Z]{{4}})\b", norm, flags=re.I):
                qid = m.group(1).upper()
                add_object(qid, otype)
                for pt in qid:
                    add_object(pt, "point")
            if shape_kw in lowered and not any(o.type == otype for o in objects):
                add_object(otype, otype)

        if "tam giác" in lowered and not any(o.type == "triangle" for o in objects):
            add_object("triangle", "triangle")

        if "hình tròn" in lowered or "đường tròn" in lowered or "vòng tròn" in lowered:
            m_circle = re.search(r"(?:đường|hình)\s+tròn\s*\(\s*([A-Z])\s*(?:[,;]\s*([^)]+))?\)", norm)
            if m_circle:
                add_object(m_circle.group(1), "circle", center=m_circle.group(1))
            else:
                add_object("circle", "circle")

        for kw, stype in _SOLID_TYPES:
            if kw in lowered:
                add_object(stype, stype)
                break

        for poly_kw, n_sides in _POLYGON_SIDES.items():
            if poly_kw in lowered and n_sides >= 4:
                if not any(o.type == "polygon" for o in objects):
                    add_object(poly_kw, "polygon", sides=n_sides)
        m_poly_n = re.search(r"đa\s+giác\s+(?:đều\s+)?(?:có\s+)?(\d+)\s+cạnh", lowered)
        if m_poly_n:
            add_object(
                "polygon",
                "polygon",
                sides=int(m_poly_n.group(1)),
                regular="đều" in lowered,
            )
        elif "đa giác" in lowered and not any(o.type == "polygon" for o in objects):
            add_object("polygon", "polygon", regular="đều" in lowered)

        # Điểm có tọa độ: A(1, 2) hoặc A = (1, 2)
        for m in re.finditer(
            rf"\b([A-Z])\s*(?:=)?\s*\(\s*({_NUM})\s*[,;]\s*({_NUM})\s*\)",
            norm,
        ):
            pid = m.group(1)
            x_val, y_val = _to_float(m.group(2)), _to_float(m.group(3))
            add_object(pid, "point", coordinates=[x_val, y_val])
            givens.append(
                GeometryRelation(
                    relation="point_coordinates",
                    objects=[pid],
                    value=[x_val, y_val],
                )
            )

        # Đường thẳng phương trình: y = ax + b
        for m in re.finditer(
            rf"\b([dΔ]\d*)\s*:\s*y\s*=\s*([+-]?\s*(?:\d+(?:[.,]\d+)?)?)\s*\*?\s*x\s*([+-]\s*{_POS_NUM})?",
            norm,
            flags=re.I,
        ):
            lid = m.group(1)
            a_raw = (m.group(2) or "1").replace(" ", "")
            if a_raw in {"", "+"}:
                a_raw = "1"
            elif a_raw == "-":
                a_raw = "-1"
            b_str = (m.group(3) or "0").replace(" ", "")
            add_object(lid, "line")
            givens.append(
                GeometryRelation(
                    relation="line_slope_intercept",
                    objects=[lid],
                    value={"m": _to_float(a_raw), "b": _to_float(b_str)},
                )
            )

        # ------------------------------------------------------------------
        # 2. Nhận diện quan hệ & dữ kiện số
        # ------------------------------------------------------------------
        # Tam giác ABC vuông tại A
        for m in re.finditer(r"[Tt]am\s+giác\s+([A-Z]{3})\s+vuông\s+(?:cân\s+)?tại\s+([A-Z])\b", norm):
            tri, vertex = m.group(1), m.group(2)
            others = [ch for ch in tri if ch != vertex]
            if len(others) == 2:
                rel = GeometryRelation(
                    relation="right_angle",
                    points=[others[0], vertex, others[1]],
                )
                givens.append(rel)
                relations.append(rel)
            if "vuông cân" in m.group(0).lower() and len(others) == 2:
                iso_rel = GeometryRelation(
                    relation="equal_length",
                    objects=[f"{vertex}{others[0]}", f"{vertex}{others[1]}"],
                )
                relations.append(iso_rel)

        # Tam giác ABC cân tại A
        for m in re.finditer(r"[Tt]am\s+giác\s+([A-Z]{3})\s+cân\s+tại\s+([A-Z])\b", norm):
            tri, vertex = m.group(1), m.group(2)
            others = [ch for ch in tri if ch != vertex]
            if len(others) == 2:
                rel = GeometryRelation(
                    relation="isosceles",
                    objects=[tri],
                    points=[vertex, others[0], others[1]],
                )
                relations.append(rel)

        # Tam giác đều
        if "tam giác đều" in lowered or re.search(r"tam\s+giác\s+[A-Z]{3}\s+đều\b", norm):
            relations.append(GeometryRelation(relation="equilateral", objects=["triangle"]))

        # Vuông góc: AB vuông góc AC / AB ⊥ AC
        for m in re.finditer(
            r"\b([A-Z]{2}|d\d*)\s+(?:vuông\s+góc(?:\s+với)?|⊥)\s+([A-Z]{2}|d\d*)\b",
            norm,
        ):
            if _in_spans(m.start(), proof_spans):
                continue
            rel = GeometryRelation(
                relation="perpendicular",
                objects=[m.group(1), m.group(2)],
            )
            givens.append(rel)
            relations.append(rel)

        # Song song: AB song song CD / d // AB
        for m in re.finditer(
            r"\b([A-Z]{2}|d\d*)\s+(?:song\s+song(?:\s+với)?|//)\s+([A-Z]{2}|d\d*)\b",
            norm,
        ):
            if _in_spans(m.start(), proof_spans):
                continue
            rel = GeometryRelation(
                relation="parallel",
                objects=[m.group(1), m.group(2)],
            )
            givens.append(rel)
            relations.append(rel)

        # Trung điểm: M là trung điểm của AB
        for m in re.finditer(
            r"\b([A-Z])\s+là\s+trung\s+điểm(?:\s+của)?\s+([A-Z]{2})\b",
            norm,
        ):
            rel = GeometryRelation(
                relation="midpoint",
                points=[m.group(1)],
                objects=[m.group(2)[0], m.group(2)[1]],
            )
            givens.append(rel)
            relations.append(rel)

        # Đồng dạng: tam giác ABC và DEF đồng dạng / tam giác ABC đồng dạng tam giác DEF
        for m in re.finditer(
            r"[Tt]am\s+giác\s+([A-Z]{3})\s+(?:và|với)\s+(?:[Tt]am\s+giác\s+)?([A-Z]{3})\s+đồng\s+dạng",
            norm,
        ):
            rel = GeometryRelation(relation="similar", objects=[m.group(1), m.group(2)])
            relations.append(rel)
        for m in re.finditer(
            r"[Tt]am\s+giác\s+([A-Z]{3})\s+đồng\s+dạng(?:\s+với)?\s+(?:[Tt]am\s+giác\s+)?([A-Z]{3})",
            norm,
        ):
            rel = GeometryRelation(relation="similar", objects=[m.group(1), m.group(2)])
            relations.append(rel)

        # Đường cao / trung tuyến / phân giác / tiếp tuyến / dây cung / đối xứng / thẳng hàng
        for kw, rel_name in (
            ("đường cao", "altitude"),
            ("trung tuyến", "median"),
            ("phân giác", "angle_bisector"),
            ("trung trực", "perpendicular_bisector"),
            ("tiếp tuyến", "tangent"),
            ("tiếp xúc", "tangent"),
            ("dây cung", "chord"),
            ("đối xứng", "symmetric"),
            ("thẳng hàng", "collinear"),
            ("cùng phương", "collinear_direction"),
            ("thuộc đường tròn", "on_circle"),
            ("nằm trên", "on_line"),
            ("cắt nhau", "intersect"),
        ):
            if _has_non_proof_occurrence(norm, kw, proof_spans):
                relations.append(GeometryRelation(relation=rel_name))

        # Độ dài đoạn thẳng: AB = 3 cm, AC = 4
        for m in re.finditer(
            rf"\b([A-Z]{{2}})\s*=\s*({_NUM})\s*(?:cm|mm|dm|km|m)?\b",
            norm,
        ):
            seg = m.group(1)
            val = _to_float(m.group(2))
            if val <= 0:
                issues.append(f"Độ dài đoạn {seg} = {val} không hợp lệ (<= 0)")
            givens.append(
                GeometryRelation(
                    relation="length",
                    objects=[seg[0], seg[1]],
                    value=val,
                    unit=unit,
                )
            )

        # Độ dài là bội của bán kính: OA = 2R (giữ ký hiệu R).
        for m in re.finditer(rf"\b([A-Z]{{2}})\s*=\s*({_POS_NUM})\s*[Rr]\b", norm):
            seg = m.group(1)
            givens.append(
                GeometryRelation(
                    relation="length",
                    objects=[seg[0], seg[1]],
                    value=f"{m.group(2)}*R",
                )
            )

        # Số đo góc: góc BAC = 90 độ, góc A = 60 độ
        for m in re.finditer(
            rf"góc\s+([A-Z]{{1,3}})\s*(?:=|bằng)?\s*({_NUM})\s*(?:độ)?",
            norm,
        ):
            ang = m.group(1)
            val = _to_float(m.group(2))
            if val <= 0 or val >= 360:
                issues.append(f"Số đo góc {ang} = {val}° không hợp lệ")
            if val == 90 and len(ang) == 3:
                rt = GeometryRelation(relation="right_angle", points=list(ang))
                givens.append(rt)
                relations.append(rt)
            else:
                givens.append(
                    GeometryRelation(
                        relation="angle",
                        points=list(ang),
                        value=val,
                        unit="độ",
                    )
                )

        # Các nhãn đo tường minh (bán kính, đường kính, dài, rộng, đáy, cao, cạnh...)
        measure_specs = (
            ("radius", (r"bán\s+kính(?:\s+(?:r|R))?", r"\b[rR]\b")),
            ("diameter", (r"đường\s+kính(?:\s+d)?",)),
            ("length_side", (r"chiều\s+dài",)),
            ("width_side", (r"chiều\s+rộng",)),
            ("base", (r"cạnh\s+đáy", r"đáy\s+lớn", r"đáy\s+nhỏ", r"đáy")),
            ("height", (r"chiều\s+cao", r"đường\s+cao")),
            ("side", (r"cạnh\s+góc\s+vuông", r"cạnh\s+huyền", r"cạnh\s+bên", r"cạnh")),
            ("central_angle", (r"góc\s+ở\s+tâm",)),
            ("inscribed_angle", (r"góc\s+nội\s+tiếp",)),
            ("chord_length", (r"dây\s+cung(?:\s+dài)?",)),
            ("diagonal", (r"đường\s+chéo",)),
        )
        for rel_key, patterns in measure_specs:
            for pat in patterns:
                for m in re.finditer(
                    rf"{pat}\s*(?:là|bằng|=|:)?\s*({_NUM})\s*(?:cm|mm|dm|km|m|độ)?",
                    lowered,
                ):
                    val = _to_float(m.group(1))
                    if val <= 0:
                        issues.append(f"Giá trị {rel_key} = {val} không hợp lệ (<= 0)")
                    givens.append(
                        GeometryRelation(
                            relation=rel_key,
                            value=val,
                            unit=unit,
                        )
                    )

        # Hợp nhất dữ kiện từ Asy nếu có
        if diagram_out and diagram_out.status == PARSED:
            for rel in diagram_out.relations:
                rtype = rel.get("relation", "")
                if rtype == "right_angle" and rel.get("points"):
                    r = GeometryRelation(
                        relation="right_angle",
                        points=list(rel["points"]),
                        source="asy",
                    )
                    givens.append(r)
                    relations.append(r)
                elif rtype == "midpoint" and rel.get("point") and rel.get("objects"):
                    r = GeometryRelation(
                        relation="midpoint",
                        points=[rel["point"]],
                        objects=list(rel["objects"]),
                        source="asy",
                    )
                    relations.append(r)

        # ------------------------------------------------------------------
        # 3. Nhận diện mục tiêu cần tìm (requested target) - chỉ từ mệnh đề hỏi
        # ------------------------------------------------------------------
        extraction = extract_target(original)
        targets = list(extraction.requested_targets)
        # Bổ sung object/point hints từ parse nếu extractor chưa bắt được
        for t in targets:
            if t.relation == "length" and not t.objects:
                for m in re.finditer(r"(?:[Tt]ính|[Tt]ìm)(?:\s+độ\s+dài)?(?:\s+cạnh|\s+đoạn)?\s+([A-Z]{2})\b", norm):
                    seg = m.group(1)
                    t.objects = [seg[0], seg[1]]
                    break
            if t.relation == "angle" and not t.points:
                for m in re.finditer(r"(?:[Tt]ính|[Tt]ìm)(?:\s+số\s*đo)?\s+[Gg]óc\s+([A-Z]{1,3})\b", norm):
                    t.points = list(m.group(1))
                    break
        # Nếu extractor không chắc nhưng có pattern tường minh "Tính BC/góc ABC" thì vẫn lấy
        if not targets:
            for m in re.finditer(r"(?:[Tt]ính|[Tt]ìm|[Tt]ính\s+độ\s+dài)\s+(?:độ\s*dài\s*)?(?:cạnh\s+|đoạn\s+)?([A-Z]{2})\b", norm):
                seg = m.group(1)
                targets.append(GeometryTarget(relation="length", objects=[seg[0], seg[1]], unit=unit))
            for m in re.finditer(r"(?:[Tt]ính|[Tt]ìm)(?:\s+số\s+đo)?\s+[Gg]óc\s+([A-Z]{1,3})\b", norm):
                targets.append(GeometryTarget(relation="angle", points=list(m.group(1)), unit="độ"))
            if targets:
                extraction.requested_targets = list(targets)
                extraction.target_confidence = max(extraction.target_confidence, 0.75)
                extraction.solver_eligible = True
                extraction.solver_ineligibility_reason = ""

        # ------------------------------------------------------------------
        # 4. Xác định problem_type & kiểm tra mâu thuẫn / thiếu dữ kiện
        # ------------------------------------------------------------------
        problem_type = self._infer_problem_type(lowered, objects, givens)

        # Kiểm tra mâu thuẫn cơ bản
        angles = [g.value for g in givens if g.relation == "angle" and isinstance(g.value, (int, float))]
        if problem_type in {"triangle", "right_triangle"} and len(angles) >= 2:
            if sum(angles[:3]) >= 180 and len(angles) == 2:
                issues.append("Tổng hai góc tam giác >= 180°")
            elif len(angles) >= 3 and abs(sum(angles[:3]) - 180) > 1e-6:
                issues.append("Tổng ba góc tam giác khác 180°")

        # Kiểm tra bán kính & đường kính cùng xuất hiện nhưng mâu thuẫn
        radii = [g.value for g in givens if g.relation == "radius" and isinstance(g.value, (int, float))]
        diams = [g.value for g in givens if g.relation == "diameter" and isinstance(g.value, (int, float))]
        if radii and diams and abs(diams[0] - 2 * radii[0]) > 1e-6:
            issues.append(f"Mâu thuẫn: đường kính ({diams[0]}) != 2 * bán kính ({radii[0]})")

        if issues:
            status = CONTRADICTORY
        elif not givens and not relations and not objects:
            status = INSUFFICIENT_DATA if targets else UNSUPPORTED
        else:
            status = PARSED

        return GeometryProblem(
            original_text=original,
            problem_type=problem_type,
            objects=objects,
            givens=givens,
            relations=relations,
            targets=targets,
            diagram=diagram_out,
            status=status,
            issues=issues,
            unit=unit,
            target_extraction=extraction,
        )

    @staticmethod
    def _infer_problem_type(
        lowered: str,
        objects: list[GeometryObject],
        givens: list[GeometryRelation],
    ) -> str:
        for _, stype in _SOLID_TYPES:
            if any(o.type == stype for o in objects):
                return f"solid_{stype}"
        if any(g.relation == "point_coordinates" for g in givens) or "tọa độ" in lowered or "toạ độ" in lowered:
            return "coordinate"
        if any(o.type == "circle" for o in objects):
            return "circle"
        if any(o.type == "triangle" for o in objects):
            if "vuông" in lowered or any(g.relation == "right_angle" for g in givens):
                return "right_triangle"
            return "triangle"
        for o in objects:
            if o.type in {"square", "rectangle", "parallelogram", "rhombus", "trapezoid", "quadrilateral"}:
                return o.type
        if any(o.type == "polygon" for o in objects):
            return "polygon"
        return "general_geometry"
