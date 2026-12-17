"""Template hình vẽ tất định cho các cấu hình hình học quen thuộc.

Mỗi hàm trả về spec đúng schema của ``geometry.py`` (points/segments/circles/
marks/constraints) hoặc ``None`` nếu đề bài không khớp cấu hình nào. Nhờ vậy
hình được dựng từ công thức thay vì phụ thuộc hoàn toàn vào LLM.
"""

from __future__ import annotations

import math
import re

import sympy as sp

from ai_engine.steps.normalize import normalize_text, parse_equation

_TANGENT_PAIR_RE = re.compile(
    r"tiếp\s+tuyến\s+([A-Z]{2})\s*(?:[,;]|và)\s*([A-Z]{2})"
)
_OA_OVER_R_RE = re.compile(r"OA\s*=\s*(\d+(?:[.,]\d+)?)\s*R\b", re.IGNORECASE)
_POINT_RE = re.compile(
    r"\b([A-Z])\s*\(\s*(-?\d+(?:[.,]\d+)?)\s*[;,,]\s*(-?\d+(?:[.,]\d+)?)\s*\)"
)

# Bán kính hiển thị cố định để hình dễ nhìn; mọi tỉ lệ vẫn giữ đúng.
_DISPLAY_RADIUS = 2.0

_LATEX_WRAPPERS_RE = re.compile(r"\$|\\\(|\\\)|\\\[|\\\]")


def _plain(text: str) -> str:
    """Bỏ ký hiệu bao LaTeX (``$...$``) để nhận dạng đề dán từ editor."""
    return _LATEX_WRAPPERS_RE.sub(" ", str(text or ""))


def build_spec_from_question(question: str) -> dict | None:
    """Trả spec hình tất định cho đề bài, hoặc ``None`` để rơi về LLM."""
    text = _plain(question)
    return (
        _external_tangents_spec(text)
        or _circle_diameter_tangent_spec(text)
        or _circle_equation_spec(text)
        or _right_triangle_altitude_spec(text)
    )


def _external_tangents_spec(text: str) -> dict | None:
    lowered = text.lower()
    if "đường tròn" not in lowered and "hình tròn" not in lowered:
        return None
    pair = _TANGENT_PAIR_RE.search(text)
    ratio = _OA_OVER_R_RE.search(text)
    if pair is None or ratio is None:
        return None
    first, second = pair.group(1), pair.group(2)
    if first[0] != second[0]:
        return None
    vertex = first[0]
    touch_first, touch_second = first[1], second[1]
    k = float(ratio.group(1).replace(",", "."))
    if k <= 1:
        return None
    if "BD" not in text and "DC" not in text:
        return None

    radius = _DISPLAY_RADIUS
    oa = k * radius
    bx = radius / k
    by = radius * math.sqrt(1 - 1 / (k * k))
    diameter_point = "D"

    points = {
        "O": [0.0, 0.0],
        vertex: [oa, 0.0],
        touch_first: [bx, by],
        touch_second: [bx, -by],
        "H": [bx, 0.0],
        diameter_point: [-bx, -by],
    }

    return {
        "title": f"Đường tròn (O; R), hai tiếp tuyến từ {vertex}, O{vertex} = {k:g}R",
        "points": points,
        "circles": [{"center": "O", "radius": radius}],
        "segments": [
            [vertex, touch_first],
            [vertex, touch_second],
            [touch_first, touch_second],
            [touch_first, diameter_point],
            [diameter_point, touch_second],
            [vertex, "O"],
            {"points": ["O", touch_first], "style": "dashed"},
            {"points": ["O", touch_second], "style": "dashed"},
        ],
        "marks": [
            {"type": "right_angle", "vertex": touch_first, "rays": [f"{touch_first}{vertex}", f"{touch_first}O"]},
            {"type": "right_angle", "vertex": touch_second, "rays": [f"{touch_second}{vertex}", f"{touch_second}O"]},
            {"type": "right_angle", "vertex": "H", "rays": [f"H{vertex}", f"H{touch_first}"]},
            {"type": "equal_ticks", "segment": [vertex, touch_first], "count": 1},
            {"type": "equal_ticks", "segment": [vertex, touch_second], "count": 1},
        ],
        "constraints": [
            {"type": "on_circle", "point": touch_first, "center": "O", "radius": radius},
            {"type": "on_circle", "point": touch_second, "center": "O", "radius": radius},
            {"type": "on_circle", "point": diameter_point, "center": "O", "radius": radius},
            {"type": "tangent", "center": "O", "line": [vertex, touch_first], "radius": radius},
            {"type": "tangent", "center": "O", "line": [vertex, touch_second], "radius": radius},
            {"type": "point_on_line", "point": "H", "line": ["O", vertex]},
            {"type": "point_on_line", "point": "H", "line": [touch_first, touch_second]},
            {"type": "distance", "a": "O", "b": vertex, "value": oa},
            {"type": "perpendicular", "segments": [["O", vertex], [touch_first, touch_second]]},
            {"type": "equal_length", "segments": [[vertex, touch_first], [vertex, touch_second]]},
        ],
    }


def _circle_diameter_tangent_spec(text: str) -> dict | None:
    """Đường kính AB, C trên (O) với AC = R, tiếp tuyến tại A cắt tia BC tại D.

    Dùng hình mẫu chuẩn R = 2: A=(0;0), B=(4;0), C=(1;√3), D=(0; 4√3/3).
    """
    lowered = text.lower()
    if "đường tròn" not in lowered and "hình tròn" not in lowered:
        return None
    if "đường kính" not in lowered:
        return None

    endpoints = None
    for pattern in (
        r"đường\s+kính\s+(?:là\s+)?([A-Z])([A-Z])\b",
        r"\b([A-Z])([A-Z])\s+(?:là\s+)?đường\s+kính\b",
    ):
        match = re.search(pattern, text)
        if match and match.group(1) != match.group(2):
            endpoints = (match.group(1), match.group(2))
            break
    if endpoints is None:
        return None
    p, q = endpoints

    c_match = re.search(
        r"điểm\s+([A-Z])\s+(?:nằm\s+)?(?:trên|thuộc)\s+(?:đường\s+tròn|hình\s+tròn)",
        text,
    ) or re.search(
        r"\b([A-Z])\s+(?:nằm\s+trên|thuộc)\s+(?:đường\s+tròn|hình\s+tròn)",
        text,
    )
    if c_match is None:
        return None
    c = c_match.group(1)
    if c in {p, q, "O"}:
        return None

    a = b = None
    for candidate, other in ((p, q), (q, p)):
        if re.search(
            rf"\b(?:{candidate}{c}|{c}{candidate})\s*=\s*R\b",
            text,
            flags=re.IGNORECASE,
        ):
            a, b = candidate, other
            break
    if a is None or b is None:
        return None

    if "tiếp tuyến" not in lowered:
        return None
    tangent_name = None
    tangent_match = re.search(rf"tiếp\s+tuyến\s+({a}[a-z]?)\b", text)
    if tangent_match:
        tangent_name = tangent_match.group(1)
    tangent_at_a = (
        re.search(rf"tiếp\s+tuyến[^.;]*?(?:tại\s+{a}\b)", text, flags=re.IGNORECASE)
        is not None
    )
    if not tangent_at_a and tangent_name is None:
        return None

    d = None
    d_match = re.search(
        r"(?:Gọi\s+)?([A-Z])\s+là\s+giao\s+điểm\s+của\s+"
        r"(?:tia\s+)?([A-Z]{2})\s+với\s+(?:tia\s+)?([A-Z][a-z]?)\b",
        text,
    )
    if d_match:
        candidate = d_match.group(1)
        line = d_match.group(2)
        ray = d_match.group(3)
        if set(line) == {b, c} and ray[0] == a:
            d = candidate
            tangent_name = tangent_name or ray
    if d is None:
        d_match = re.search(
            r"\b([A-Z])\s*=\s*(?:([A-Z]{2})\s*∩\s*([A-Z][a-z]?)"
            r"|([A-Z][a-z]?)\s*∩\s*([A-Z]{2}))\b",
            text,
        )
        if d_match:
            candidate = d_match.group(1)
            line = d_match.group(2) or d_match.group(5) or ""
            ray = d_match.group(3) or d_match.group(4) or ""
            if set(line) == {b, c} and ray and ray[0] == a:
                d = candidate
                tangent_name = tangent_name or ray
    if d in {None, a, b, c, "O"}:
        return None

    radius = _DISPLAY_RADIUS
    side = math.sqrt(3.0)
    points = {
        "O": [radius, 0.0],
        a: [0.0, 0.0],
        b: [2.0 * radius, 0.0],
        c: [radius / 2.0, radius * side / 2.0],
        d: [0.0, 2.0 * side * radius / 3.0],
    }
    ray_label = tangent_name or f"{a}x"
    return {
        "title": (
            f"Đường tròn (O; R) đường kính {a}{b}, {c} trên đường tròn, "
            f"tiếp tuyến {ray_label} tại {a} cắt tia {b}{c} tại {d}"
        ),
        "points": points,
        "circles": [{"center": "O", "radius": radius}],
        "segments": [
            [a, b],
            [a, c],
            [b, d],
            [a, d],
            {"points": ["O", c], "style": "dashed"},
        ],
        "marks": [
            {
                "type": "right_angle",
                "vertex": c,
                "rays": [f"{c}{a}", f"{c}{b}"],
            },
            {
                "type": "right_angle",
                "vertex": a,
                "rays": [f"{a}{b}", f"{a}{d}"],
            },
            {
                "type": "equal_ticks",
                "segment": [a, c],
                "count": 1,
            },
            {
                "type": "angle_arc",
                "vertex": b,
                "rays": [f"{b}{a}", f"{b}{d}"],
            },
        ],
        "constraints": [
            {"type": "on_circle", "point": a, "center": "O", "radius": radius},
            {"type": "on_circle", "point": b, "center": "O", "radius": radius},
            {"type": "on_circle", "point": c, "center": "O", "radius": radius},
            {"type": "midpoint", "point": "O", "of": [a, b]},
            {"type": "distance", "a": a, "b": c, "value": radius},
            {"type": "point_on_line", "point": d, "line": [b, c]},
            {"type": "perpendicular", "segments": [[a, b], [a, d]]},
            {"type": "perpendicular", "segments": [[c, a], [c, b]]},
            {"type": "tangent", "center": "O", "line": [a, d], "radius": radius},
        ],
    }


def _circle_equation_spec(text: str) -> dict | None:
    normalized = normalize_text(text)
    equation = None
    for sentence in re.split(r"(?<=[.!?])\s+", normalized):
        compact = sentence.replace(" ", "")
        if "x^2" not in compact or "y^2" not in compact:
            continue
        match = re.search(r"(x\s*\^\s*2.*?=\s*[^.;]*\d(?:[.,]\d+)?)", sentence)
        if match is None:
            continue
        candidate = parse_equation(match.group(1))
        if candidate is None:
            continue
        lhs, rhs = candidate
        if lhs.has(sp.Symbol("x", real=True)) and lhs.has(sp.Symbol("y", real=True)):
            equation = (lhs, rhs)
            break
    if equation is None:
        return None

    x, y = sp.symbols("x y", real=True)
    lhs, rhs = equation
    expression = sp.expand(lhs - rhs)
    try:
        poly = sp.Poly(expression, x, y)
    except sp.PolynomialError:
        return None
    if poly.total_degree() != 2:
        return None
    a2 = poly.coeff_monomial(x**2)
    b2 = poly.coeff_monomial(y**2)
    if a2 == 0 or sp.simplify(a2 - b2) != 0 or poly.coeff_monomial(x * y) != 0:
        return None
    expression = sp.expand(expression / a2)
    poly = sp.Poly(expression, x, y)
    d = poly.coeff_monomial(x)
    e = poly.coeff_monomial(y)
    f = poly.coeff_monomial(1)
    center_x = float(sp.simplify(-d / 2))
    center_y = float(sp.simplify(-e / 2))
    radius_sq = sp.simplify((-d / 2) ** 2 + (-e / 2) ** 2 - f)
    if radius_sq <= 0:
        return None
    radius = float(sp.sqrt(radius_sq))

    points = {"I": [center_x, center_y]}
    segments: list = []
    lines: list = []
    marks: list = []
    constraints: list = []

    point_match = _POINT_RE.search(normalized)
    if point_match and "tiếp tuyến" in normalized.lower():
        mx = float(point_match.group(2).replace(",", "."))
        my = float(point_match.group(3).replace(",", "."))
        if abs(math.dist((center_x, center_y), (mx, my)) - radius) < 1e-6:
            points["M"] = [mx, my]
            dx = mx - center_x
            dy = my - center_y
            norm = math.hypot(dx, dy) or 1.0
            ux, uy = dx / norm, dy / norm
            # Hai điểm trên tiếp tuyến, cách M một khoảng để vẽ đường.
            points["P"] = [mx - uy * radius, my + ux * radius]
            points["Q"] = [mx + uy * radius, my - ux * radius]
            segments.append(["I", "M"])
            lines.append({"points": ["P", "Q"], "style": "dashed"})
            marks.append({"type": "right_angle", "vertex": "M", "rays": ["MI", "MQ"]})
            constraints.extend(
                [
                    {"type": "distance", "a": "I", "b": "M", "value": radius},
                    {"type": "on_circle", "point": "M", "center": "I", "radius": radius},
                    {"type": "perpendicular", "segments": [["I", "M"], ["P", "Q"]]},
                ]
            )

    return {
        "title": "Đường tròn và tiếp tuyến",
        "points": points,
        "circles": [{"center": "I", "radius": radius}],
        "segments": segments,
        "lines": lines,
        "marks": marks,
        "constraints": constraints,
    }


def _right_triangle_altitude_spec(text: str) -> dict | None:
    lowered = text.lower()
    if "tam giác" not in lowered or "vuông" not in lowered or "đường cao" not in lowered:
        return None
    triangle = re.search(r"tam\s+giác\s+([A-Z]{3})\b", text)
    right = re.search(r"vuông\s+tại\s+([A-Z])", text)
    altitude = re.search(r"đường\s+cao\s+([A-Z])([A-Z])", text)
    if triangle is None or right is None or altitude is None:
        return None
    vertices = triangle.group(1)
    right_vertex = right.group(1)
    altitude_from, foot = altitude.group(1), altitude.group(2)
    if right_vertex not in vertices or altitude_from != right_vertex:
        return None

    sides: dict[str, float] = {}
    for match in re.finditer(r"\b([A-Z]{2})\s*=\s*(\d+(?:[.,]\d+)?)", text):
        sides.setdefault(match.group(1), float(match.group(2).replace(",", ".")))
    others = [vertex for vertex in vertices if vertex != right_vertex]
    legs: list[tuple[str, float]] = []
    for other in others:
        for name in (f"{right_vertex}{other}", f"{other}{right_vertex}"):
            if name in sides:
                legs.append((name, sides[name]))
                break
        else:
            return None

    first, second = legs[0][1], legs[1][1]
    square_sum = first * first + second * second
    # Chân đường cao là hình chiếu của đỉnh góc vuông lên cạnh huyền.
    foot_x = first * second * second / square_sum
    foot_y = first * first * second / square_sum
    points = {
        right_vertex: [0.0, 0.0],
        others[0]: [first, 0.0],
        others[1]: [0.0, second],
        foot: [foot_x, foot_y],
    }
    return {
        "title": (
            f"Tam giác {vertices} vuông tại {right_vertex}, "
            f"đường cao {altitude_from}{foot}"
        ),
        "points": points,
        "segments": [
            [right_vertex, others[0]],
            [right_vertex, others[1]],
            [others[0], others[1]],
            [right_vertex, foot],
        ],
        "marks": [
            {
                "type": "right_angle",
                "vertex": right_vertex,
                "rays": [f"{right_vertex}{others[0]}", f"{right_vertex}{others[1]}"],
            },
            {
                "type": "right_angle",
                "vertex": foot,
                "rays": [f"{foot}{right_vertex}", f"{foot}{others[0]}"],
            },
        ],
        "constraints": [
            {"type": "point_on_line", "point": foot, "line": [others[0], others[1]]},
            {
                "type": "perpendicular",
                "segments": [[right_vertex, foot], [others[0], others[1]]],
            },
            {"type": "distance", "a": right_vertex, "b": others[0], "value": first},
            {"type": "distance", "a": right_vertex, "b": others[1], "value": second},
        ],
    }


__all__ = ["build_spec_from_question"]
