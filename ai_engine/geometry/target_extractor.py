"""Target Extraction: tách Given facts và Requested target từ đề hình học.

Nguyên tắc:
- Chỉ xác định mục tiêu từ mệnh đề hỏi/yêu cầu (thường ở cuối câu).
- Không dùng từ khóa xuất hiện trong giả thiết để suy ra requested target.
- Không suy đoán khi không chắc chắn.
"""

from __future__ import annotations

import re

from ai_engine.geometry.schemas import GeometryTarget, TargetExtraction

_REQUEST_VERBS = (
    r"tính", r"tìm", r"xác\s*định", r"hãy\s+tính", r"hãy\s+tìm",
    r"hãy\s+xác\s*định", r"cho\s+biết", r"hỏi", r"tính\s+giá\s+trị",
    r"tìm\s+giá\s+trị", r"xác\s*định\s+giá\s*trị",
)

_PROOF_PATTERNS = (
    r"\bchứng\s*minh\b",
    r"\bcmr\b",
    r"\bchứng\s*tỏ\b",
    r"\bgiải\s*thích\s*vì\s*sao\b",
)

_OBJECT_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("shaded_region", (r"vùng\s*(?:bóng|được\s*tô|tô\s*đậm|tô\s*màu|gạch\s*chéo)", r"phần\s*(?:tô|bóng|gạch|còn\s*lại|được\s*tô)", r"phần\s*màu")),
    ("inscribed_triangle", (r"tam\s*giác\s*nội\s*tiếp",)),
    ("triangle", (r"tam\s*giác",)),
    ("square", (r"hình\s*vuông",)),
    ("rectangle", (r"hình\s*chữ\s*nhật",)),
    ("parallelogram", (r"hình\s*bình\s*hành",)),
    ("rhombus", (r"hình\s*thoi",)),
    ("trapezoid", (r"hình\s*thang",)),
    ("circle", (r"hình\s*tròn", r"đường\s*tròn", r"vòng\s*tròn")),
    ("polygon", (r"(?:ngũ|lục|thất|bát|cửu|thập)(?:\s+|-)?giác", r"\d+\s*-?\s*giác", r"đa\s*giác")),
    ("cube", (r"lập\s*phương",)),
    ("rectangular_prism", (r"hình\s*hộp\s*chữ\s*nhật", r"hộp\s*chữ\s*nhật")),
    ("prism", (r"lăng\s*trụ",)),
    ("pyramid", (r"kim\s*tự\s*tháp", r"hình\s*chóp",)),
    ("cylinder", (r"hình\s*trụ",)),
    ("cone", (r"hình\s*nón",)),
    ("sphere", (r"hình\s*cầu", r"mặt\s*cầu")),
    ("segment", (r"đoạn\s*thẳng", r"cạnh\b")),
    ("quadrilateral", (r"tứ\s*giác",)),
]

_UNIT_HINTS = (
    (r"độ\b(?!\s*dài)|°|\\circ|\bgóc\b", "độ"),
    (r"cm\s*\^?\s*2|cm²|centimet\s*vuông|cm\s*vuông", "cm2"),
    (r"cm\s*\^?\s*3|cm³|centimet\s*khối|cm\s*khối", "cm3"),
    (r"cm\b|centimet", "cm"),
    (r"m\s*\^?\s*2|m²", "m2"),
    (r"m\s*\^?\s*3|m³", "m3"),
    (r"m\b", "m"),
)


def _normalize(text: str) -> str:
    t = str(text or "")
    t = t.replace("$", " ")
    t = re.sub(r"\\[a-zA-Z]+\s*", " ", t)
    t = re.sub(r"[{}()\[\]]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!])\s+|\n+", str(text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def _find_question_clause(text: str) -> str:
    parts = _split_sentences(text)
    if not parts:
        return str(text or "").strip()
    req_re = re.compile("|".join(_REQUEST_VERBS), flags=re.I)
    for part in reversed(parts):
        if req_re.search(part):
            return part
    for part in reversed(parts):
        if "?" in part:
            return part
    return parts[-1]


def _is_proof(text: str) -> bool:
    """Đề có mệnh đề chứng minh ở bất kỳ vế nào (đề nhiều ý a/b/c)."""
    norm = str(text or "").lower()
    return any(re.search(p, norm, flags=re.I) for p in _PROOF_PATTERNS)


def _detect_object_hint(clause: str) -> str:
    low = clause.lower()
    best_name = ""
    best_pos = 10**9
    for name, patterns in _OBJECT_HINTS:
        for pat in patterns:
            m = re.search(pat, low, flags=re.I)
            if m and m.start() < best_pos:
                best_name = name
                best_pos = m.start()
    return best_name


def _detect_unit_hint(clause: str) -> str:
    low = clause.lower()
    for pat, unit in _UNIT_HINTS:
        if re.search(pat, low, flags=re.I):
            return unit
    return ""


def _is_given_dimension(low: str, keyword_pat: str) -> bool:
    # keyword followed by '=' or a number nearby => given value, not requested target
    return bool(re.search(keyword_pat + r"\s*(?:là|bằng|=|dài|:)?\s*[-+]?\d", low, flags=re.I))


def _detect_target_relations(clause: str) -> list[str]:
    low = clause.lower()
    found: list[str] = []

    if re.search(r"tọa\s*độ|toạ\s*độ", low, flags=re.I):
        found.append("coordinate")
    if re.search(r"giao\s*điểm", low, flags=re.I):
        found.append("intersection")
    if re.search(r"tổng\s+.{0,80}?góc", low, flags=re.I):
        found.append("angle_sum")
    if re.search(r"diện\s*tích\s*xung\s*quanh", low, flags=re.I):
        found.append("lateral_area")
    elif re.search(r"diện\s*tích\s*toàn\s*phần", low, flags=re.I):
        found.append("total_area")
    elif re.search(r"diện\s*tích", low, flags=re.I):
        found.append("area")
    if re.search(r"thể\s*tích", low, flags=re.I):
        found.append("volume")
    if re.search(r"chu\s*vi", low, flags=re.I):
        found.append("perimeter")

    # length-like explicit asks
    has_length_word = bool(re.search(r"độ\s*dài|chiều\s*dài|chiều\s*rộng|đường\s*kính|bán\s*kính|chiều\s*cao|đoạn\s*thẳng|\bcạnh\b", low, flags=re.I))
    asked_radius = bool(re.search(r"(?:tính|tìm|xác\s*định|hỏi|bao\s*nhiêu).{0,40}bán\s*kính|bán\s*kính.{0,30}(?:là\s*bao\s*nhiêu|bằng\s*bao\s*nhiêu|\?|bao\s*nhiêu)", low, flags=re.I))
    asked_diameter = bool(re.search(r"(?:tính|tìm|xác\s*định|hỏi|bao\s*nhiêu).{0,40}đường\s*kính|đường\s*kính.{0,30}(?:là\s*bao\s*nhiêu|bằng\s*bao\s*nhiêu|\?|bao\s*nhiêu)", low, flags=re.I))
    asked_height = bool(re.search(r"(?:tính|tìm|xác\s*định|hỏi|bao\s*nhiêu).{0,50}chiều\s*cao|chiều\s*cao.{0,30}(?:là\s*bao\s*nhiêu|bằng\s*bao\s*nhiêu|\?|bao\s*nhiêu)", low, flags=re.I))
    named_seg_ask = bool(re.search(r"(?:tính|tìm|xác\s*định|độ\s*dài)\s+(?:đoạn\s*thẳng\s+|cạnh\s+)?[A-Z]{2,4}\b", clause))
    # avoid matching "Tính diện tích ... cạnh 4 cm" as asking for cạnh
    asked_length = bool(re.search(r"(?:tính|tìm|xác\s*định|hỏi|bao\s*nhiêu).{0,40}(?:độ\s*dài|chiều\s*dài|chiều\s*rộng|đoạn\s*thẳng|cạnh)|(?:độ\s*dài|chiều\s*dài|chiều\s*rộng|đoạn\s*thẳng|cạnh).{0,30}(?:là\s*bao\s*nhiêu|bằng\s*bao\s*nhiêu|\?|bao\s*nhiêu)", low, flags=re.I)) or named_seg_ask
    if asked_length and re.search(r"(?:tính|tìm|xác\s*định).{0,20}(?:diện\s*tích|thể\s*tích|chu\s*vi|góc|tổng)", low, flags=re.I):
        # "Tính diện tích ... cạnh 4" => asking for area, cạnh is given
        # but keep if explicit "tính độ dài cạnh..." / "tính chiều cao..."
        if not re.search(r"(?:tính|tìm|xác\s*định|bao\s*nhiêu).{0,25}(?:độ\s*dài|chiều\s*dài|chiều\s*rộng|chiều\s*cao|bán\s*kính|đường\s*kính|đoạn\s*thẳng)\b", low, flags=re.I):
            # allow named seg ask like "Tính BC"
            if not named_seg_ask:
                asked_length = False

    if named_seg_ask and not any(r in found for r in ["area", "volume", "perimeter", "angle", "angle_sum", "coordinate", "count"]):
        found.append("length")

    if has_length_word:
        if re.search(r"bán\s*kính", low, flags=re.I) and (asked_radius or not _is_given_dimension(low, r"bán\s*kính")):
            if asked_radius or (not any(r in found for r in ["area", "volume", "circumference", "perimeter"]) and not _is_given_dimension(low, r"bán\s*kính")):
                found.append("radius")
        if re.search(r"đường\s*kính", low, flags=re.I) and (asked_diameter or not _is_given_dimension(low, r"đường\s*kính")):
            if asked_diameter or (not any(r in found for r in ["area", "volume", "circumference", "perimeter"]) and not _is_given_dimension(low, r"đường\s*kính")):
                found.append("diameter")
        if re.search(r"chiều\s*cao", low, flags=re.I) and (asked_height or not _is_given_dimension(low, r"chiều\s*cao")):
            if asked_height or not _is_given_dimension(low, r"chiều\s*cao"):
                found.append("height")
        if re.search(r"độ\s*dài|đoạn\s*thẳng|\bcạnh\b|chiều\s*dài|chiều\s*rộng", low, flags=re.I):
            if asked_length:
                found.append("length")
            elif not _is_given_dimension(low, r"(?:độ\s*dài|đoạn\s*thẳng|cạnh|chiều\s*dài|chiều\s*rộng)") and not any(r in found for r in ["area", "volume", "perimeter", "lateral_area", "total_area", "circumference"]):
                found.append("length")

    # angle (not sum)
    if "angle_sum" not in found and re.search(r"\bgóc\b|số\s*đo", low, flags=re.I):
        if re.search(r"tính\s+(?:số\s*đo\s*)?(?:mỗi\s+)?góc|tìm\s+(?:số\s*đo\s*)?(?:mỗi\s+)?góc|góc\s*[A-Z]{1,3}\s*(?:bằng|là|\?)|số\s*đo\s*góc|độ\s*lớn\s*góc|\bbao\s*nhiêu\s*độ\b|mỗi\s+góc", low, flags=re.I):
            found.append("angle")

    if re.search(r"khoảng\s*cách", low, flags=re.I):
        found.append("distance")
    if re.search(r"bao\s*nhiêu\s*(?:cạnh|đỉnh|mặt|đường\s*chéo)|số\s*(?:cạnh|đỉnh|mặt|đường\s*chéo)", low, flags=re.I):
        found.append("count")

    # Deduplicate
    out: list[str] = []
    for item in found:
        if item not in out:
            out.append(item)

    # Merge coordinate/intersection (same intent)
    if "coordinate" in out and "intersection" in out:
        out = [r for r in out if r != "intersection"]
    if "coordinate" in out and "midpoint" in out:
        out = [r for r in out if r != "midpoint"]

    # If a primary target is clearly asked, drop length-like dimensions that are only givens.
    primary = {"area", "volume", "lateral_area", "total_area", "perimeter", "circumference", "angle_sum", "angle", "coordinate", "intersection", "midpoint", "distance", "count"}
    if any(r in primary for r in out):
        cleaned: list[str] = []
        for r in out:
            if r in {"length", "radius", "diameter", "height"}:
                if r == "radius" and asked_radius:
                    cleaned.append(r)
                elif r == "diameter" and asked_diameter:
                    cleaned.append(r)
                elif r == "height" and asked_height:
                    cleaned.append(r)
                elif r == "length" and asked_length:
                    cleaned.append(r)
                # else: given dimension, drop
            else:
                cleaned.append(r)
        out = cleaned or out

    # If area/volume is asked and also radius/height appears only as given, prefer area/volume.
    if ("area" in out or "volume" in out) and not (asked_radius or asked_diameter or asked_height or asked_length):
        out = [r for r in out if r not in {"radius", "diameter", "height", "length"}] or out

    return out


_SEGMENT_REQUEST_RE = re.compile(
    r"(?:độ\s+dài|đoạn\s+thẳng|đường\s+cao|cạnh\s+huyền|trung\s+tuyến|"
    r"trung\s+trực|dây\s+cung|tiếp\s+tuyến|đường\s+kính|bán\s+kính)\s+([A-Z]{2})\b"
)
_REQUEST_VERB_RE = re.compile(r"\b(?:tính|tìm|xác\s*định|hỏi)\b", re.IGNORECASE)


def _requested_segments(text: str) -> list[str]:
    """Các đoạn thẳng được hỏi trong mọi vế (BC, AH, BH...), giữ thứ tự."""
    segments: list[str] = []
    for sentence in _split_sentences(text):
        if not _REQUEST_VERB_RE.search(sentence):
            continue
        for match in _SEGMENT_REQUEST_RE.finditer(sentence):
            segment = match.group(1)
            if segment not in segments:
                segments.append(segment)
        for match in re.finditer(r"(?:và|,)\s*([A-Z]{2})\b", sentence):
            segment = match.group(1)
            if segment not in segments:
                segments.append(segment)
    return segments


def _extract_target_objects(clause: str, relation: str) -> tuple[list[str], list[str]]:
    norm = clause
    objects: list[str] = []
    points: list[str] = []

    if relation in {"length", "distance"}:
        m = re.search(r"(?:độ\s*dài|đoạn\s*thẳng|cạnh|tính|tìm)\s+(?:của\s+)?([A-Z]{2})\b", norm)
        if m:
            seg = m.group(1)
            objects = [seg[0], seg[1]]
        m2 = re.search(r"\b([A-Z]{2})\s*(?:bằng|là|\?)", norm)
        if m2 and not objects:
            seg = m2.group(1)
            objects = [seg[0], seg[1]]
    if relation == "angle":
        m = re.search(r"góc\s+([A-Z]{1,3})\b", norm)
        if m:
            points = list(m.group(1))
    if relation == "coordinate":
        m = re.search(r"tọa\s*độ\s*(?:điểm\s*)?([A-Z])\b", norm, flags=re.I)
        if m:
            points = [m.group(1).upper()]
        # also "giao điểm ..." without point name
    return objects, points


def extract_target(problem_text: str) -> TargetExtraction:
    original = str(problem_text or "").strip()
    clause = _find_question_clause(original)
    low_clause = clause.lower()

    if _is_proof(original):
        return TargetExtraction(
            requested_targets=[],
            question_clause=clause,
            target_confidence=0.95,
            solver_eligible=False,
            solver_ineligibility_reason="Bài toán yêu cầu chứng minh, không phải tính toán trực tiếp.",
            is_proof=True,
        )

    relations = _detect_target_relations(clause)
    object_hint = _detect_object_hint(clause)
    unit_hint = _detect_unit_hint(clause)

    # If a specific requested dimension exists, drop broad area/volume as asked-target when conflicting.
    specific_dims = {"height", "radius", "diameter", "coordinate", "angle", "angle_sum", "count", "intersection", "midpoint", "length", "distance"}
    asked_dim = any(r in specific_dims for r in relations)
    # Determine if the request verb is asking for the broad quantity (area/volume/perimeter/...)
    asked_broad = bool(re.search(r"(?:tính|tìm|xác\s*định|hỏi|bao\s*nhiêu).{0,30}(?:diện\s*tích|thể\s*tích|chu\s*vi|tổng\s+(?:số\s*đo\s+)?(?:các\s+)?góc)", low_clause, flags=re.I))
    if asked_dim and not asked_broad:
        dim_only = [r for r in relations if r in specific_dims]
        if dim_only:
            relations = dim_only
    elif asked_broad and asked_dim:
        # Broad quantity is asked; keep broad and drop dims that are only givens.
        broad = {"area", "volume", "lateral_area", "total_area", "perimeter", "circumference", "angle_sum"}
        relations = [r for r in relations if r in broad or r in {"angle", "coordinate", "intersection", "midpoint", "distance", "count"}] or relations

    # Deduplicate while preserving order
    deduped: list[str] = []
    for item in relations:
        if item not in deduped:
            deduped.append(item)
    relations = deduped

    targets: list[GeometryTarget] = []
    for rel in relations:
        objs, pts = _extract_target_objects(clause, rel)
        targets.append(GeometryTarget(relation=rel, objects=objs, points=pts, unit=unit_hint))

    # Đề nhiều vế: gom đủ các đoạn thẳng được hỏi (BC, AH, BH...), không chỉ một.
    requested_segments = _requested_segments(original)
    if requested_segments:
        targets = [t for t in targets if t.relation != "length"]
        for segment in requested_segments:
            targets.append(
                GeometryTarget(
                    relation="length",
                    objects=[segment[0], segment[1]],
                    unit=unit_hint,
                )
            )

    is_multi = len(targets) > 1
    confidence = 0.0
    reason = ""
    eligible = False

    if not targets:
        confidence = 0.2
        reason = "Không xác định được đại lượng cần tìm từ mệnh đề hỏi."
        eligible = False
    else:
        has_request_verb = bool(re.search("|".join(_REQUEST_VERBS), low_clause, flags=re.I))
        confidence = 0.85 if has_request_verb else 0.65
        if object_hint in {"shaded_region", "inscribed_triangle"} and any(t.relation == "area" for t in targets):
            confidence = min(confidence, 0.75)
            reason = "Mục tiêu diện tích thuộc vùng/hình ghép phức tạp; cần kiểm tra điều kiện solver."
            eligible = True
        elif is_multi:
            confidence = min(confidence, 0.7)
            reason = "Câu hỏi có nhiều mục tiêu; solver chỉ nên chạy khi hỗ trợ đầy đủ."
            eligible = True
        else:
            eligible = True

    if not targets and re.search(r"\?|bao\s*nhiêu|tính|tìm|xác\s*định", low_clause, flags=re.I):
        reason = "Mệnh đề hỏi không cho phép xác định rõ loại đại lượng hình học."

    return TargetExtraction(
        requested_targets=targets,
        question_clause=clause,
        target_object_hint=object_hint,
        target_confidence=confidence,
        solver_eligible=eligible,
        solver_ineligibility_reason=reason,
        is_proof=False,
        is_multi_target=is_multi,
    )
