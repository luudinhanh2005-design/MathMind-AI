"""Builder cho nhóm hình học có công thức xác định."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    parse_equation,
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


_LATEX_WRAPPERS_RE = re.compile(r"\$|\\\(|\\\)|\\\[|\\\]")


def _plain(text: str) -> str:
    """Bỏ ký hiệu bao LaTeX (``$...$``, ``\\(...\\)``) khi nhận dạng đề bài."""
    return _LATEX_WRAPPERS_RE.sub(" ", str(text or ""))


def _readable(expr: sp.Expr) -> str:
    """Chuỗi gọn cho biểu thức tượng trưng: ``R√3`` thay vì ``sqrt(3)*R``."""
    text = sp.sstr(sp.simplify(expr)).replace("**", "^")
    text = re.sub(r"sqrt\((\d+)\)", r"√\1", text)
    text = text.replace("*", "·")
    return re.sub(r"√(\d+)·R", r"R√\1", text)


# ---------------------------------------------------------------------------
# Đường tròn cho bởi phương trình tổng quát (+ tiếp tuyến tại một điểm)
# ---------------------------------------------------------------------------
def _circle_equation(text: str) -> dict | None:
    x, y = sp.symbols("x y", real=True)
    parsed = None
    for sentence in re.split(r"(?<=[.!?])\s+", text):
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
        if lhs.has(x) and lhs.has(y):
            parsed = (lhs, rhs)
            break
    if parsed is None:
        return None

    lhs, rhs = parsed
    try:
        expression = sp.expand(lhs - rhs)
        poly = sp.Poly(expression, x, y)
    except (sp.PolynomialError, sp.SympifyError):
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
    h = sp.simplify(-d / 2)
    k = sp.simplify(-e / 2)
    r2 = sp.simplify(h**2 + k**2 - f)
    if r2 <= 0:
        return None
    radius = sp.sqrt(r2)

    steps = [
        step(
            order=1,
            title="Viết lại phương trình",
            body="Nhóm các hạng tử chứa x và y về cùng một vế:",
            math=[f"{latex(x**2 + d * x + y**2 + e * y)} = {latex(-f)}"],
        ),
        step(
            order=2,
            title="Hoàn thành bình phương",
            body=(
                f"Thêm {latex((d / 2) ** 2)} cho x và {latex((e / 2) ** 2)} "
                "cho y vào cả hai vế:"
            ),
            math=[
                f"{latex((x - h) ** 2 + (y - k) ** 2)} = "
                f"{latex(-f)} + {latex(h**2)} + {latex(k**2)}",
                f"{latex(-f)} + {latex(h**2)} + {latex(k**2)} = {latex(r2)}",
            ],
        ),
        step(
            order=3,
            title="Xác định tâm và bán kính",
            body="Phương trình có dạng (x − a)² + (y − b)² = R² nên:",
            math=[
                f"I({latex(h)}; {latex(k)})",
                f"R = \\sqrt{{{latex(r2)}}} = {latex(radius)}",
            ],
        ),
    ]

    conclusion = (
        f"Đường tròn có tâm $I({latex(h)}; {latex(k)})$ "
        f"và bán kính $R = {latex(radius)}$."
    )

    point_match = re.search(
        r"\b([A-Z])\s*\(\s*(-?\d+(?:[.,]\d+)?)\s*[;,,]\s*(-?\d+(?:[.,]\d+)?)\s*\)",
        text,
    )
    if point_match and "tiếp tuyến" in text.lower():
        mx = sp.Rational(point_match.group(2).replace(",", "."))
        my = sp.Rational(point_match.group(3).replace(",", "."))
        if sp.simplify((mx - h) ** 2 + (my - k) ** 2 - r2) == 0:
            nx = sp.simplify(mx - h)
            ny = sp.simplify(my - k)
            line = sp.expand(nx * (x - mx) + ny * (y - my))
            name = point_match.group(1)
            steps.append(
                step(
                    order=len(steps) + 1,
                    title=f"Viết phương trình tiếp tuyến tại {name}",
                    body=(
                        f"Tiếp tuyến tại {name} vuông góc với bán kính I{name} nên nhận "
                        f"vectơ I{name} làm vectơ pháp tuyến."
                    ),
                    math=[
                        f"\\overrightarrow{{I{name}}} = ({latex(nx)}; {latex(ny)})",
                        f"{latex(nx)}(x - {latex(mx)}) + {latex(ny)}(y - {latex(my)}) = 0",
                        f"{latex(line)} = 0",
                    ],
                )
            )
            conclusion = (
                f"Tiếp tuyến của đường tròn tại ${name}({latex(mx)}; {latex(my)})$ "
                f"là ${latex(line)} = 0$."
            )

    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Đường tròn và tiếp tuyến",
        steps=steps,
        conclusion=conclusion,
    )


# ---------------------------------------------------------------------------
# Hai tiếp tuyến kẻ từ điểm ngoài đường tròn
# ---------------------------------------------------------------------------
_TANGENT_PAIR_RE = re.compile(
    r"tiếp\s+tuyến\s+([A-Z]{2})\s*(?:[,;]|và)\s*([A-Z]{2})"
)
_OA_OVER_R_RE = re.compile(r"OA\s*=\s*(\d+(?:[.,]\d+)?)\s*R\b", re.IGNORECASE)


def _circle_external_tangents(text: str) -> dict | None:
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
    k = sp.Rational(ratio.group(1).replace(",", "."))
    if k <= 1:
        return None

    want_cyclic = "nội tiếp" in lowered
    want_lengths = "tính" in lowered and bool(re.search(r"\b(?:AB|BC)\b", text))
    want_parallel = (
        "song song" in lowered
        and "DC" in text
        and ("đường kính" in lowered or "BD" in text)
    )
    if not (want_cyclic or want_lengths or want_parallel):
        return None

    r_sym = sp.Symbol("R", positive=True)
    ab = sp.simplify(r_sym * sp.sqrt(k**2 - 1))
    bh = sp.simplify(ab / k)
    bc = sp.simplify(2 * bh)
    quadrilateral = f"{vertex}{touch_first}O{touch_second}"

    steps = [
        step(
            order=1,
            title="Xác định dữ kiện",
            body=(
                f"Điểm {vertex} nằm ngoài đường tròn, {first} và {second} là hai "
                f"tiếp tuyến tại {touch_first}, {touch_second}."
            ),
            math=[f"O{vertex} = {latex(k * r_sym)}", r"OB = OC = R"],
        ),
        step(
            order=2,
            title="Tiếp tuyến vuông góc với bán kính",
            body="Bán kính tại tiếp điểm vuông góc với tiếp tuyến:",
            math=[
                f"\\angle {vertex}{touch_first}O = \\angle {vertex}{touch_second}O = 90^\\circ"
            ],
        ),
    ]

    if want_cyclic:
        steps.append(
            step(
                order=len(steps) + 1,
                title=f"Chứng minh {quadrilateral} nội tiếp",
                body=(
                    f"Tứ giác {quadrilateral} có hai góc đối "
                    f"{touch_first} và {touch_second} bù nhau:"
                ),
                math=[
                    f"\\angle {vertex}{touch_first}O + \\angle {vertex}{touch_second}O "
                    r"= 90^\circ + 90^\circ = 180^\circ"
                ],
            )
        )

    if want_lengths:
        steps.append(
            step(
                order=len(steps) + 1,
                title="Tính độ dài tiếp tuyến",
                body=f"Tam giác {vertex}O{touch_first} vuông tại {touch_first} nên:",
                math=[
                    f"{first} = \\sqrt{{O{vertex}^2 - O{touch_first}^2}} "
                    f"= \\sqrt{{({latex(k * r_sym)})^2 - R^2}} = {latex(ab)}"
                ],
            )
        )
        steps.append(
            step(
                order=len(steps) + 1,
                title="Tính độ dài dây cung",
                body=(
                    f"{first} = {second} và O{touch_first} = O{touch_second} nên "
                    f"O{vertex} là trung trực của {touch_first}{touch_second}. "
                    f"Gọi H là trung điểm {touch_first}{touch_second}, trong tam giác "
                    f"vuông {vertex}O{touch_first}, đường cao {touch_first}H có:"
                ),
                math=[
                    f"{touch_first}H = \\frac{{O{touch_first} \\cdot {first}}}"
                    f"{{O{vertex}}} = \\frac{{R \\cdot {latex(ab)}}}"
                    f"{{{latex(k * r_sym)}}} = {latex(bh)}",
                    f"{touch_first}{touch_second} = 2{touch_first}H = {latex(bc)}",
                ],
            )
        )

    if want_parallel:
        steps.append(
            step(
                order=len(steps) + 1,
                title="Chứng minh DC song song với OA",
                body=(
                    "BD là đường kính nên ∠BCD = 90°, tức DC ⊥ BC. "
                    f"Đồng thời O{vertex} ⊥ {touch_first}{touch_second} "
                    f"(trung trực), nên DC và O{vertex} cùng vuông góc với "
                    f"{touch_first}{touch_second}."
                ),
                math=[
                    r"\angle BCD = 90^\circ",
                    f"DC \\perp {touch_first}{touch_second},\\ "
                    f"O{vertex} \\perp {touch_first}{touch_second} "
                    f"\\Rightarrow DC \\parallel O{vertex}",
                ],
            )
        )

    parts: list[str] = []
    if want_cyclic:
        parts.append(f"{quadrilateral} nội tiếp đường tròn")
    if want_lengths:
        parts.append(
            f"{first} = {_readable(ab)}, {touch_first}{touch_second} = {_readable(bc)}"
        )
    if want_parallel:
        parts.append(f"DC ∥ O{vertex}")
    conclusion = "Vậy " + "; ".join(parts) + "."

    steps.append(step(order=len(steps) + 1, title="Kết luận", body=conclusion))

    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Đường tròn và hai tiếp tuyến từ điểm ngoài",
        steps=steps,
        conclusion=conclusion,
    )


def _diameter_inscribed_tangent(text: str) -> dict | None:
    """Đường tròn (O; R), đường kính AB, C trên (O) với AC = R, tiếp tuyến tại A.

    Dạng quen thuộc: tam giác ABC vuông tại C (Thales), tính BC và góc ABC,
    tiếp tuyến tại A cắt tia BC tại D rồi tính AD.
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
        if match:
            first, second = match.group(1).upper(), match.group(2).upper()
            if first != second:
                endpoints = (first, second)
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
    c = c_match.group(1).upper()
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

    proof_chunks = re.findall(r"chứng\s+minh[^.;]*", text, flags=re.IGNORECASE)

    def _is_right_at_c(chunk: str) -> bool:
        return "vuông" in chunk.lower() and (
            re.search(rf"vuông\s+(?:tại|ở)\s+{c}\b", chunk, flags=re.IGNORECASE)
            is not None
            or re.search(rf"\b(?:{a}{c}{b}|{b}{c}{a})\b", chunk) is not None
        )

    # Chỉ nhận khi mọi mệnh đề "chứng minh" trong đề đúng là dạng ta xử lý.
    for chunk in proof_chunks:
        if not _is_right_at_c(chunk):
            return None

    d = None
    tangent_name = None
    d_match = re.search(
        r"(?:Gọi\s+)?([A-Z])\s+là\s+giao\s+điểm\s+của\s+"
        r"(?:tia\s+)?([A-Z]{2})\s+với\s+(?:tia\s+)?([A-Z][a-z]?)\b",
        text,
    )
    if d_match:
        candidate = d_match.group(1).upper()
        line = d_match.group(2).upper()
        ray = d_match.group(3)
        if set(line) == {b, c} and ray[0].upper() == a:
            d = candidate
            tangent_name = ray
    if d is None:
        d_match = re.search(
            r"\b([A-Z])\s*=\s*(?:([A-Z]{2})\s*∩\s*([A-Z][a-z]?)"
            r"|([A-Z][a-z]?)\s*∩\s*([A-Z]{2}))\b",
            text,
        )
        if d_match:
            candidate = d_match.group(1).upper()
            line = (d_match.group(2) or d_match.group(5) or "").upper()
            ray = d_match.group(3) or d_match.group(4) or ""
            if set(line) == {b, c} and ray and ray[0].upper() == a:
                d = candidate
                tangent_name = ray
    if tangent_name is None:
        tangent_match = re.search(rf"tiếp\s+tuyến\s+({a}[a-z]?)\b", text)
        if tangent_match:
            tangent_name = tangent_match.group(1)

    target_chunks = re.findall(r"tính\b[^.;]*", text, flags=re.IGNORECASE)
    wants_bc = wants_angle = wants_ad = False
    angle_names = {f"{a}{b}{c}", f"{c}{b}{a}"}
    for chunk in target_chunks:
        upper = chunk.upper()
        chunk_lower = chunk.lower()
        has_bc = bool(re.search(rf"\b(?:{b}{c}|{c}{b})\b", upper))
        has_angle = (
            "góc" in chunk_lower or "\\widehat" in chunk_lower
        ) and any(name in upper for name in angle_names)
        has_ad = bool(
            d and re.search(rf"\b(?:{a}{d}|{d}{a})\b", upper)
        )
        if not (has_bc or has_angle or has_ad):
            return None
        wants_bc = wants_bc or has_bc
        wants_angle = wants_angle or has_angle
        wants_ad = wants_ad or has_ad

    right_proved = any(_is_right_at_c(chunk) for chunk in proof_chunks)
    if not (wants_bc or wants_angle or wants_ad or right_proved):
        return None

    if wants_ad:
        if not d or "tiếp tuyến" not in lowered:
            return None
        if d in {a, b, c}:
            return None
        tangent_ok = re.search(
            rf"tiếp\s+tuyến[^.;]*?(?:{a}[a-z]?\b|tại\s+{a}\b)",
            text,
            flags=re.IGNORECASE,
        )
        if tangent_ok is None:
            return None

    triangle = f"{a}{b}{c}"
    angle_b = f"{a}{b}{c}"
    only_proof = not (wants_bc or wants_angle or wants_ad)
    steps: list[dict] = [
        step(
            order=1,
            title=(
                f"Chứng minh tam giác {triangle} vuông tại {c}"
                if right_proved or only_proof
                else "Góc nội tiếp chắn nửa đường tròn"
            ),
            body=(
                f"{a}{b} là đường kính của đường tròn (O) và {c} nằm trên đường tròn "
                f"nên góc {a}{c}{b} là góc nội tiếp chắn nửa đường tròn. "
                f"Do đó góc {a}{c}{b} = 90°, tức tam giác {triangle} vuông tại {c}."
            ),
            math=[
                rf"\widehat{{{a}{c}{b}}} = 90^\circ",
                rf"{a}{b} = 2R,\quad {a}{c} = R",
            ],
            concept="Góc nội tiếp chắn nửa đường tròn",
        )
    ]

    if wants_bc:
        steps.append(
            step(
                order=len(steps) + 1,
                title=f"Tính độ dài {b}{c}",
                body=f"Tam giác {triangle} vuông tại {c}, áp dụng định lý Pythagoras:",
                math=[
                    rf"{b}{c} = \sqrt{{{a}{b}^2 - {a}{c}^2}}"
                    rf" = \sqrt{{(2R)^2 - R^2}} = R\sqrt{{3}}",
                ],
                kind="calculate",
            )
        )

    if wants_angle:
        steps.append(
            step(
                order=len(steps) + 1,
                title=f"Tính số đo góc {angle_b}",
                body=f"Trong tam giác {triangle} vuông tại {c}, áp dụng tỉ số lượng giác:",
                math=[
                    rf"\sin\widehat{{{angle_b}}} = \frac{{{a}{c}}}{{{a}{b}}}"
                    rf" = \frac{{R}}{{2R}} = \frac{{1}}{{2}}",
                    rf"\widehat{{{angle_b}}} = 30^\circ",
                ],
                kind="calculate",
            )
        )

    if wants_ad:
        ray_label = tangent_name or f"{a}x"
        steps.append(
            step(
                order=len(steps) + 1,
                title=f"Tính độ dài {a}{d}",
                body=(
                    f"Tiếp tuyến {ray_label} tại {a} vuông góc với bán kính O{a}; "
                    f"{a}, O, {b} thẳng hàng nên {a}{d} ⊥ {a}{b}. "
                    f"Do đó tam giác {a}{b}{d} vuông tại {a}. "
                    f"Vì {d} thuộc tia {b}{c} nên góc {a}{b}{d} = góc {a}{b}{c} = 30°."
                ),
                math=[
                    rf"{a}{d} = {a}{b}\cdot\tan\widehat{{{a}{b}{d}}}"
                    rf" = 2R\cdot\tan 30^\circ = \frac{{2\sqrt{{3}}R}}{{3}}",
                ],
                kind="calculate",
            )
        )

    parts: list[str] = []
    if right_proved or only_proof:
        parts.append(f"tam giác ${triangle}$ vuông tại ${c}$")
    if wants_bc:
        parts.append(rf"${b}{c} = R\sqrt{{3}}$")
    if wants_angle:
        parts.append(rf"$\widehat{{{angle_b}}} = 30^\circ$")
    if wants_ad:
        parts.append(rf"${a}{d} = \frac{{2\sqrt{{3}}R}}{{3}}$")
    conclusion = "Vậy " + "; ".join(parts) + "."
    steps.append(step(order=len(steps) + 1, title="Kết luận", body=conclusion, kind="conclusion"))

    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title=f"Đường tròn đường kính {a}{b} và tiếp tuyến tại {a}",
        steps=steps,
        conclusion=conclusion,
    )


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


def _show(expr: sp.Expr) -> str:
    """Giá trị dễ đọc: số nguyên giữ nguyên, số hữu tỉ kèm xấp xỉ thập phân."""
    value = sp.simplify(expr)
    if value.is_Integer:
        return sp.sstr(value)
    return f"{sp.sstr(value)} ≈ {sp.sstr(sp.N(value, 4))}"


def _right_triangle_altitude(text: str) -> dict | None:
    """Tam giác vuông biết hai cạnh góc vuông + đường cao ứng với cạnh huyền."""
    if "tam giác" not in text or "vuông" not in text or "đường cao" not in text:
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

    sides: dict[str, sp.Expr] = {}
    for match in re.finditer(r"\b([A-Z]{2})\s*=\s*(\d+(?:[.,]\d+)?)", text):
        sides.setdefault(match.group(1), _num(match.group(2)))
    others = [vertex for vertex in vertices if vertex != right_vertex]
    legs: list[tuple[str, sp.Expr]] = []
    for other in others:
        for name in (f"{right_vertex}{other}", f"{other}{right_vertex}"):
            if name in sides:
                legs.append((name, sides[name]))
                break
        else:
            return None

    first_name, first = legs[0]
    second_name, second = legs[1]
    first_other, second_other = others[0], others[1]
    hypotenuse_name = f"{first_other}{second_other}"
    hypotenuse = sp.sqrt(first**2 + second**2)
    altitude_value = sp.simplify(first * second / hypotenuse)
    first_projection = sp.simplify(first**2 / hypotenuse)
    second_projection = sp.simplify(second**2 / hypotenuse)

    conclusion = (
        f"{hypotenuse_name} = {_show(hypotenuse)}; "
        f"{altitude_from}{foot} = {_show(altitude_value)}; "
        f"{first_other}{foot} = {_show(first_projection)}."
    )

    return make_solution(
        topic="geometry",
        topic_label="Hình học",
        title="Tam giác vuông có đường cao",
        steps=[
            step(
                order=1,
                title="Dựng hình",
                body=(
                    f"Tam giác {vertices} vuông tại {right_vertex}; kẻ {altitude_from}{foot} "
                    f"vuông góc với {hypotenuse_name} tại {foot}. Đánh dấu góc vuông tại "
                    f"{right_vertex} và {foot}."
                ),
                math=[
                    f"\\angle {others[0]}{right_vertex}{others[1]} = 90^\\circ",
                    f"\\angle {altitude_from}{foot}{others[0]} = 90^\\circ",
                ],
            ),
            step(
                order=2,
                title=f"Tính cạnh huyền {hypotenuse_name}",
                body="Áp dụng định lý Pythagoras:",
                math=[
                    f"{hypotenuse_name}^2 = {first_name}^2 + {second_name}^2 "
                    f"= {latex(first**2)} + {latex(second**2)} = {latex(hypotenuse**2)}",
                    f"{hypotenuse_name} = \\sqrt{{{latex(hypotenuse**2)}}} = {latex(hypotenuse)}",
                ],
                concept="Định lý Pythagoras",
            ),
            step(
                order=3,
                title=f"Tính đường cao {altitude_from}{foot}",
                body=(
                    f"Hai cách tính diện tích tam giác: S = ½·{first_name}·{second_name} "
                    f"= ½·{hypotenuse_name}·{altitude_from}{foot}:"
                ),
                math=[
                    f"{altitude_from}{foot} = \\frac{{{first_name} \\cdot {second_name}}}"
                    f"{{{hypotenuse_name}}} = \\frac{{{latex(first)} \\cdot {latex(second)}}}"
                    f"{{{latex(hypotenuse)}}} = {latex(altitude_value)}"
                ],
                concept="Hệ thức lượng trong tam giác vuông",
            ),
            step(
                order=4,
                title=f"Tính đoạn thẳng {first_other}{foot}",
                body=(
                    f"Hệ thức lượng: {first_name}² = {first_other}{foot}·{hypotenuse_name}:"
                ),
                math=[
                    f"{first_other}{foot} = \\frac{{{first_name}^2}}{{{hypotenuse_name}}} "
                    f"= \\frac{{{latex(first**2)}}}{{{latex(hypotenuse)}}} "
                    f"= {latex(first_projection)}"
                ],
            ),
            step(
                order=5,
                title="Kiểm tra bằng hệ thức lượng",
                body=(
                    f"Đối chiếu với hệ thức lượng: "
                    f"{first_name}² = {first_other}{foot}·{hypotenuse_name}; "
                    f"{second_name}² = {second_other}{foot}·{hypotenuse_name}; "
                    f"{altitude_from}{foot}² = {first_other}{foot}·{second_other}{foot}:"
                ),
                math=[
                    f"{second_other}{foot} = \\frac{{{second_name}^2}}{{{hypotenuse_name}}} "
                    f"= {latex(second_projection)}",
                    f"{altitude_from}{foot}^2 = {first_other}{foot} \\cdot {second_other}{foot} "
                    f"= {latex(first_projection)} \\cdot {latex(second_projection)} "
                    f"= {latex(altitude_value**2)}",
                    f"{altitude_from}{foot} = \\sqrt{{{latex(altitude_value**2)}}} "
                    f"= {latex(altitude_value)}",
                ],
            ),
            step(order=6, title="Kết luận", body=conclusion),
        ],
        conclusion=conclusion,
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
    text = _plain(normalize_text(question))
    return (
        _circle_equation(text)
        or _circle_external_tangents(text)
        or _diameter_inscribed_tangent(text)
        or _prism(text)
        or _right_triangle_altitude(text)
        or _right_triangle(text)
        or _triangle_area(text)
        or _circle(text)
        or _rectangle(text)
        or _volume(text)
    )
