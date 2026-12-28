"""Builder cho nhóm đại số: phương trình, hệ phương trình, bất phương trình."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    extract_equations,
    graph_payload,
    latex,
    make_solution,
    nice_number,
    normalize_text,
    parse_equation,
    parse_expr,
    step,
    strip_instruction,
)

_INSTRUCTION_RE = re.compile(
    r"^(?:giải|tìm\s+nghiệm|tìm\s+tất\s+cả\s+các\s+nghiệm)\b.*?[::]\s*",
    re.IGNORECASE,
)


def _single_symbol(expr: sp.Expr) -> sp.Symbol | None:
    symbols = sorted(expr.free_symbols, key=str)
    if len(symbols) == 1:
        return symbols[0]
    for name in ("x", "t", "y", "z", "n"):
        symbol = sp.Symbol(name)
        if symbol in expr.free_symbols:
            return symbol
    return None


def _linear_solution(question: str, lhs: sp.Expr, rhs: sp.Expr) -> dict | None:
    symbol = _single_symbol(lhs - rhs)
    if symbol is None:
        return None
    expr = sp.expand(lhs - rhs)
    try:
        poly = sp.Poly(expr, symbol)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 1:
        return None
    a = sp.simplify(poly.coeff_monomial(symbol))
    b = sp.simplify(poly.coeff_monomial(1))
    if a == 0:
        return None
    neg_b = sp.simplify(-b)
    root = sp.simplify(neg_b / a)
    return make_solution(
        topic="algebra",
        topic_label="Đại số",
        title="Giải phương trình bậc nhất",
        steps=[
            step(
                order=1,
                title="Xác định phương trình",
                body=f"Đưa phương trình về dạng {latex(a)}{latex(symbol)} + {latex(b)} = 0.",
                math=[rf"{latex(lhs)} = {latex(rhs)}"],
                concept="Phương trình bậc nhất một ẩn",
            ),
            step(
                order=2,
                title="Chuyển vế",
                body="Chuyển hằng số sang vế phải rồi đổi dấu.",
                math=[rf"{latex(a)}{latex(symbol)} = {latex(neg_b)}"],
                kind="derive",
                hints=["ax + b = 0  ⇒  ax = −b"],
            ),
            step(
                order=3,
                title="Chia hai vế cho hệ số của ẩn",
                body=f"Chia cả hai vế cho {nice_number(a)} (khác 0).",
                math=[
                    rf"{latex(symbol)} = \frac{{{latex(neg_b)}}}{{{latex(a)}}} = {latex(root)}"
                ],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Phương trình có nghiệm duy nhất {latex(symbol)} = {nice_number(root)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Vậy {latex(symbol)} = {nice_number(root)}.",
    )


def _format_roots(roots: list[sp.Expr]) -> str:
    return ", ".join(nice_number(root) for root in roots)


def _real_roots_list(roots: list[sp.Expr]) -> list[sp.Expr]:
    result: list[sp.Expr] = []
    for root in roots:
        try:
            if root.is_real is False:
                continue
        except Exception:  # noqa: BLE001
            continue
        result.append(root)
    return result


def _quadratic_graph(
    a: sp.Expr,
    b: sp.Expr,
    c: sp.Expr,
    symbol: sp.Symbol,
    roots: list[sp.Expr],
) -> dict | None:
    """Parabol ``y = ax² + bx + c`` kèm đỉnh và các nghiệm thực."""
    if symbol.name != "x":
        return None
    expr = a * symbol**2 + b * symbol + c
    points: list[tuple[float, float, str]] = []
    try:
        vertex_x = sp.simplify(-b / (2 * a))
        vertex_y = sp.simplify(expr.subs(symbol, vertex_x))
        points.append((float(vertex_x), float(vertex_y), "Đỉnh"))
    except Exception:  # noqa: BLE001
        return None

    seen: list[float] = [point[0] for point in points]
    for root in _real_roots_list(roots):
        try:
            x_value = float(sp.N(root))
        except Exception:  # noqa: BLE001
            continue
        if any(abs(x_value - item) < 1e-9 for item in seen):
            continue
        seen.append(x_value)
        points.append((x_value, 0.0, "Nghiệm"))

    try:
        xs = [point[0] for point in points]
        span = max(max(xs) - min(xs), 4.0) * 0.9 + 2.0
        center = (max(xs) + min(xs)) / 2
        return graph_payload(expr, symbol, points, (center - span, center + span))
    except Exception:  # noqa: BLE001
        return None


def _quadratic_shortcuts(
    a: sp.Expr,
    b: sp.Expr,
    c: sp.Expr,
    symbol: sp.Symbol,
    roots: list[sp.Expr],
    delta: sp.Expr,
) -> list[str]:
    """Các mẹo nhẩm nghiệm nhanh cho phương trình bậc hai."""
    items: list[str] = []
    total = sp.simplify(a + b + c)
    if total == 0:
        items.append(
            rf"$a + b + c = 0$ nên chắc chắn có nghiệm $x = 1$; "
            rf"nghiệm còn lại $x = \dfrac{{c}}{{a}} = {latex(sp.simplify(c / a))}$."
        )
    else:
        items.append(
            rf"$a + b + c = {latex(total)} \ne 0$ nên phương trình không có nghiệm $x = 1$."
        )

    alternate = sp.simplify(a - b + c)
    if alternate == 0:
        items.append(
            rf"$a - b + c = 0$ nên có nghiệm $x = -1$; "
            rf"nghiệm còn lại $x = -\dfrac{{c}}{{a}} = {latex(sp.simplify(-c / a))}$."
        )
    else:
        items.append(
            rf"$a - b + c = {latex(alternate)} \ne 0$ nên phương trình không có nghiệm $x = -1$."
        )

    try:
        real_roots = _real_roots_list(roots)
    except Exception:  # noqa: BLE001
        real_roots = []
    if delta.is_nonnegative and real_roots:
        items.append(
            rf"Viète: $x_1 + x_2 = -\dfrac{{b}}{{a}} = {latex(sp.simplify(-b / a))}$, "
            rf"$x_1 x_2 = \dfrac{{c}}{{a}} = {latex(sp.simplify(c / a))}$."
        )
        if all(getattr(root, "is_rational", False) for root in real_roots):
            items.append(
                "Cả hai nghiệm đều hữu tỉ: tách $a\\cdot c$ thành hai thừa số có tổng bằng $b$ để nhẩm nhanh."
            )
    elif delta == 0:
        items.append("$\\Delta = 0$ nên chỉ có một nghiệm kép, không cần nhẩm hai nghiệm.")
    else:
        items.append("$\\Delta < 0$ nên không có nghiệm thực để nhẩm; hãy kiểm tra lại hệ số.")

    return items


def _quadratic_solution(question: str, lhs: sp.Expr, rhs: sp.Expr) -> dict | None:
    symbol = _single_symbol(lhs - rhs)
    if symbol is None:
        return None
    expr = sp.expand(lhs - rhs)
    try:
        poly = sp.Poly(expr, symbol)
    except Exception:  # noqa: BLE001
        return None
    degree = poly.degree()
    if degree != 2:
        return None
    a = sp.simplify(poly.coeff_monomial(symbol**2))
    b = sp.simplify(poly.coeff_monomial(symbol))
    c = sp.simplify(poly.coeff_monomial(1))
    if a == 0:
        return None
    delta = sp.simplify(b**2 - 4 * a * c)
    equation_math = rf"{latex(lhs)} = {latex(rhs)}"
    standard_math = (
        rf"{latex(a)}{latex(symbol)}^2"
        + (f" {latex(b)}{latex(symbol)}" if b != 0 else "")
        + (f" + {latex(c)}" if c != 0 else "")
        + " = 0"
    )
    steps = [
        step(
            order=1,
            title="Xác định hệ số",
            body=(
                "Đưa phương trình về dạng chuẩn "
                f"{latex(a)}{latex(symbol)}² + {latex(b)}{latex(symbol)} + {latex(c)} = 0 "
                "và đọc các hệ số."
            ),
            math=[
                equation_math,
                standard_math,
                rf"a = {latex(a)},\quad b = {latex(b)},\quad c = {latex(c)}",
            ],
            concept="Phương trình bậc hai",
            hints=["Dạng chuẩn: ax² + bx + c = 0 (a ≠ 0)"],
        ),
        step(
            order=2,
            title="Tính biệt thức Δ",
            body="Biệt thức cho biết số nghiệm của phương trình.",
            math=[
                rf"\Delta = b^2 - 4ac = ({latex(b)})^2 - 4\cdot({latex(a)})\cdot({latex(c)}) = {latex(delta)}"
            ],
            kind="calculate",
            concept="Biệt thức",
            hints=["Δ > 0: hai nghiệm phân biệt", "Δ = 0: nghiệm kép", "Δ < 0: vô nghiệm thực"],
            emphasis=[rf"({latex(b)})^2"] if b.is_negative else [],
        ),
    ]

    def _finish(
        steps_payload: list[dict],
        roots_payload: list[sp.Expr],
        conclusion_payload: str,
    ) -> dict:
        return make_solution(
            topic="algebra",
            topic_label="Đại số",
            title="Giải phương trình bậc hai",
            steps=steps_payload,
            conclusion=conclusion_payload,
            graph=_quadratic_graph(a, b, c, symbol, roots_payload),
            shortcuts=_quadratic_shortcuts(a, b, c, symbol, roots_payload, delta),
        )
    if delta.is_negative:
        asks_complex = "phức" in normalize_text(question).lower()
        if asks_complex:
            root_delta = sp.sqrt(delta)
            x1 = sp.simplify((-b + root_delta) / (2 * a))
            x2 = sp.simplify((-b - root_delta) / (2 * a))
            steps.append(
                step(
                    order=3,
                    title="Áp dụng công thức nghiệm phức",
                    body="Đề cho phép nghiệm phức nên dùng căn của số âm.",
                    math=[
                        rf"{latex(symbol)} = \frac{{-b \pm \sqrt{{\Delta}}}}{{2a}} = "
                        rf"\frac{{{latex(-b)} \pm {latex(root_delta)}}}{{{latex(2 * a)}}}"
                    ],
                    kind="calculate",
                )
            )
            steps.append(
                step(
                    order=4,
                    title="Kết luận",
                    body=f"Phương trình có hai nghiệm phức: {nice_number(x1)} và {nice_number(x2)}.",
                    kind="conclusion",
                )
            )
            return _finish(
                steps,
                [x1, x2],
                f"Vậy {latex(symbol)} = {nice_number(x1)} hoặc {latex(symbol)} = {nice_number(x2)}.",
            )
        steps.append(
            step(
                order=3,
                title="Kết luận về số nghiệm",
                body="Vì Δ < 0 nên phương trình vô nghiệm trên tập số thực.",
                math=[rf"\Delta = {latex(delta)} < 0"],
                kind="conclusion",
            )
        )
        return _finish(
            steps,
            [],
            "Phương trình vô nghiệm trên tập số thực.",
        )

    if delta == 0:
        root = sp.simplify(-b / (2 * a))
        steps.extend(
            [
                step(
                    order=3,
                    title="Áp dụng công thức nghiệm kép",
                    body="Vì Δ = 0 nên phương trình có nghiệm kép.",
                    math=[
                        rf"{latex(symbol)} = \frac{{-b}}{{2a}} = "
                        rf"\frac{{{latex(-b)}}}{{{latex(2 * a)}}} = {latex(root)}"
                    ],
                    kind="calculate",
                ),
                step(
                    order=4,
                    title="Kết luận",
                    body=f"Phương trình có nghiệm kép {latex(symbol)} = {nice_number(root)}.",
                    kind="conclusion",
                ),
            ]
        )
        return _finish(
            steps,
            [root],
            f"Phương trình có nghiệm kép {latex(symbol)} = {nice_number(root)}.",
        )

    root_delta = sp.sqrt(delta)
    x1 = sp.simplify((-b + root_delta) / (2 * a))
    x2 = sp.simplify((-b - root_delta) / (2 * a))
    # Sắp xếp nghiệm tăng dần khi so sánh được.
    try:
        roots = sorted([x1, x2], key=lambda item: float(item.evalf()))
    except Exception:  # noqa: BLE001
        roots = [x1, x2]
    steps.extend(
        [
            step(
                order=3,
                title="Áp dụng công thức nghiệm",
                body="Vì Δ > 0 nên phương trình có hai nghiệm phân biệt.",
                math=[
                    rf"{latex(symbol)}_{{1,2}} = \frac{{-b \pm \sqrt{{\Delta}}}}{{2a}} = "
                    rf"\frac{{{latex(-b)} \pm {latex(root_delta)}}}{{{latex(2 * a)}}}"
                ],
                kind="calculate",
                concept="Công thức nghiệm bậc hai",
            ),
            step(
                order=4,
                title="Tính từng nghiệm",
                body="Tính riêng hai trường hợp dấu + và dấu −.",
                math=[
                    rf"{latex(symbol)}_1 = \frac{{{latex(-b)} + {latex(root_delta)}}}{{{latex(2 * a)}}} = {latex(roots[0])}",
                    rf"{latex(symbol)}_2 = \frac{{{latex(-b)} - {latex(root_delta)}}}{{{latex(2 * a)}}} = {latex(roots[1])}",
                ],
                kind="calculate",
            ),
            step(
                order=5,
                title="Kết luận",
                body=f"Phương trình có hai nghiệm phân biệt: {_format_roots(roots)}.",
                kind="conclusion",
            ),
        ]
    )
    return _finish(
        steps,
        roots,
        f"Vậy {latex(symbol)} = {nice_number(roots[0])} hoặc {latex(symbol)} = {nice_number(roots[1])}.",
    )


def _system_solution(question: str) -> dict | None:
    equations = extract_equations(question)
    if len(equations) < 2:
        return None
    parsed: list[tuple[sp.Expr, sp.Expr]] = []
    for raw in equations[:2]:
        pair = parse_equation(raw)
        if pair is None:
            return None
        parsed.append(pair)
    exprs = [sp.expand(lhs - rhs) for lhs, rhs in parsed]
    symbols = sorted(set().union(*(expr.free_symbols for expr in exprs)), key=str)
    if len(symbols) != 2:
        return None
    first, second = symbols
    try:
        matrix, vector = sp.linear_eq_to_matrix(exprs, [first, second])
    except Exception:  # noqa: BLE001
        return None
    a1, b1 = matrix[0, 0], matrix[0, 1]
    a2, b2 = matrix[1, 0], matrix[1, 1]
    c1, c2 = vector[0], vector[1]
    determinant = sp.simplify(a1 * b2 - a2 * b1)
    if determinant == 0:
        return None  # vô nghiệm/vô số nghiệm: để model trình bày
    det_x = sp.simplify(c1 * b2 - c2 * b1)
    det_y = sp.simplify(a1 * c2 - a2 * c1)
    x_value = sp.simplify(det_x / determinant)
    y_value = sp.simplify(det_y / determinant)
    return make_solution(
        topic="algebra",
        topic_label="Đại số",
        title="Giải hệ hai phương trình bậc nhất",
        steps=[
            step(
                order=1,
                title="Viết hệ phương trình",
                body="Hệ gồm hai phương trình bậc nhất hai ẩn.",
                math=[rf"\begin{{cases}}{latex(parsed[0][0])} = {latex(parsed[0][1])}\\{latex(parsed[1][0])} = {latex(parsed[1][1])}\end{{cases}}"],
                concept="Hệ phương trình bậc nhất hai ẩn",
            ),
            step(
                order=2,
                title="Tính định thức",
                body="Dùng quy tắc Cramer để giải hệ.",
                math=[
                    rf"D = {latex(a1)}\cdot{latex(b2)} - {latex(a2)}\cdot{latex(b1)} = {latex(determinant)}"
                ],
                kind="calculate",
            ),
            step(
                order=3,
                title="Tính định thức của từng ẩn",
                body="Thay lần lượt cột hệ số của từng ẩn bằng cột hằng số.",
                math=[
                    rf"D_{{{latex(first)}}} = {latex(c1)}\cdot{latex(b2)} - {latex(c2)}\cdot{latex(b1)} = {latex(det_x)}",
                    rf"D_{{{latex(second)}}} = {latex(a1)}\cdot{latex(c2)} - {latex(a2)}\cdot{latex(c1)} = {latex(det_y)}",
                ],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=(
                    f"Vì D ≠ 0 nên hệ có nghiệm duy nhất "
                    f"({latex(first)}; {latex(second)}) = ({nice_number(x_value)}; {nice_number(y_value)})."
                ),
                kind="conclusion",
            ),
        ],
        conclusion=f"Hệ phương trình có nghiệm ({latex(first)}; {latex(second)}) = ({nice_number(x_value)}; {nice_number(y_value)}).",
    )


def _fmt_endpoint(value: sp.Expr) -> str:
    if value is sp.oo:
        return "+\infty"
    if value is -sp.oo:
        return "-\infty"
    return latex(value)


def _fmt_interval(interval: sp.Interval) -> str:
    left = "(" if interval.left_open else "["
    right = ")" if interval.right_open else "]"
    return f"{left}{_fmt_endpoint(interval.left)}; {_fmt_endpoint(interval.right)}{right}"


def _fmt_set(solution) -> str | None:
    if isinstance(solution, sp.Interval):
        return _fmt_interval(solution)
    if isinstance(solution, sp.Union):
        parts = [_fmt_set(arg) for arg in solution.args]
        return r" \cup ".join(part for part in parts if part)
    if solution is sp.S.Reals or solution is True:
        return r"\mathbb{R}"
    return None


def _inequality_solution(question: str) -> dict | None:
    text = strip_instruction(question)
    text = text.replace("\\le", "<=").replace("\\ge", ">=")
    match = re.search(
        r"([0-9A-Za-z_+\-*/^().,\s√π]+?)\s*(<=|>=|<|>)\s*([0-9A-Za-z_+\-*/^().,\s√π]+)",
        text,
    )
    if not match:
        return None
    left_raw, operator, right_raw = match.group(1), match.group(2), match.group(3)
    left_raw = re.sub(r"^(?:[a-zA-ZÀ-ỹ]+\s+)+", "", left_raw.strip())
    left = parse_expr(left_raw)
    right = parse_expr(right_raw)
    if left is None or right is None:
        return None
    expr = sp.expand(left - right)
    symbols = sorted(expr.free_symbols, key=str)
    if len(symbols) != 1:
        return None
    symbol = symbols[0]
    relation = {"<": sp.Lt, "<=": sp.Le, ">": sp.Gt, ">=": sp.Ge}[operator]
    try:
        solved = sp.solve_univariate_inequality(
            relation(expr, 0), symbol, relational=False
        )
    except Exception:  # noqa: BLE001
        return None
    solution_text = _fmt_set(solved)
    if not solution_text:
        return None
    return make_solution(
        topic="algebra",
        topic_label="Đại số",
        title="Giải bất phương trình",
        steps=[
            step(
                order=1,
                title="Viết bất phương trình",
                body="Chuyển tất cả hạng tử về một vế để so sánh với 0.",
                math=[rf"{latex(left)} {operator} {latex(right)}"],
                concept="Bất phương trình một ẩn",
            ),
            step(
                order=2,
                title="Thu gọn",
                body="Thu gọn vế trái sau khi chuyển vế.",
                math=[rf"{latex(expr)} {operator} 0"],
                kind="derive",
            ),
            step(
                order=3,
                title="Giải bất phương trình",
                body="Tìm khoảng giá trị của ẩn thoả mãn dấu bất đẳng thức.",
                math=[rf"{latex(symbol)} \in {solution_text}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Tập nghiệm của bất phương trình là {solution_text}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Tập nghiệm là {solution_text}.",
    )


def build(question: str) -> dict | None:
    text = normalize_text(question)

    # Không xử lý giá trị tuyệt đối安全地: builder có thể trả nghiệm của điều
    # kiện phụ thay cho ẩn cần tìm. Guard này nhỏ, riêng cho builder này,
    # khác ask_derived_quantity (xử lý tất cả mọi builder).
    if "|" in text:
        return None

    system = _system_solution(text)
    if system is not None:
        return system

    inequality = _inequality_solution(text)
    if inequality is not None:
        return inequality

    equations = extract_equations(text)
    if len(equations) != 1:
        return None
    pair = parse_equation(equations[0])
    if pair is None:
        return None
    lhs, rhs = pair
    quadratic = _quadratic_solution(text, lhs, rhs)
    if quadratic is not None:
        return quadratic
    return _linear_solution(text, lhs, rhs)
