"""Builder cho nhóm hình học có công thức xác định."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    step,
)

_NUMBER = r"(\d+(?:[.,]\d+)?)"


def _num(raw: str) -> sp.Expr:
    return sp.sympify(raw.replace(",", "."))


def _find(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return None


def _circle(text: str) -> dict | None:
    if "hình tròn" not in text and "đường tròn" not in text:
        return None
    radius_raw = _find(
        text,
        [
            rf"bán\s+kính(?:\s+(?:là|bằng|R\s*=)?)?\s*{_NUMBER}",
            rf"\bR\s*=\s*{_NUMBER}",
        ],
    )
    diameter_raw = _find(
        text,
        [
            rf"đường\s+kính(?:\s+(?:là|bằng|d\s*=)?)?\s*{_NUMBER}",
            rf"\bd\s*=\s*{_NUMBER}",
        ],
    )
    if radius_raw is not None:
        radius = _num(radius_raw)
    elif diameter_raw is not None:
        radius = _num(diameter_raw) / 2
    else:
        return None
    area = sp.simplify(sp.pi * radius**2)
    circumference = sp.simplify(2 * sp.pi * radius)
    wants_area = "diện tích" in text
    wants_perimeter = "chu vi" in text
    if not wants_area and not wants_perimeter:
        return None
    if wants_area:
        title = "Tính diện tích hình tròn"
        result = area
        formula = r"S = \pi r^2"
        unit = "diện tích"
    else:
        title = "Tính chu vi hình tròn"
        result = circumference
        formula = r"C = 2\pi r"
        unit = "chu vi"
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title=title,
        steps=[
            step(
                order=1,
                title="Xác định dữ kiện",
                body=f"Hình tròn có bán kính r = {nice_number(radius)}.",
                math=[rf"r = {latex(radius)}"],
                concept="Hình tròn",
            ),
            step(
                order=2,
                title="Áp dụng công thức",
                body=f"Công thức {unit} của hình tròn đã biết.",
                math=[formula],
                kind="derive",
            ),
            step(
                order=3,
                title="Thay số",
                body="Thay bán kính vào công thức và tính.",
                math=[rf"{'S' if wants_area else 'C'} = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"{unit.capitalize()} hình tròn là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"{unit.capitalize()} hình tròn là {nice_number(result)}.",
    )


def _rectangle(text: str) -> dict | None:
    if "hình chữ nhật" not in text and "hình vuông" not in text:
        return None
    is_square = "hình vuông" in text
    if is_square:
        side_raw = _find(
            text,
            [rf"cạnh(?:\s+(?:là|bằng))?\s*{_NUMBER}", rf"cạnh\s*=\s*{_NUMBER}"],
        )
        if side_raw is None:
            return None
        a = b = _num(side_raw)
    else:
        length_raw = _find(
            text,
            [
                rf"chiều\s+dài(?:\s+(?:là|bằng))?\s*{_NUMBER}",
                rf"dài\s*=\s*{_NUMBER}",
            ],
        )
        width_raw = _find(
            text,
            [
                rf"chiều\s+rộng(?:\s+(?:là|bằng))?\s*{_NUMBER}",
                rf"rộng\s*=\s*{_NUMBER}",
            ],
        )
        if length_raw is None or width_raw is None:
            return None
        a, b = _num(length_raw), _num(width_raw)
    wants_area = "diện tích" in text
    wants_perimeter = "chu vi" in text
    if not wants_area and not wants_perimeter:
        return None
    area = sp.simplify(a * b)
    perimeter = sp.simplify(2 * (a + b))
    if wants_area:
        result, title, unit = area, "Tính diện tích hình chữ nhật", "diện tích"
        formula = r"S = a \times b"
    else:
        result, title, unit = perimeter, "Tính chu vi hình chữ nhật", "chu vi"
        formula = r"C = 2(a + b)"
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title=title if not is_square else title.replace("hình chữ nhật", "hình vuông"),
        steps=[
            step(
                order=1,
                title="Xác định kích thước",
                body=(
                    f"Hình vuông có cạnh {nice_number(a)}."
                    if is_square
                    else f"Hình chữ nhật có chiều dài {nice_number(a)}, chiều rộng {nice_number(b)}."
                ),
                math=[rf"a = {latex(a)},\quad b = {latex(b)}"],
                concept="Hình chữ nhật",
            ),
            step(
                order=2,
                title="Áp dụng công thức",
                body=f"Dùng công thức {unit}.",
                math=[formula],
                kind="derive",
            ),
            step(
                order=3,
                title="Thay số",
                body="Thay các kích thước vào công thức.",
                math=[rf"{'S' if wants_area else 'C'} = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"{unit.capitalize()} là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"{unit.capitalize()} là {nice_number(result)}.",
    )


def _right_triangle(text: str) -> dict | None:
    if "tam giác" not in text or "vuông" not in text:
        return None
    sides: dict[str, sp.Expr] = {}
    for match in re.finditer(r"\b([A-Z]{2})\s*=\s*(\d+(?:[.,]\d+)?)", text):
        sides[match.group(1)] = _num(match.group(2))
    if len(sides) != 2:
        return None
    target_match = re.search(r"tính\s+([A-Z]{2})", text, flags=re.IGNORECASE)
    if not target_match:
        return None
    target = target_match.group(1)
    if target in sides:
        return None
    known = list(sides.items())
    right_vertex_match = re.search(r"vuông\s+tại\s+([A-Z])", text)
    right_vertex = right_vertex_match.group(1) if right_vertex_match else ""
    target_is_hypotenuse = bool(right_vertex) and all(
        right_vertex in name for name, _ in known
    )
    if not target_is_hypotenuse:
        # Cạnh huyền đã biết: cạnh còn lại tính bằng hiệu bình phương.
        longest_name, longest_value = max(known, key=lambda item: float(item[1]))
        other = next((item for item in known if item[0] != longest_name), None)
        if other is None:
            return None
        leg = other[1]
        result = sp.sqrt(longest_value**2 - leg**2)
        return make_solution(
            topic="geometry",
            topic_label="Hình học",
            title="Tính cạnh tam giác vuông",
            steps=[
                step(
                    order=1,
                    title="Xác định vai trò các cạnh",
                    body=f"Đã biết cạnh huyền {nice_number(longest_value)} và một cạnh góc vuông {nice_number(leg)}.",
                    math=[rf"c = {latex(longest_value)},\quad a = {latex(leg)}"],
                    concept="Định lý Pythagoras",
                ),
                step(
                    order=2,
                    title="Áp dụng định lý Pythagoras",
                    body="Trong tam giác vuông: c² = a² + b², suy ra b² = c² − a².",
                    math=[rf"b = \sqrt{{c^2 - a^2}} = \sqrt{{{latex(longest_value)}^2 - {latex(leg)}^2}}"],
                    kind="derive",
                ),
                step(
                    order=3,
                    title="Tính kết quả",
                    body=f"Cạnh cần tìm là {nice_number(result)}.",
                    math=[rf"{target} = {latex(result)}"],
                    kind="calculate",
                ),
                step(
                    order=4,
                    title="Kết luận",
                    body=f"{target} = {nice_number(result)}.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"{target} = {nice_number(result)}.",
        )
    result = sp.sqrt(sum(value**2 for _, value in known))
    first, second = known
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Tính cạnh huyền tam giác vuông",
        steps=[
            step(
                order=1,
                title="Xác định hai cạnh góc vuông",
                body=f"Hai cạnh góc vuông đã biết là {first[0]} = {nice_number(first[1])} và {second[0]} = {nice_number(second[1])}.",
                math=[rf"{first[0]} = {latex(first[1])},\quad {second[0]} = {latex(second[1])}"],
                concept="Định lý Pythagoras",
            ),
            step(
                order=2,
                title="Áp dụng định lý Pythagoras",
                body="Bình phương cạnh huyền bằng tổng bình phương hai cạnh góc vuông.",
                math=[rf"{target}^2 = {first[0]}^2 + {second[0]}^2 = {latex(result**2)}"],
                kind="derive",
            ),
            step(
                order=3,
                title="Lấy căn bậc hai",
                body=f"{target} = {nice_number(result)}.",
                math=[rf"{target} = \sqrt{{{latex(result**2)}}} = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Độ dài {target} là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"{target} = {nice_number(result)}.",
    )


def _prism(text: str) -> dict | None:
    if "lăng trụ" not in text and "hình chóp" not in text:
        return None
    if "cạnh" not in text and "mặt" not in text and "đỉnh" not in text:
        return None
    sides = {
        "tam giác": 3,
        "tứ giác": 4,
        "ngũ giác": 5,
        "lục giác": 6,
        "bát giác": 8,
        "thập giác": 10,
    }
    n = next((value for key, value in sides.items() if key in text), None)
    if n is None:
        return None
    is_prism = "lăng trụ" in text
    if is_prism:
        edges, faces, vertices = 3 * n, n + 2, 2 * n
    else:
        edges, faces, vertices = 2 * n, n + 1, n + 1
    if "cạnh" in text:
        target, value, formula = "cạnh", edges, "3n" if is_prism else "2n"
    elif "mặt" in text:
        target, value, formula = "mặt", faces, "n + 2" if is_prism else "n + 1"
    else:
        target, value, formula = "đỉnh", vertices, "2n" if is_prism else "n + 1"
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title=f"Đếm {target} của đa diện",
        steps=[
            step(
                order=1,
                title="Xác định đáy",
                body=f"Đáy là đa giác {n} cạnh (n = {n}).",
                math=[rf"n = {n}"],
                concept="Đa diện",
            ),
            step(
                order=2,
                title="Áp dụng công thức",
                body=f"Số {target} của {'lăng trụ' if is_prism else 'hình chóp'} là {formula}.",
                math=[rf"{target.capitalize()} = {formula} = {value}"],
                kind="calculate",
            ),
            step(
                order=3,
                title="Kết luận",
                body=f"Vậy có {value} {target}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Có {value} {target}.",
    )


def _volume(text: str) -> dict | None:
    if "thể tích" not in text:
        return None
    dims = [float(match.group(1).replace(",", ".")) for match in re.finditer(r"\b(\d+(?:[.,]\d+)?)\b", text)]
    # Bỏ các số nằm trong cụm "bán kính/chiều cao" để lấy đúng thứ tự.
    if "hình hộp chữ nhật" in text or "hình lập phương" in text:
        values = [match.group(1) for match in re.finditer(rf"{_NUMBER}", text)]
        if len(values) < 3:
            return None
        a, b, c = (_num(item) for item in values[:3])
        result = sp.simplify(a * b * c)
        formula = r"V = a \times b \times c"
        inputs = [rf"a = {latex(a)},\quad b = {latex(b)},\quad c = {latex(c)}"]
        body = "Thể tích hình hộp chữ nhật bằng tích ba kích thước."
    elif "hình trụ" in text:
        r_raw = _find(text, [rf"bán\s+kính(?:\s+(?:là|bằng))?\s*{_NUMBER}"])
        h_raw = _find(text, [rf"chiều\s+cao(?:\s+(?:là|bằng))?\s*{_NUMBER}"])
        if r_raw is None or h_raw is None:
            return None
        r, h = _num(r_raw), _num(h_raw)
        result = sp.simplify(sp.pi * r**2 * h)
        formula = r"V = \pi r^2 h"
        inputs = [rf"r = {latex(r)},\quad h = {latex(h)}"]
        body = "Thể tích hình trụ bằng diện tích đáy nhân chiều cao."
    elif "hình cầu" in text or "mặt cầu" in text:
        r_raw = _find(text, [rf"bán\s+kính(?:\s+(?:là|bằng))?\s*{_NUMBER}"])
        if r_raw is None:
            return None
        r = _num(r_raw)
        result = sp.simplify(sp.Rational(4, 3) * sp.pi * r**3)
        formula = r"V = \frac{4}{3}\pi r^3"
        inputs = [rf"r = {latex(r)}"]
        body = "Thể tích hình cầu tính theo bán kính."
    elif "hình nón" in text:
        r_raw = _find(text, [rf"bán\s+kính(?:\s+(?:là|bằng))?\s*{_NUMBER}"])
        h_raw = _find(text, [rf"chiều\s+cao(?:\s+(?:là|bằng))?\s*{_NUMBER}"])
        if r_raw is None or h_raw is None:
            return None
        r, h = _num(r_raw), _num(h_raw)
        result = sp.simplify(sp.pi * r**2 * h / 3)
        formula = r"V = \frac{1}{3}\pi r^2 h"
        inputs = [rf"r = {latex(r)},\quad h = {latex(h)}"]
        body = "Thể tích hình nón bằng một phần ba diện tích đáy nhân chiều cao."
    else:
        return None
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Tính thể tích",
        steps=[
            step(
                order=1,
                title="Xác định dữ kiện",
                body=body,
                math=inputs,
                concept="Thể tích",
            ),
            step(
                order=2,
                title="Áp dụng công thức",
                body="Thay các kích thước vào công thức thể tích.",
                math=[formula],
                kind="derive",
            ),
            step(
                order=3,
                title="Tính kết quả",
                body=f"Thể tích là {nice_number(result)}.",
                math=[rf"V = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Thể tích cần tìm là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Thể tích là {nice_number(result)}.",
    )


def _triangle_area(text: str) -> dict | None:
    if "tam giác" not in text or "diện tích" not in text:
        return None
    base_raw = _find(
        text,
        [
            rf"(?:đáy|cạnh\s+đáy)(?:\s+(?:là|bằng))?\s*{_NUMBER}",
            rf"đáy\s*=\s*{_NUMBER}",
        ],
    )
    height_raw = _find(
        text,
        [
            rf"(?:chiều\s+cao|đường\s+cao)(?:\s+(?:là|bằng))?\s*{_NUMBER}",
            rf"h\s*=\s*{_NUMBER}",
        ],
    )
    if base_raw is None or height_raw is None:
        return None
    base, height = _num(base_raw), _num(height_raw)
    result = sp.simplify(base * height / 2)
    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Tính diện tích tam giác",
        steps=[
            step(
                order=1,
                title="Xác định đáy và chiều cao",
                body=f"Tam giác có đáy {nice_number(base)} và chiều cao {nice_number(height)}.",
                math=[rf"a = {latex(base)},\quad h = {latex(height)}"],
                concept="Diện tích tam giác",
            ),
            step(
                order=2,
                title="Áp dụng công thức",
                body="Diện tích tam giác bằng một nửa tích đáy và chiều cao.",
                math=[r"S = \frac{1}{2}ah"],
                kind="derive",
            ),
            step(
                order=3,
                title="Thay số",
                body=f"Diện tích là {nice_number(result)}.",
                math=[rf"S = \frac{{1}}{{2}}\cdot{latex(base)}\cdot{latex(height)} = {latex(result)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Diện tích tam giác là {nice_number(result)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Diện tích tam giác là {nice_number(result)}.",
    )


def build(question: str) -> dict | None:
    text = normalize_text(question)
    return (
        _prism(text)
        or _right_triangle(text)
        or _triangle_area(text)
        or _circle(text)
        or _rectangle(text)
        or _volume(text)
    )
