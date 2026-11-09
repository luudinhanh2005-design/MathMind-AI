"""Tính giá trị kỳ vọng cho một số bài hình học phẳng 2D đủ dữ kiện.

Mục tiêu **không** phải giải mọi bài hình học. Module chỉ nhận những dạng có
công thức rõ ràng và dữ kiện số viết tường minh:

- diện tích / chu vi hình tròn từ bán kính, đường kính hoặc hai đầu đường kính;
- diện tích / chu vi hình chữ nhật từ chiều dài, chiều rộng;
- diện tích / chu vi hình vuông từ cạnh;
- diện tích tam giác từ đáy và chiều cao, hoặc từ ba cạnh (Heron);
- chu vi tam giác từ ba cạnh;
- độ dài đoạn thẳng giữa hai điểm có toạ độ;
- cạnh huyền tam giác vuông từ hai cạnh góc vuông;
- tổng các góc trong của đa giác.

Nguyên tắc an toàn: nếu không chắc chắn (thiếu dữ kiện, đề mơ hồ, có hình vẽ
không cho số), trả ``None`` để verifier giữ trạng thái ``unverified``. Module
này **không bao giờ** kết luận đáp án sai.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import sympy

_NUM = r"[-+]?\d+(?:[.,]\d+)?"
# Nhãn đo phải đứng ngay trước con số ("bán kính 5", "chiều dài là 5"). Cách
# viết lỏng hơn dễ bắt nhầm số của đại lượng khác.
_MEASURE_TAIL = r"\s*(?:là|bằng|=|:)?\s*\$?\s*"

_SHAPE_TERMS = (
    "tam giác",
    "hình tròn",
    "đường tròn",
    "vòng tròn",
    "hình chữ nhật",
    "hình vuông",
    "tứ giác",
    "ngũ giác",
    "lục giác",
    "thất giác",
    "bát giác",
    "cửu giác",
    "thập giác",
    "đa giác",
    "điểm",
    "toạ độ",
    "tọa độ",
    "độ dài",
    "khoảng cách",
    "đoạn thẳng",
)

_POLYGONS = {
    "tam giác": 3,
    "tứ giác": 4,
    "ngũ giác": 5,
    "lục giác": 6,
    "thất giác": 7,
    "bát giác": 8,
    "cửu giác": 9,
    "thập giác": 10,
}

_NON_CIRCLE_SHAPES = (
    "tam giác",
    "tứ giác",
    "hình vuông",
    "hình chữ nhật",
    "hình thang",
    "hình thoi",
    "hình bình hành",
)


@dataclass
class ExpectedValue:
    kind: str
    value: object
    detail: str


def supports(question: str) -> bool:
    """Câu hỏi có thuộc nhóm hình học mà module có thể xét không."""
    text = str(question or "").lower()
    return any(term in text for term in _SHAPE_TERMS)


def _number(raw: str):
    return sympy.Rational(str(raw).strip().replace(",", "."))


def _measure(text: str, labels: tuple[str, ...]):
    """Đọc số ngay sau một nhãn đo; ``text`` phải đã lower-case."""
    for label in labels:
        match = re.search(rf"{label}{_MEASURE_TAIL}({_NUM})", text)
        if match is not None:
            return _number(match.group(1))
    return None


def _asks_quantity(text: str, quantity: str, shapes: tuple[str, ...]) -> bool:
    """Đại lượng được hỏi có gắn với đúng hình đang xét không."""
    for shape in shapes:
        if re.search(rf"{quantity}\s+(?:của\s+)?(?:một\s+)?{shape}", text):
            return True
        if re.search(rf"{shape}[^.]{{0,25}}{quantity}", text):
            return True
    return False


def _extract_points(text: str) -> dict[str, tuple]:
    """Đọc toạ độ ``A(1,2)`` / ``A = (1, 2)``; giữ nguyên chữ hoa."""
    points: dict[str, tuple] = {}
    pattern = re.compile(
        rf"\b([A-Z])\s*(?:=)?\s*\(\s*({_NUM})\s*[,;]\s*({_NUM})\s*\)"
    )
    for match in pattern.finditer(text):
        points[match.group(1)] = (
            _number(match.group(2)),
            _number(match.group(3)),
        )
    return points


def _distance(first: tuple, second: tuple):
    return sympy.sqrt((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2)


def _asked_segment(text: str) -> tuple[str, str] | None:
    """Đoạn thẳng được hỏi, ví dụ "độ dài AB" hoặc "tính BC"."""
    cleaned = re.sub(
        r"\\overline\s*\{\s*([A-Z])\s*([A-Z])\s*\}", r"\1\2", text
    )
    patterns = (
        r"(?i:độ dài|khoảng cách|đoạn thẳng|đoạn)\s*(?i:của\s*)?"
        r"(?i:giữa\s+)?(?i:hai\s+điểm\s+)?\b([A-Z])([A-Z])\b",
        r"(?i:độ dài|khoảng cách)\s+(?i:giữa\s+)?\b([A-Z])\b\s+"
        r"(?i:và|với)\s+\b([A-Z])\b",
        r"(?i:tính|tìm)\s+(?i:độ dài\s+)?(?i:cạnh\s+)?\b([A-Z])([A-Z])\b",
    )
    for pattern in patterns:
        match = re.search(pattern, cleaned)
        if match is not None:
            return match.group(1), match.group(2)
    return None


def _circle_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    shapes = ("hình tròn", "đường tròn", "vòng tròn")
    if not any(shape in low for shape in shapes):
        return None
    asks_area = _asks_quantity(low, "diện tích", shapes)
    asks_perimeter = _asks_quantity(low, "chu vi", shapes) or _asks_quantity(
        low, "độ dài đường tròn", shapes
    )
    if asks_area == asks_perimeter:
        return None
    # Nếu đề còn hỏi diện tích một hình khác (tam giác, tứ giác...) thì bỏ qua
    # để không nhầm đại lượng.
    if asks_area and any(shape in low for shape in _NON_CIRCLE_SHAPES):
        if not re.search(
            r"diện tích\s+(?:của\s+)?(?:một\s+)?(?:hình|đường|vòng)\s*tròn",
            low,
        ):
            return None

    radius = _measure(low, ("bán kính",))
    if radius is None:
        diameter = _measure(low, ("đường kính",))
        if diameter is not None:
            radius = diameter / 2
    if radius is None:
        points = _extract_points(text)
        if len(points) == 2 and "đường kính" in low and (
            "điểm cuối" in low or "đầu mút" in low or "hai đầu" in low
        ):
            first, second = list(points.values())
            radius = _distance(first, second) / 2
    if radius is None or radius <= 0:
        return None

    if asks_area:
        area = sympy.pi * radius**2
        return ExpectedValue(
            "circle_area",
            area,
            f"Hình tròn bán kính {sympy.sstr(radius)} có diện tích "
            f"{sympy.sstr(area)}.",
        )
    perimeter = 2 * sympy.pi * radius
    return ExpectedValue(
        "circle_perimeter",
        perimeter,
        f"Hình tròn bán kính {sympy.sstr(radius)} có chu vi "
        f"{sympy.sstr(perimeter)}.",
    )


def _rectangle_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    if "hình chữ nhật" not in low:
        return None
    asks_area = _asks_quantity(low, "diện tích", ("hình chữ nhật",))
    asks_perimeter = _asks_quantity(low, "chu vi", ("hình chữ nhật",))
    if asks_area == asks_perimeter:
        return None
    length = _measure(low, ("chiều dài",))
    width = _measure(low, ("chiều rộng",))
    if length is None or width is None or length <= 0 or width <= 0:
        return None
    if asks_area:
        area = length * width
        return ExpectedValue(
            "rectangle_area",
            area,
            f"Hình chữ nhật {sympy.sstr(length)} × {sympy.sstr(width)} có diện tích "
            f"{sympy.sstr(area)}.",
        )
    perimeter = 2 * (length + width)
    return ExpectedValue(
        "rectangle_perimeter",
        perimeter,
        f"Hình chữ nhật {sympy.sstr(length)} × {sympy.sstr(width)} có chu vi "
        f"{sympy.sstr(perimeter)}.",
    )


def _square_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    if "hình vuông" not in low:
        return None
    asks_area = _asks_quantity(low, "diện tích", ("hình vuông",))
    asks_perimeter = _asks_quantity(low, "chu vi", ("hình vuông",))
    if asks_area == asks_perimeter:
        return None
    side = _measure(low, ("cạnh",))
    if side is None or side <= 0:
        return None
    if asks_area:
        area = side**2
        return ExpectedValue(
            "square_area",
            area,
            f"Hình vuông cạnh {sympy.sstr(side)} có diện tích {sympy.sstr(area)}.",
        )
    perimeter = 4 * side
    return ExpectedValue(
        "square_perimeter",
        perimeter,
        f"Hình vuông cạnh {sympy.sstr(side)} có chu vi {sympy.sstr(perimeter)}.",
    )


def _triangle_sides(text: str):
    """Ba cạnh viết liền danh sách, ví dụ "các cạnh 7, 24 và 25"."""
    if "tam giác" not in text:
        return None
    pattern = re.compile(
        rf"(?:các\s+)?(?:cạnh|phía)\b[^.]*?"
        rf"({_NUM})\s*[,;]?\s*(?:và\s+)?({_NUM})\s*[,;]?\s*(?:và\s+)?({_NUM})"
    )
    match = pattern.search(text)
    if match is None:
        return None
    sides = [_number(match.group(index)) for index in (1, 2, 3)]
    if any(side <= 0 for side in sides):
        return None
    first, second, third = sides
    if first + second <= third or first + third <= second or second + third <= first:
        return None
    return sides


def _triangle_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    if "tam giác" not in low:
        return None
    asks_area = _asks_quantity(low, "diện tích", ("tam giác",))
    asks_perimeter = _asks_quantity(low, "chu vi", ("tam giác",))
    if asks_area == asks_perimeter:
        return None

    if asks_area:
        base = _measure(low, ("đáy", "cạnh đáy"))
        height = _measure(low, ("chiều cao", "đường cao"))
        if base is not None and height is not None and base > 0 and height > 0:
            area = base * height / 2
            return ExpectedValue(
                "triangle_area_base_height",
                area,
                f"Tam giác đáy {sympy.sstr(base)}, chiều cao {sympy.sstr(height)} "
                f"có diện tích {sympy.sstr(area)}.",
            )

    sides = _triangle_sides(low)
    if sides is None:
        return None
    first, second, third = sides
    if asks_perimeter:
        return ExpectedValue(
            "triangle_perimeter",
            first + second + third,
            f"Tam giác có ba cạnh {sympy.sstr(first)}, {sympy.sstr(second)}, "
            f"{sympy.sstr(third)} có chu vi {sympy.sstr(first + second + third)}.",
        )
    semi = (first + second + third) / 2
    area = sympy.simplify(
        sympy.sqrt(semi * (semi - first) * (semi - second) * (semi - third))
    )
    return ExpectedValue(
        "triangle_area_heron",
        area,
        f"Tam giác có ba cạnh {sympy.sstr(first)}, {sympy.sstr(second)}, "
        f"{sympy.sstr(third)} có diện tích {sympy.sstr(area)}.",
    )


def _coordinate_distance_expected(text: str) -> ExpectedValue | None:
    points = _extract_points(text)
    if len(points) < 2:
        return None
    asked = _asked_segment(text)
    if asked is None:
        return None
    first, second = asked
    if first not in points or second not in points:
        return None
    distance = sympy.simplify(_distance(points[first], points[second]))
    return ExpectedValue(
        "segment_length",
        distance,
        f"Độ dài {first}{second} = {sympy.sstr(distance)} từ toạ độ đã cho.",
    )


def _right_triangle_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    if "tam giác" not in low or "vuông" not in low:
        return None
    vertex_match = re.search(r"(?i:vuông)\s+(?i:tại|ở)\s+([A-Z])", text)
    if vertex_match is None:
        return None
    vertex = vertex_match.group(1)
    lengths: dict[frozenset[str], object] = {}
    for match in re.finditer(
        rf"\b([A-Z])([A-Z])\s*=\s*\$?\s*({_NUM})", text
    ):
        segment = frozenset((match.group(1), match.group(2)))
        lengths[segment] = _number(match.group(3))
    legs = [
        (segment, value)
        for segment, value in lengths.items()
        if vertex in segment and value > 0
    ]
    if len(legs) != 2:
        return None
    endpoints: set[str] = set()
    for segment, _ in legs:
        endpoints |= set(segment)
    endpoints.discard(vertex)
    if len(endpoints) != 2:
        return None
    hypotenuse = frozenset(endpoints)
    asked = _asked_segment(text)
    if asked is not None:
        if frozenset(asked) != hypotenuse:
            return None
    elif "cạnh huyền" not in low:
        return None
    value = sympy.simplify(sympy.sqrt(sum(leg[1] ** 2 for leg in legs)))
    return ExpectedValue(
        "hypotenuse",
        value,
        f"Tam giác vuông tại {vertex} có cạnh huyền {sympy.sstr(value)}.",
    )


_ANGLE_VALUE = r"(\d+(?:[.,]\d+)?)\s*(?:\^\s*\\?circ|°|độ)"


def _triangle_angle_expected(text: str) -> ExpectedValue | None:
    """Góc thứ ba của tam giác khi biết hai góc (chỉ nhận góc một chữ cái)."""
    low = text.lower()
    if "tam giác" not in low or "góc ngoài" in low:
        return None
    given: dict[str, object] = {}
    pattern = re.compile(
        rf"(?i:góc)\s*([A-Z])\s*(?:=|bằng|là)\s*{_ANGLE_VALUE}"
    )
    for match in pattern.finditer(text):
        given[match.group(1)] = _number(match.group(2))
    if len(given) != 2:
        return None
    asked = re.search(
        r"(?i:tính|tìm)\s+(?i:số đo\s+)?(?i:góc)\s*([A-Z])\b", text
    )
    if asked is None:
        asked = re.search(
            r"(?i:góc)\s*([A-Z])\s*(?i:là|bằng)\s*(?i:bao nhiêu)", text
        )
    if asked is None:
        return None
    target = asked.group(1)
    if target in given:
        return None
    value = 180 - sum(given.values())
    if value <= 0:
        return None
    detail = ", ".join(
        f"{letter} = {sympy.sstr(angle)}°" for letter, angle in given.items()
    )
    return ExpectedValue(
        "triangle_third_angle",
        value,
        f"Tam giác có {detail} nên góc {target} = {sympy.sstr(value)}°.",
    )


def _polygon_angle_sum_expected(text: str) -> ExpectedValue | None:
    low = text.lower()
    if "tổng" not in low or "góc" not in low:
        return None
    if "góc ngoài" in low:
        return None
    if "góc trong" not in low and "bên trong" not in low:
        return None
    sides = None
    for name, count in _POLYGONS.items():
        if name in low:
            sides = count
            break
    if sides is None:
        match = re.search(r"đa giác[^.]*?(\d+)\s*cạnh", low)
        if match is None:
            return None
        sides = int(match.group(1))
    if sides < 3:
        return None
    value = sympy.Integer((sides - 2) * 180)
    return ExpectedValue(
        "polygon_angle_sum",
        value,
        f"Tổng các góc trong của đa giác {sides} cạnh là {value} độ.",
    )


def expected_value(question: str) -> ExpectedValue | None:
    """Trả giá trị kỳ vọng nếu bài toán đủ rõ; ngược lại ``None``."""
    # Bỏ ký hiệu $...$ để regex đọc được "độ dài $AB$" hay "$A(2,5)$".
    text = " ".join(str(question or "").replace("$", " ").split())
    if not text:
        return None
    low = text.lower()
    # Loại bài 3D ra khỏi phạm vi hình học phẳng.
    for term in (
        "hình trụ",
        "hình nón",
        "hình cầu",
        "mặt cầu",
        "hình chóp",
        "lăng trụ",
        "tứ diện",
        "khối đa diện",
        "thiết diện",
        "thể tích",
    ):
        if term in low:
            return None

    for builder in (
        _circle_expected,
        _rectangle_expected,
        _square_expected,
        _triangle_expected,
        _right_triangle_expected,
        _triangle_angle_expected,
        _coordinate_distance_expected,
        _polygon_angle_sum_expected,
    ):
        result = builder(text)
        if result is not None:
            return result
    return None
