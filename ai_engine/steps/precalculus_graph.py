"""Builder cho nhóm hàm số / đồ thị (precalculus)."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    parse_expr,
    step,
)


def _x_symbol(expr: sp.Expr) -> sp.Symbol | None:
    for symbol in expr.free_symbols:
        if symbol.name == "x":
            return symbol
    if len(expr.free_symbols) == 1:
        return next(iter(expr.free_symbols))
    return None


def _extract_function(text: str) -> sp.Expr | None:
    patterns = [
        r"y\s*=\s*([0-9A-Za-z_+\-*/^().,\s√π]+)",
        r"hàm\s+số\s+(?:y\s*=\s*)?([0-9A-Za-z_+\-*/^().,\s√π]+)",
        r"f\s*\(\s*x\s*\)\s*=\s*([0-9A-Za-z_+\-*/^().,\s√π]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            raw = match.group(1).strip(" .;:")
            raw = re.split(r"\s+(?:tại|khi|với|trên)\s+", raw)[0]
            expr = parse_expr(raw)
            if expr is not None and _x_symbol(expr) is not None:
                return expr
    return None


def _mathjs(expr: sp.Expr) -> str:
    return sp.sstr(expr).replace("**", "^")


def _graph_payload(expr: sp.Expr, points: list[tuple[float, float, str]]) -> dict:
    symbol = _x_symbol(expr)
    samples: list[list[float]] = []
    for index in range(-120, 121):
        x_value = index / 20
        try:
            y_value = float(expr.subs(symbol, x_value))
        except Exception:  # noqa: BLE001
            continue
        if abs(y_value) < 1e6:
            samples.append([round(x_value, 4), round(y_value, 4)])
    finite = [point[1] for point in samples]
    if finite:
        low, high = min(finite), max(finite)
        padding = max((high - low) * 0.15, 1.0)
        y_range = [round(low - padding, 3), round(high + padding, 3)]
    else:
        y_range = [-10, 10]
    return {
        "expression": _mathjs(expr),
        "x_range": [-6, 6],
        "y_range": y_range,
        "samples": samples,
        "points": [
            {"x": round(x_value, 4), "y": round(y_value, 4), "label": label}
            for x_value, y_value, label in points
        ],
    }


def _parabola(text: str, expr: sp.Expr) -> dict | None:
    x = _x_symbol(expr)
    if x is None:
        return None
    try:
        poly = sp.Poly(sp.expand(expr), x)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 2:
        return None
    a = sp.simplify(poly.coeff_monomial(x**2))
    b = sp.simplify(poly.coeff_monomial(x))
    c = sp.simplify(poly.coeff_monomial(1))
    if a == 0:
        return None
    vertex_x = sp.simplify(-b / (2 * a))
    vertex_y = sp.simplify(expr.subs(x, vertex_x))
    discriminant = sp.simplify(b**2 - 4 * a * c)
    roots = []
    if discriminant >= 0:
        roots = [
            sp.simplify((-b + sp.sqrt(discriminant)) / (2 * a)),
            sp.simplify((-b - sp.sqrt(discriminant)) / (2 * a)),
        ]
        roots = sorted(set(roots), key=lambda item: float(item.evalf()))
    opens_up = bool(a > 0)
    graph = _graph_payload(
        expr,
        [(float(vertex_x), float(vertex_y), "Đỉnh")]
        + [(float(root), 0.0, "Nghiệm") for root in roots],
    )
    steps = [
        step(
            order=1,
            title="Xác định dạng hàm số",
            body=(
                "Hàm số là parabol có dạng y = ax² + bx + c."
                f" Hệ số a = {nice_number(a)}, b = {nice_number(b)}, c = {nice_number(c)}."
            ),
            math=[rf"y = {latex(expr)}", rf"a = {latex(a)},\quad b = {latex(b)},\quad c = {latex(c)}"],
            concept="Hàm số bậc hai",
        ),
        step(
            order=2,
            title="Tìm toạ độ đỉnh",
            body="Hoành độ đỉnh x = −b/(2a); tung độ là giá trị hàm số tại hoành độ đó.",
            math=[
                rf"x_V = -\frac{{b}}{{2a}} = {latex(vertex_x)}",
                rf"y_V = f(x_V) = {latex(vertex_y)}",
            ],
            kind="calculate",
            concept="Đỉnh parabol",
        ),
        step(
            order=3,
            title="Xác định trục đối xứng và bề lõm",
            body=(
                f"Trục đối xứng là đường thẳng x = {nice_number(vertex_x)}. "
                + ("Vì a > 0 nên parabol bề lõm hướng lên, đỉnh là điểm cực tiểu." if opens_up else "Vì a < 0 nên parabol bề lõm hướng xuống, đỉnh là điểm cực đại.")
            ),
            math=[rf"x = {latex(vertex_x)}"],
            kind="derive",
        ),
    ]
    if discriminant > 0:
        steps.append(
            step(
                order=4,
                title="Tìm giao điểm với trục hoành",
                body=f"Phương trình y = 0 có hai nghiệm phân biệt: {nice_number(roots[0])} và {nice_number(roots[1])}.",
                math=[rf"x_1 = {latex(roots[0])},\quad x_2 = {latex(roots[1])}"],
                kind="calculate",
            )
        )
    elif discriminant == 0:
        steps.append(
            step(
                order=4,
                title="Giao điểm với trục hoành",
                body=f"Parabol tiếp xúc trục hoành tại x = {nice_number(vertex_x)}.",
                kind="derive",
            )
        )
    else:
        steps.append(
            step(
                order=4,
                title="Giao điểm với trục hoành",
                body="Vì Δ < 0 nên parabol không cắt trục hoành.",
                kind="derive",
            )
        )
    steps.append(
        step(
            order=5,
            title="Kết luận",
            body=(
                f"Đỉnh I({nice_number(vertex_x)}; {nice_number(vertex_y)}), "
                f"trục đối xứng x = {nice_number(vertex_x)}."
            ),
            kind="conclusion",
        )
    )
    return make_solution(
        topic="precalculus_graph",
        topic_label="Hàm số & đồ thị",
        title="Khảo sát hàm số bậc hai",
        steps=steps,
        conclusion=(
            f"Đỉnh I({nice_number(vertex_x)}; {nice_number(vertex_y)}), "
            f"trục đối xứng x = {nice_number(vertex_x)}."
        ),
        graph=graph,
    )


def _general_function(text: str, expr: sp.Expr) -> dict | None:
    x = _x_symbol(expr)
    if x is None:
        return None
    try:
        derivative = sp.simplify(sp.diff(expr, x))
        critical = [item for item in sp.solve(derivative, x) if item.is_real]
    except Exception:  # noqa: BLE001
        return None
    if len(critical) > 6:
        return None
    points: list[tuple[float, float, str]] = []
    for item in critical:
        try:
            y_value = float(expr.subs(x, item))
            points.append((float(item), y_value, "Cực trị"))
        except Exception:  # noqa: BLE001
            continue
    graph = _graph_payload(expr, points)
    critical_text = ", ".join(nice_number(item) for item in critical) or "không có"
    return make_solution(
        topic="precalculus_graph",
        topic_label="Hàm số & đồ thị",
        title="Khảo sát hàm số",
        steps=[
            step(
                order=1,
                title="Xác định hàm số",
                body="Cho hàm số y = f(x) và tìm các điểm đặc biệt trên đồ thị.",
                math=[rf"y = {latex(expr)}"],
                concept="Hàm số",
            ),
            step(
                order=2,
                title="Tính đạo hàm",
                body="Đạo hàm giúp tìm khoảng đồng biến/nghịch biến và cực trị.",
                math=[rf"f'({latex(x)}) = {latex(derivative)}"],
                kind="calculate",
            ),
            step(
                order=3,
                title="Tìm điểm tới hạn",
                body=f"Giải f'(x) = 0 được các điểm tới hạn: {critical_text}.",
                math=[rf"f'({latex(x)}) = 0 \Rightarrow x \in \{{{critical_text}\}}"],
                kind="derive",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Đồ thị có {len(critical)} điểm tới hạn thực. Có thể xem đồ thị minh hoạ bên cạnh.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Các điểm tới hạn thực: {critical_text}.",
        graph=graph,
    )


def build(question: str) -> dict | None:
    text = normalize_text(question)
    if not re.search(r"(?:đồ\s+thị|khảo\s+sát|parabol|hàm\s+số|đỉnh|trục\s+đối\s+xứng)", text, re.I):
        return None
    expr = _extract_function(text)
    if expr is None:
        return None
    parabola = _parabola(text, expr)
    if parabola is not None:
        return parabola
    return _general_function(text, expr)
