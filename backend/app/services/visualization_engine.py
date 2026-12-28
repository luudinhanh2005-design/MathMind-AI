"""SymPy-based engine for Interactive Math Visualization (spec v1).

Nguyên tắc:
- Backend tính mẫu đồ thị, nghiệm, đỉnh, cực trị, giao điểm bằng SymPy.
- Không bao giờ dùng dữ liệu hình do LLM sinh; LLM (nếu có) chỉ đề xuất spec,
  sau đó phải đi qua validate/evaluate ở đây.
- Mọi lỗi parse/validate đều trả về danh sách lỗi rõ ràng, không ném ra ngoài
  cho endpoint (trừ lỗi hệ thống).
"""

from __future__ import annotations

import math
import re
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.schemas.visualization import (
    EvaluateRequest,
    EvaluateResponse,
    FromExpressionRequest,
    VisualizationExpression,
    VisualizationMarker,
    VisualizationParameter,
    VisualizationSpec,
    VisualizationValidateResponse,
    Viewport,
)

MAX_SAMPLE_POINTS = 240
MAX_IMPLICIT_GRID = 64
MAX_IMPLICIT_SEGMENTS = 480
MAX_SURFACE_GRID = 40
MAX_SURFACE_PARAM_GRID = 24
MAX_IMPLICIT3D_GRID = 18
MAX_IMPLICIT3D_TRIANGLES = 12000
MAX_EXPRESSION_LENGTH = 220
MAX_GEOMETRY3D_POINTS = 200
MAX_GEOMETRY3D_ELEMENTS = 100

# Cho phép cả ký hiệu toán phổ thông; chặn mọi ký tự có thể dẫn tới code execution.
_ALLOWED_CHARS_RE = re.compile(r"^[0-9A-Za-z_+\-*/^().,\s]+$")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_RESERVED_NAMES = {
    "x", "y", "z", "u", "v", "t", "theta", "r", "pi", "e", "E",
    "sin", "cos", "tan", "cot", "sec", "csc",
    "asin", "acos", "atan", "sinh", "cosh", "tanh",
    "sqrt", "exp", "log", "ln", "abs", "Abs",
    "floor", "ceil", "sign", "int",
}
_MAIN_VAR = {
    "explicit": "x",
    "inequality": "x",
    "parametric": "t",
    "polar": "theta",
    "implicit": "x",
}


class VisualizationError(ValueError):
    """Lỗi người dùng có thể hiển thị trực tiếp."""


def _clean_text(raw: str) -> str:
    text = str(raw or "").strip()
    text = (
        text.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("·", "*")
        .replace("÷", "/")
        .replace("π", "pi")
        .replace("θ", "theta")
        .replace("{", "(")
        .replace("}", ")")
    )
    text = re.sub(r"\bln\s*\(", "log(", text)
    return text


_MAX_LITERAL_DIGITS = 9
_MAX_CONSTANT_EXPONENT = 100.0


def _reject_unsafe_powers(text: str) -> None:
    """Chặn tháp lũy thừa / số mũ khổng lồ có thể làm SymPy treo hoặc ngốn RAM."""
    if any(len(digits) > _MAX_LITERAL_DIGITS for digits in re.findall(r"\d+", text)):
        raise VisualizationError("Biểu thức chứa số quá lớn.")
    index = 0
    while True:
        position = text.find("^", index)
        if position == -1:
            break
        cursor = position + 1
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        operand_end = cursor
        if cursor < len(text) and text[cursor] == "(":
            depth = 0
            found_end = False
            for offset in range(cursor, len(text)):
                char = text[offset]
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                    if depth == 0:
                        operand_end = offset + 1
                        found_end = True
                        break
            inside = text[cursor + 1 : max(cursor + 1, operand_end - 1)] if found_end else ""
            if "^" in inside:
                raise VisualizationError("Không hỗ trợ lũy thừa lồng nhau.")
        else:
            match = re.match(
                r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+(?:\.[0-9]+)?", text[cursor:]
            )
            token = match.group(0) if match else ""
            operand_end = cursor + len(token)
            try:
                numeric = float(token)
            except (TypeError, ValueError):
                numeric = None
            if numeric is not None and abs(numeric) > _MAX_CONSTANT_EXPONENT:
                raise VisualizationError("Số mũ quá lớn (tối đa 100).")
        lookahead = operand_end
        while lookahead < len(text) and text[lookahead].isspace():
            lookahead += 1
        if lookahead < len(text) and text[lookahead] == "^":
            raise VisualizationError("Không hỗ trợ lũy thừa lồng nhau.")
        index = position + 1


def _parse_expr(
    raw: str,
    allowed_symbols: Iterable[str],
    param_names: Iterable[str],
) -> sp.Expr:
    text = _clean_text(raw)
    if not text:
        raise VisualizationError("Biểu thức trống.")
    if len(text) > MAX_EXPRESSION_LENGTH:
        raise VisualizationError("Biểu thức quá dài.")
    if "__" in text or not _ALLOWED_CHARS_RE.match(text):
        raise VisualizationError("Biểu thức chứa ký tự không được phép.")
    _reject_unsafe_powers(text)
    # Mọi identifier phải là biến cho phép, tham số hoặc hàm toán cho phép.
    params = set(param_names)
    allowed = set(allowed_symbols) | params
    for name in _IDENT_RE.findall(text):
        if name in _RESERVED_NAMES:
            continue
        if name in allowed:
            continue
        raise VisualizationError(f"Ký hiệu không hợp lệ trong biểu thức: {name}")
    local: Dict[str, Any] = {
        "x": sp.Symbol("x", real=True),
        "y": sp.Symbol("y", real=True),
        "z": sp.Symbol("z", real=True),
        "u": sp.Symbol("u", real=True),
        "v": sp.Symbol("v", real=True),
        "t": sp.Symbol("t", real=True),
        "theta": sp.Symbol("theta", real=True),
        "r": sp.Symbol("r", real=True),
        "pi": sp.pi,
        "e": sp.E,
        "E": sp.E,
        "sin": sp.sin,
        "cos": sp.cos,
        "tan": sp.tan,
        "cot": sp.cot,
        "sec": sp.sec,
        "csc": sp.csc,
        "asin": sp.asin,
        "acos": sp.acos,
        "atan": sp.atan,
        "sinh": sp.sinh,
        "cosh": sp.cosh,
        "tanh": sp.tanh,
        "sqrt": sp.sqrt,
        "exp": sp.exp,
        "log": sp.log,
        "ln": sp.log,
        "abs": sp.Abs,
        "Abs": sp.Abs,
        "floor": sp.floor,
        "ceil": sp.ceiling,
        "sign": sp.sign,
    }
    for name in allowed:
        local.setdefault(name, sp.Symbol(name, real=True))
    global_dict: Dict[str, Any] = {"__builtins__": {}, "Integer": sp.Integer, "Float": sp.Float}
    try:
        expr = parse_expr(
            text,
            local_dict=local,
            global_dict=global_dict,
            transformations=(
                standard_transformations
                + (convert_xor, implicit_multiplication_application)
            ),
            evaluate=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise VisualizationError(f"Không đọc được biểu thức: {raw}") from exc
    if not isinstance(expr, sp.Expr):
        raise VisualizationError(f"Biểu thức không hợp lệ: {raw}")
    if expr.has(sp.I) and not expr.free_symbols:
        raise VisualizationError("Biểu thức cho kết quả phức, cần biểu thức thực.")
    unknown = {str(sym) for sym in expr.free_symbols} - allowed
    if unknown:
        raise VisualizationError(
            "Biểu thức chứa ký hiệu lạ: " + ", ".join(sorted(unknown))
        )
    return expr


def _surface_expression(raw: str) -> str:
    """Bỏ tiền tố ``z =`` hoặc ``f(x, y) =`` của biểu thức mặt 3D."""
    text = str(raw or "").strip()
    text = re.sub(
        r"^\s*(?:z|f\s*\(\s*x\s*,\s*y\s*\))\s*=\s*", "", text, flags=re.IGNORECASE
    )
    return text


def _parse_equation(
    raw: str, params: Iterable[str], variables: Sequence[str] = ("x", "y")
) -> sp.Expr:
    text = _clean_text(raw)
    symbols = set(variables)
    if text.count("=") == 1:
        left, right = text.split("=", 1)
        return _parse_expr(left, symbols, params) - _parse_expr(
            right, symbols, params
        )
    return _parse_expr(text, symbols, params)


def _param_values(
    spec: Optional[VisualizationSpec], overrides: Optional[Dict[str, float]] = None
) -> Dict[str, float]:
    values: Dict[str, float] = {}
    if spec is not None:
        for parameter in spec.parameters:
            values[parameter.name] = float(parameter.value)
    for name, value in (overrides or {}).items():
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number):
            values[name] = number
    return values


def _substitute(expr: sp.Expr, values: Dict[str, float]) -> sp.Expr:
    if not expr.free_symbols:
        return expr
    subs_map = {}
    for sym in expr.free_symbols:
        if sym.name in values:
            subs_map[sym] = values[sym.name]
    if not subs_map:
        return expr
    try:
        return sp.simplify(expr.subs(subs_map))
    except Exception:  # noqa: BLE001
        return expr.subs(subs_map)


def _compile(fn_expr: sp.Expr, symbols: Sequence[sp.Symbol]) -> Optional[Callable]:
    try:
        return sp.lambdify(symbols, fn_expr, modules="math")
    except Exception:  # noqa: BLE001
        try:
            return sp.lambdify(symbols, fn_expr, modules="numpy")
        except Exception:  # noqa: BLE001
            return None


def _call(fn: Optional[Callable], args: Sequence[float], limit: float = 1e6) -> Optional[float]:
    if fn is None:
        return None
    try:
        result = fn(*args)
        if isinstance(result, complex):
            if abs(result.imag) > 1e-9:
                return None
            result = result.real
        value = float(result)
    except Exception:  # noqa: BLE001
        return None
    if not math.isfinite(value) or abs(value) > limit:
        return None
    return value


def _format_expr(expr: sp.Expr, symbols: Sequence[sp.Symbol]) -> str:
    try:
        text = sp.sstr(expr)
    except Exception:  # noqa: BLE001
        text = "0"
    return _mathjs_text(text, symbols)


def _mathjs_text(text: str, symbols: Sequence[sp.Symbol] = ()) -> str:
    result = text.replace("**", "^")
    # sympy dùng 'Abs' / 'theta' — mathjs hiểu Abs(x) và theta trực tiếp.
    result = result.replace("log(", "log(")
    return result


def _mathjs_from_expr(expr: sp.Expr) -> str:
    """Chuyển biểu thức SymPy sang chuỗi tương thích mathjs (dùng '^')."""
    text = sp.sstr(expr)
    text = text.replace("**", "^")
    text = re.sub(r"\bAbs\(", "abs(", text)
    return text


def _split_segments(
    xs: Sequence[float],
    ys: Sequence[Optional[float]],
    max_jump: float,
    limit: float = 1e6,
) -> List[List[List[float]]]:
    segments: List[List[List[float]]] = []
    current: List[List[float]] = []
    previous: Optional[Tuple[float, float]] = None
    for x, y in zip(xs, ys):
        if y is None or not math.isfinite(y) or abs(y) > limit:
            if len(current) > 1:
                segments.append(current)
            current = []
            previous = None
            continue
        point = (float(x), float(y))
        if (
            previous is not None
            and max(abs(point[0] - previous[0]), abs(point[1] - previous[1])) > max_jump
        ):
            if len(current) > 1:
                segments.append(current)
            current = []
        current.append([round(point[0], 5), round(point[1], 5)])
        previous = point
    if len(current) > 1:
        segments.append(current)
    return segments


def _sample_explicit(
    fn: Optional[Callable],
    xmin: float,
    xmax: float,
    yspan: float,
    points: int = MAX_SAMPLE_POINTS,
) -> List[List[List[float]]]:
    if fn is None:
        return []
    xs = [xmin + (xmax - xmin) * index / points for index in range(points + 1)]
    ys = [_call(fn, (x,)) for x in xs]
    return _split_segments(xs, ys, max_jump=max(40.0, yspan * 6))


def _sample_parametric(
    fx: Optional[Callable],
    fy: Optional[Callable],
    tmin: float,
    tmax: float,
    xspan: float,
    yspan: float,
    points: int = MAX_SAMPLE_POINTS,
) -> List[List[List[float]]]:
    if fx is None or fy is None:
        return []
    segments: List[List[List[float]]] = []
    current: List[List[float]] = []
    previous: Optional[Tuple[float, float]] = None
    max_jump = max(40.0, xspan * 4, yspan * 4)
    for index in range(points + 1):
        t = tmin + (tmax - tmin) * index / points
        x = _call(fx, (t,))
        y = _call(fy, (t,))
        if x is None or y is None:
            if len(current) > 1:
                segments.append(current)
            current = []
            previous = None
            continue
        point = (x, y)
        if previous is not None and max(
            abs(point[0] - previous[0]), abs(point[1] - previous[1])
        ) > max_jump:
            if len(current) > 1:
                segments.append(current)
            current = []
        current.append([round(x, 5), round(y, 5)])
        previous = point
    if len(current) > 1:
        segments.append(current)
    return segments


def _implicit_contours(
    fn: Optional[Callable],
    viewport: Viewport,
    grid: int = MAX_IMPLICIT_GRID,
) -> List[List[List[float]]]:
    """Marching squares cho f(x,y) = 0; trả về các đoạn thẳng 2 điểm."""
    if fn is None:
        return []
    x0, x1 = viewport.x
    y0, y1 = viewport.y
    nx = grid
    ny = grid
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]
    ys = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    values: List[List[Optional[float]]] = []
    for y in ys:
        row: List[Optional[float]] = []
        for x in xs:
            row.append(_call(fn, (x, y), limit=1e12))
        values.append(row)

    def edge_point(
        xa: float, ya: float, va: Optional[float],
        xb: float, yb: float, vb: Optional[float],
    ) -> Optional[Tuple[float, float]]:
        if va is None or vb is None:
            return None
        if abs(vb - va) < 1e-15:
            return ((xa + xb) / 2, (ya + yb) / 2)
        t = -va / (vb - va)
        t = max(0.0, min(1.0, t))
        return (xa + t * (xb - xa), ya + t * (yb - ya))

    segments: List[List[List[float]]] = []

    def add(a: Optional[Tuple[float, float]], b: Optional[Tuple[float, float]]) -> None:
        if a is None or b is None or len(segments) >= MAX_IMPLICIT_SEGMENTS:
            return
        if math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9:
            return
        segments.append(
            [
                [round(a[0], 5), round(a[1], 5)],
                [round(b[0], 5), round(b[1], 5)],
            ]
        )

    for j in range(ny):
        for i in range(nx):
            v0 = values[j][i]
            v1 = values[j][i + 1]
            v2 = values[j + 1][i + 1]
            v3 = values[j + 1][i]
            if v0 is None or v1 is None or v2 is None or v3 is None:
                continue
            xa, xb = xs[i], xs[i + 1]
            ya, yb = ys[j], ys[j + 1]
            crossings: List[Optional[Tuple[float, float]]] = []
            if (v0 < 0) != (v1 < 0):
                crossings.append(edge_point(xa, ya, v0, xb, ya, v1))
            if (v1 < 0) != (v2 < 0):
                crossings.append(edge_point(xb, ya, v1, xb, yb, v2))
            if (v2 < 0) != (v3 < 0):
                crossings.append(edge_point(xb, yb, v2, xa, yb, v3))
            if (v3 < 0) != (v0 < 0):
                crossings.append(edge_point(xa, yb, v3, xa, ya, v0))
            crossings = [point for point in crossings if point is not None]
            if len(crossings) == 2:
                add(crossings[0], crossings[1])
            elif len(crossings) == 4:
                add(crossings[0], crossings[1])
                add(crossings[2], crossings[3])
    return segments


def _sample_surface(
    expression: VisualizationExpression,
    params: Dict[str, float],
    viewport: Viewport,
) -> List[List[List[float]]]:
    """Lưới mặt z = f(x, y): tối đa (MAX_SURFACE_GRID+1) x (MAX_SURFACE_GRID+1) điểm."""
    try:
        text = _surface_expression(expression.expression)
        expr = _parse_expr(text, {"x", "y"}, params.keys())
        expr = _substitute(expr, params)
        fn = _compile(expr, [sp.Symbol("x", real=True), sp.Symbol("y", real=True)])
        if fn is None:
            return []
        x0, x1 = viewport.x
        y0, y1 = viewport.y
        grid = MAX_SURFACE_GRID
        rows: List[List[List[float]]] = []
        for j in range(grid + 1):
            y = y0 + (y1 - y0) * j / grid
            row: List[List[float]] = []
            for i in range(grid + 1):
                x = x0 + (x1 - x0) * i / grid
                z = _call(fn, (x, y), limit=1e5)
                if z is None or not math.isfinite(z):
                    z = 0.0
                row.append([round(x, 5), round(y, 5), round(z, 5)])
            rows.append(row)
        return rows
    except VisualizationError:
        return []
    except Exception:  # noqa: BLE001
        return []


def _sample_parametric_surface(
    expression: VisualizationExpression,
    params: Dict[str, float],
    viewport: Viewport,
) -> List[List[List[float]]]:
    """Lưới mặt tham số (x(u, v), y(u, v), z(u, v))."""
    try:
        expr_x = _parse_expr(expression.x_expression, {"u", "v"}, params.keys())
        expr_y = _parse_expr(expression.y_expression, {"u", "v"}, params.keys())
        expr_z = _parse_expr(expression.z_expression, {"u", "v"}, params.keys())
        fx = _compile(_substitute(expr_x, params), [sp.Symbol("u", real=True), sp.Symbol("v", real=True)])
        fy = _compile(_substitute(expr_y, params), [sp.Symbol("u", real=True), sp.Symbol("v", real=True)])
        fz = _compile(_substitute(expr_z, params), [sp.Symbol("u", real=True), sp.Symbol("v", real=True)])
        if fx is None or fy is None or fz is None:
            return []
        u0, u1 = expression.u_range or (0.0, 2 * math.pi)
        v0, v1 = expression.v_range or (0.0, 2 * math.pi)
        if not (u1 > u0) or not (v1 > v0):
            return []
        grid = MAX_SURFACE_PARAM_GRID
        rows: List[List[List[float]]] = []
        for j in range(grid + 1):
            v = v0 + (v1 - v0) * j / grid
            row: List[List[float]] = []
            for i in range(grid + 1):
                u = u0 + (u1 - u0) * i / grid
                x = _call(fx, (u, v), limit=1e5)
                y = _call(fy, (u, v), limit=1e5)
                z = _call(fz, (u, v), limit=1e5)
                if x is None or y is None or z is None:
                    x = x if x is not None else 0.0
                    y = y if y is not None else 0.0
                    z = z if z is not None else 0.0
                row.append([round(x, 5), round(y, 5), round(z, 5)])
            rows.append(row)
        return rows
    except VisualizationError:
        return []
    except Exception:  # noqa: BLE001
        return []


def _sample_curve3d(
    expression: VisualizationExpression,
    params: Dict[str, float],
) -> List[List[List[float]]]:
    """Đường cong 3D (x(t), y(t), z(t)); trả về các đoạn liền mạch."""
    try:
        t_sym = sp.Symbol("t", real=True)
        exprs = []
        for raw in (expression.x_expression, expression.y_expression, expression.z_expression):
            exprs.append(_substitute(_parse_expr(raw, {"t"}, params.keys()), params))
        fns = [_compile(item, [t_sym]) for item in exprs]
        if any(fn is None for fn in fns):
            return []
        t0, t1 = expression.t_range or (0.0, 2 * math.pi)
        if not (t1 > t0):
            return []
        points_count = MAX_SAMPLE_POINTS
        segments: List[List[List[float]]] = []
        current: List[List[float]] = []
        previous: Optional[Tuple[float, float, float]] = None
        max_jump = 100.0
        for index in range(points_count + 1):
            t = t0 + (t1 - t0) * index / points_count
            x = _call(fns[0], (t,), limit=1e5)
            y = _call(fns[1], (t,), limit=1e5)
            z = _call(fns[2], (t,), limit=1e5)
            if x is None or y is None or z is None:
                if len(current) > 1:
                    segments.append(current)
                current = []
                previous = None
                continue
            point = (x, y, z)
            if previous is not None and max(
                abs(point[0] - previous[0]),
                abs(point[1] - previous[1]),
                abs(point[2] - previous[2]),
            ) > max_jump:
                if len(current) > 1:
                    segments.append(current)
                current = []
            current.append([round(x, 5), round(y, 5), round(z, 5)])
            previous = point
        if len(current) > 1:
            segments.append(current)
        return segments
    except VisualizationError:
        return []
    except Exception:  # noqa: BLE001
        return []


def _sample_implicit_surface(
    expression: VisualizationExpression,
    params: Dict[str, float],
    viewport: Viewport,
) -> List[List[List[float]]]:
    """Mặt ẩn f(x, y, z) = 0 bằng marching tetrahedra.

    Trả về danh sách tam giác, mỗi tam giác là 3 điểm [x, y, z].
    """
    try:
        expr = _parse_equation(expression.expression, params.keys(), ("x", "y", "z"))
        expr = _substitute(expr, params)
        syms = [
            sp.Symbol("x", real=True),
            sp.Symbol("y", real=True),
            sp.Symbol("z", real=True),
        ]
        fn = _compile(expr, syms)
        if fn is None:
            return []
        x0, x1 = viewport.x
        y0, y1 = viewport.y
        z0, z1 = expression.domain or (-4.0, 4.0)
        if not (x1 > x0 and y1 > y0 and z1 > z0):
            return []
        grid = MAX_IMPLICIT3D_GRID
        xs = [x0 + (x1 - x0) * i / grid for i in range(grid + 1)]
        ys = [y0 + (y1 - y0) * j / grid for j in range(grid + 1)]
        zs = [z0 + (z1 - z0) * k / grid for k in range(grid + 1)]
        values: List[List[List[Optional[float]]]] = []
        for k in range(grid + 1):
            plane: List[List[Optional[float]]] = []
            for j in range(grid + 1):
                row: List[Optional[float]] = []
                for i in range(grid + 1):
                    row.append(_call(fn, (xs[i], ys[j], zs[k]), limit=1e12))
                plane.append(row)
            values.append(plane)

        # 6 tứ diện trong một ô lập phương, chỉ số góc = i + 2*j + 4*k.
        tetrahedra = (
            (0, 1, 3, 7),
            (0, 1, 5, 7),
            (0, 2, 3, 7),
            (0, 2, 6, 7),
            (0, 4, 5, 7),
            (0, 4, 6, 7),
        )
        triangles: List[List[List[float]]] = []

        def interp(
            pa: Tuple[float, float, float], va: float,
            pb: Tuple[float, float, float], vb: float,
        ) -> List[float]:
            denom = va - vb
            t = 0.5 if abs(denom) < 1e-15 else va / denom
            t = max(0.0, min(1.0, t))
            return [
                round(pa[0] + t * (pb[0] - pa[0]), 4),
                round(pa[1] + t * (pb[1] - pa[1]), 4),
                round(pa[2] + t * (pb[2] - pa[2]), 4),
            ]

        for k in range(grid):
            for j in range(grid):
                for i in range(grid):
                    if len(triangles) >= MAX_IMPLICIT3D_TRIANGLES:
                        return triangles
                    corner_xyz: List[Tuple[float, float, float]] = []
                    corner_val: List[float] = []
                    ok = True
                    for c in range(8):
                        ci = c & 1
                        cj = (c >> 1) & 1
                        ck = (c >> 2) & 1
                        value = values[k + ck][j + cj][i + ci]
                        if value is None:
                            ok = False
                            break
                        corner_xyz.append((xs[i + ci], ys[j + cj], zs[k + ck]))
                        corner_val.append(value)
                    if not ok:
                        continue
                    for tet in tetrahedra:
                        pts = [corner_xyz[c] for c in tet]
                        vals = [corner_val[c] for c in tet]
                        inside = [v < 0 for v in vals]
                        count = sum(1 for flag in inside if flag)
                        if count == 0 or count == 4:
                            continue
                        edges: List[Tuple[int, int]] = []
                        if count == 1:
                            a = inside.index(True)
                            for b in range(4):
                                if b != a:
                                    edges.extend([(a, b)])
                            cut = [interp(pts[a], vals[a], pts[b], vals[b]) for a, b in edges]
                            if len(cut) == 3:
                                triangles.append(cut)
                        elif count == 3:
                            a = inside.index(False)
                            for b in range(4):
                                if b != a:
                                    edges.extend([(a, b)])
                            cut = [interp(pts[a], vals[a], pts[b], vals[b]) for a, b in edges]
                            if len(cut) == 3:
                                triangles.append(cut)
                        else:
                            ins = [idx for idx in range(4) if inside[idx]]
                            outs = [idx for idx in range(4) if not inside[idx]]
                            a, b = ins[0], ins[1]
                            c, d = outs[0], outs[1]
                            ac = interp(pts[a], vals[a], pts[c], vals[c])
                            ad = interp(pts[a], vals[a], pts[d], vals[d])
                            bc = interp(pts[b], vals[b], pts[c], vals[c])
                            bd = interp(pts[b], vals[b], pts[d], vals[d])
                            triangles.append([ac, ad, bd])
                            triangles.append([ac, bd, bc])
                        if len(triangles) >= MAX_IMPLICIT3D_TRIANGLES:
                            return triangles
        return triangles
    except VisualizationError:
        return []
    except Exception:  # noqa: BLE001
        return []


def _samples_for_expression(
    expression: VisualizationExpression,
    params: Dict[str, float],
    viewport: Viewport,
) -> List[List[List[float]]]:
    xspan = viewport.x[1] - viewport.x[0]
    yspan = viewport.y[1] - viewport.y[0]
    try:
        if expression.kind in ("explicit", "inequality"):
            expr = _parse_expr(expression.expression, {"x"}, params.keys())
            expr = _substitute(expr, params)
            fn = _compile(expr, [sp.Symbol("x", real=True)])
            xmin, xmax = viewport.x
            if expression.domain:
                xmin = max(xmin, expression.domain[0])
                xmax = min(xmax, expression.domain[1])
            if xmax <= xmin:
                return []
            return _sample_explicit(fn, xmin, xmax, yspan)
        if expression.kind == "parametric":
            ex = _parse_expr(expression.x_expression or expression.expression, {"t"}, params.keys())
            ey = _parse_expr(expression.y_expression, {"t"}, params.keys())
            ex = _substitute(ex, params)
            ey = _substitute(ey, params)
            t_sym = sp.Symbol("t", real=True)
            tmin, tmax = expression.t_range or (0.0, 2 * math.pi)
            if tmax <= tmin:
                return []
            return _sample_parametric(
                _compile(ex, [t_sym]),
                _compile(ey, [t_sym]),
                tmin,
                tmax,
                xspan,
                yspan,
            )
        if expression.kind == "polar":
            expr = _parse_expr(expression.expression, {"theta"}, params.keys())
            expr = _substitute(expr, params)
            th = sp.Symbol("theta", real=True)
            theta_min, theta_max = expression.theta_range or (0.0, 2 * math.pi)
            if theta_max <= theta_min:
                return []
            r_expr = expr
            x_expr = r_expr * sp.cos(th)
            y_expr = r_expr * sp.sin(th)
            return _sample_parametric(
                _compile(x_expr, [th]),
                _compile(y_expr, [th]),
                theta_min,
                theta_max,
                xspan,
                yspan,
            )
        if expression.kind == "implicit":
            expr = _parse_equation(expression.expression, params.keys())
            expr = _substitute(expr, params)
            x_sym = sp.Symbol("x", real=True)
            y_sym = sp.Symbol("y", real=True)
            return _implicit_contours(_compile(expr, [x_sym, y_sym]), viewport)
    except VisualizationError:
        return []
    except Exception:  # noqa: BLE001
        return []
    return []


# ---------------------------------------------------------------------------
# Phân tích (nghiệm, đỉnh, cực trị, giao điểm) — số học ổn định, không gọi LLM
# ---------------------------------------------------------------------------


def _bisect(fn: Callable[[float], Optional[float]], a: float, b: float) -> Optional[float]:
    fa = fn(a)
    fb = fn(b)
    if fa is None or fb is None:
        return None
    if fa == 0:
        return a
    if fb == 0:
        return b
    if fa * fb > 0:
        return None
    for _ in range(64):
        mid = (a + b) / 2
        fm = fn(mid)
        if fm is None:
            return None
        if abs(fm) < 1e-12 or abs(b - a) < 1e-10:
            return mid
        if fa * fm < 0:
            b, fb = mid, fm
        else:
            a, fa = mid, fm
    return (a + b) / 2


def _numeric_roots(
    fn: Callable[[float], Optional[float]],
    xmin: float,
    xmax: float,
    points: int = 520,
) -> List[float]:
    found: List[float] = []
    xs = [xmin + (xmax - xmin) * index / points for index in range(points + 1)]
    values = [fn(x) for x in xs]
    tolerance = max(1e-7, (xmax - xmin) * 1e-7)
    for index, value in enumerate(values):
        if value is None:
            continue
        if abs(value) < 1e-9:
            found.append(xs[index])
            continue
        if index + 1 < len(values) and values[index + 1] is not None:
            nxt = values[index + 1]
            if value * nxt < 0:
                root = _bisect(fn, xs[index], xs[index + 1])
                if root is not None:
                    found.append(root)
    deduped: List[float] = []
    for root in sorted(found):
        if not math.isfinite(root):
            continue
        if not deduped or abs(root - deduped[-1]) > tolerance:
            deduped.append(root)
    return deduped


def _polynomial_roots(expr: sp.Expr, x: sp.Symbol) -> Optional[List[float]]:
    """Nghiệm thực chính xác/nhanh cho đa thức bậc thấp; None nếu không phải đa thức."""
    try:
        poly = sp.Poly(sp.expand(expr), x)
    except Exception:  # noqa: BLE001
        return None
    degree = poly.degree()
    if degree <= 0:
        return []
    try:
        if degree == 1:
            a = float(poly.coeff_monomial(x))
            b = float(poly.coeff_monomial(1))
            return [-b / a] if a != 0 else []
        if degree == 2:
            a = float(poly.coeff_monomial(x**2))
            b = float(poly.coeff_monomial(x))
            c = float(poly.coeff_monomial(1))
            disc = b * b - 4 * a * c
            if a == 0:
                return []
            if disc < -1e-10:
                return []
            disc = max(disc, 0.0)
            sqrt_disc = math.sqrt(disc)
            return sorted({(-b - sqrt_disc) / (2 * a), (-b + sqrt_disc) / (2 * a)})
        if degree <= 8:
            roots = sp.nroots(poly, n=15, maxsteps=120)
            result: List[float] = []
            for root in roots:
                try:
                    value = complex(root)
                except Exception:  # noqa: BLE001
                    continue
                if abs(value.imag) < 1e-7:
                    result.append(float(value.real))
            return sorted(result)
    except Exception:  # noqa: BLE001
        return None
    return None


def _numeric_extrema(
    fn: Callable[[float], Optional[float]],
    derivative: Callable[[float], Optional[float]],
    xmin: float,
    xmax: float,
) -> List[Dict[str, Any]]:
    roots = _numeric_roots(derivative, xmin, xmax, points=380)
    result: List[Dict[str, Any]] = []
    for x in roots:
        y = fn(x)
        if y is None:
            continue
        left = fn(x - 1e-3)
        right = fn(x + 1e-3)
        if left is None or right is None:
            continue
        if y >= left and y >= right:
            result.append({"x": round(x, 5), "y": round(y, 5), "type": "max"})
        elif y <= left and y <= right:
            result.append({"x": round(x, 5), "y": round(y, 5), "type": "min"})
    return result


def _round_point(value: float) -> float:
    if abs(value) < 1e-10:
        return 0.0
    return round(float(value), 5)


def _analyze_graph(
    spec: VisualizationSpec,
    params: Dict[str, float],
) -> Tuple[List[VisualizationMarker], Dict[str, Any]]:
    markers: List[VisualizationMarker] = []
    analysis: Dict[str, Any] = {}
    explicit_exprs: List[Tuple[VisualizationExpression, sp.Expr]] = []
    x_sym = sp.Symbol("x", real=True)
    for expression in spec.expressions:
        if not expression.visible:
            continue
        if expression.kind == "inequality":
            try:
                expr = _parse_expr(expression.expression, {"x"}, params.keys())
                explicit_exprs.append((expression, _substitute(expr, params)))
            except VisualizationError:
                continue
            continue
        if expression.kind != "explicit":
            continue
        try:
            expr = _parse_expr(expression.expression, {"x"}, params.keys())
            expr = _substitute(expr, params)
            explicit_exprs.append((expression, expr))
        except VisualizationError:
            continue

    if not explicit_exprs:
        return markers, analysis

    first_expr_def, first_expr = explicit_exprs[0]
    xmin, xmax = spec.viewport.x
    fn_expr = sp.simplify(first_expr)
    fn = _compile(fn_expr, [x_sym])
    fn_scalar = lambda x: _call(fn, (x,))

    try:
        poly = sp.Poly(sp.expand(fn_expr), x_sym)
        is_poly = True
        degree = int(poly.degree())
    except Exception:  # noqa: BLE001
        poly = None
        is_poly = False
        degree = -1

    roots: List[float] = []
    if is_poly:
        poly_roots = _polynomial_roots(fn_expr, x_sym)
        if poly_roots is not None:
            roots = [root for root in poly_roots if math.isfinite(root)]
        else:
            roots = _numeric_roots(fn_scalar, xmin, xmax)
    else:
        roots = _numeric_roots(fn_scalar, xmin, xmax)
    roots_in_view = sorted(
        {_round_point(root) for root in roots if xmin - 1e-6 <= root <= xmax + 1e-6}
    )
    for root in roots_in_view:
        y_value = fn_scalar(root)
        markers.append(
            VisualizationMarker(
                x=root,
                y=_round_point(y_value if y_value is not None and abs(y_value) < 1e-4 else 0.0),
                label="Nghiệm",
                kind="root",
                color="#dc2626",
            )
        )

    vertex: Optional[Dict[str, float]] = None
    if is_poly and degree == 2:
        try:
            a = float(poly.coeff_monomial(x_sym**2))
            b = float(poly.coeff_monomial(x_sym))
            c = float(poly.coeff_monomial(1))
            if a != 0:
                vx = -b / (2 * a)
                vy = fn_scalar(vx)
                if vy is not None:
                    vertex = {"x": _round_point(vx), "y": _round_point(vy)}
                    markers.append(
                        VisualizationMarker(
                            x=vertex["x"],
                            y=vertex["y"],
                            label="Đỉnh",
                            kind="vertex",
                            color="#7c3aed",
                        )
                    )
        except Exception:  # noqa: BLE001
            vertex = None

    y_intercept: Optional[Dict[str, float]] = None
    try:
        zero_value = fn_scalar(0.0)
        if zero_value is not None:
            y_intercept = {"x": 0.0, "y": _round_point(zero_value)}
            markers.append(
                VisualizationMarker(
                    x=0.0,
                    y=y_intercept["y"],
                    label="Giao Oy",
                    kind="intercept",
                    color="#0891b2",
                )
            )
    except Exception:  # noqa: BLE001
        y_intercept = None

    extrema: List[Dict[str, Any]] = []
    try:
        derivative = sp.diff(fn_expr, x_sym)
        derivative_text = _mathjs_from_expr(derivative)
        derivative_fn = _compile(derivative, [x_sym])
        if not (is_poly and degree == 2):
            extrema = _numeric_extrema(
                fn_scalar, lambda x: _call(derivative_fn, (x,)), xmin, xmax
            )
            # Bỏ cực trị trùng đỉnh (nếu có) hoặc trùng nghiệm kép.
            for item in extrema:
                if vertex and abs(item["x"] - vertex["x"]) < 1e-3:
                    continue
                label = "Cực đại" if item["type"] == "max" else "Cực tiểu"
                markers.append(
                    VisualizationMarker(
                        x=item["x"],
                        y=item["y"],
                        label=label,
                        kind=item["type"],
                        color="#9333ea" if item["type"] == "max" else "#0d9488",
                    )
                )
    except Exception:  # noqa: BLE001
        derivative_text = ""

    intersections: List[Dict[str, float]] = []
    if len(explicit_exprs) > 1:
        for other_def, other_expr in explicit_exprs[1:]:
            if not other_def.visible:
                continue
            try:
                diff_expr = sp.simplify(fn_expr - other_expr)
                diff_fn = _compile(diff_expr, [x_sym])
                other_fn = _compile(other_expr, [x_sym])
                diff_scalar = lambda x: _call(diff_fn, (x,))
                diff_poly = _polynomial_roots(diff_expr, x_sym)
                if diff_poly is not None:
                    candidates = diff_poly
                else:
                    candidates = _numeric_roots(diff_scalar, xmin, xmax, points=420)
                seen = set()
                for root in sorted(candidates):
                    if not (xmin - 1e-6 <= root <= xmax + 1e-6):
                        continue
                    rx = _round_point(root)
                    if rx in seen:
                        continue
                    ry_first = fn_scalar(root)
                    ry_second = _call(other_fn, (root,))
                    if ry_first is None or ry_second is None:
                        continue
                    if abs(ry_first - ry_second) > 1e-3:
                        continue
                    seen.add(rx)
                    intersections.append({"x": rx, "y": _round_point((ry_first + ry_second) / 2)})
                    markers.append(
                        VisualizationMarker(
                            x=rx,
                            y=_round_point((ry_first + ry_second) / 2),
                            label="Giao điểm",
                            kind="intersection",
                            color="#ea580c",
                        )
                    )
            except Exception:  # noqa: BLE001
                continue

    analysis = {
        "variable": "x",
        "expression": _mathjs_from_expr(fn_expr),
        "derivative": derivative_text,
        "roots": [{"x": root, "y": 0.0} for root in roots_in_view],
        "vertex": vertex,
        "y_intercept": y_intercept,
        "extrema": extrema,
        "intersections": intersections,
        "verified_by": "sympy",
        "is_polynomial": is_poly,
    }
    return markers, analysis


AUTO_MARKER_KINDS = {
    "root",
    "vertex",
    "intercept",
    "intersection",
    "max",
    "min",
}


def _is_auto_marker(marker: VisualizationMarker) -> bool:
    if marker.step_id:
        return False
    if marker.kind in AUTO_MARKER_KINDS:
        return True
    return marker.label in {"Nghiệm", "Đỉnh", "Giao Oy", "Giao điểm", "Cực đại", "Cực tiểu"}


def _dedupe_markers(markers: Sequence[VisualizationMarker]) -> List[VisualizationMarker]:
    seen: set = set()
    result: List[VisualizationMarker] = []
    for marker in markers:
        if not (math.isfinite(marker.x) and math.isfinite(marker.y)):
            continue
        key = (
            marker.kind,
            round(marker.x, 3),
            round(marker.y, 3),
            marker.label,
            marker.step_id or "",
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(marker)
    return result[:48]


def _surface_markers(
    spec: VisualizationSpec, params: Dict[str, float]
) -> List[VisualizationMarker]:
    """Gắn cao độ z cho marker 3D tối giản: z = f(x, y) của biểu thức đầu tiên."""
    if not spec.markers or not spec.expressions:
        return []
    try:
        text = _surface_expression(spec.expressions[0].expression)
        expr = _substitute(_parse_expr(text, {"x", "y"}, params.keys()), params)
        fn = _compile(expr, [sp.Symbol("x", real=True), sp.Symbol("y", real=True)])
    except VisualizationError:
        fn = None
    markers: List[VisualizationMarker] = []
    for marker in spec.markers:
        z = marker.z
        if z is None and fn is not None:
            z = _call(fn, (marker.x, marker.y), limit=1e5)
        if not math.isfinite(marker.x) or not math.isfinite(marker.y):
            continue
        if z is not None and not math.isfinite(z):
            z = None
        markers.append(marker.model_copy(update={"z": round(z, 5) if z is not None else None}))
    return markers


# ---------------------------------------------------------------------------
# Hình khối 3D (geometry3d)
# ---------------------------------------------------------------------------

_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_GEOMETRY3D_POINT_ELEMENTS = {"segment", "line", "ray", "vector"}
_GEOMETRY3D_SHAPES = {"sphere", "cylinder", "cone", "box"}
_GEOMETRY3D_TYPES = (
    _GEOMETRY3D_POINT_ELEMENTS
    | _GEOMETRY3D_SHAPES
    | {"polygon", "polyhedron", "label"}
)


def _is_finite_number(value: Any) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _vec3(value: Any) -> Optional[Tuple[float, float, float]]:
    if (
        isinstance(value, (list, tuple))
        and len(value) == 3
        and all(_is_finite_number(item) for item in value)
    ):
        return (float(value[0]), float(value[1]), float(value[2]))
    return None


def _validate_geometry3d(geometry: Any) -> List[str]:
    errors: List[str] = []
    if not isinstance(geometry, dict):
        return ["Hình khối 3D thiếu dữ liệu geometry."]

    points = geometry.get("points", [])
    if not isinstance(points, list):
        return ["Danh sách điểm của hình khối 3D không hợp lệ."]
    raw_elements = geometry.get("elements", [])
    if not isinstance(raw_elements, list):
        return ["Danh sách phần tử của hình khối 3D không hợp lệ."]
    if not points and not raw_elements:
        return ["Hình khối 3D cần ít nhất một điểm hoặc một phần tử."]
    if len(points) > MAX_GEOMETRY3D_POINTS:
        errors.append(f"Hình khối 3D tối đa {MAX_GEOMETRY3D_POINTS} điểm.")

    point_map: Dict[str, Dict[str, Any]] = {}
    for index, point in enumerate(points[:MAX_GEOMETRY3D_POINTS]):
        if not isinstance(point, dict):
            errors.append(f"Điểm thứ {index + 1} của hình khối 3D không hợp lệ.")
            continue
        valid = True
        for key in ("x", "y", "z"):
            if not _is_finite_number(point.get(key)):
                errors.append(f"Điểm thứ {index + 1} thiếu toạ độ {key} hợp lệ.")
                valid = False
                break
        if not valid:
            continue
        for key in ("x", "y", "z"):
            if abs(float(point[key])) > 1000:
                errors.append(f"Toạ độ điểm thứ {index + 1} vượt quá giới hạn cho phép.")
                valid = False
                break
        if not valid:
            continue
        color = point.get("color")
        if color is not None and not (
            isinstance(color, str) and _HEX_COLOR_RE.match(color)
        ):
            errors.append(f"Màu điểm thứ {index + 1} không hợp lệ.")
        point_id = str(point.get("id") or index)
        if point_id in point_map:
            errors.append(f"Mã điểm bị trùng trong hình khối 3D: {point_id}.")
            continue
        point_map[point_id] = point
        if not point.get("id"):
            point_map[str(index)] = point

    elements = geometry.get("elements", [])
    if not isinstance(elements, list):
        return errors + ["Danh sách phần tử của hình khối 3D không hợp lệ."]
    if len(elements) > MAX_GEOMETRY3D_ELEMENTS:
        errors.append(f"Hình khối 3D tối đa {MAX_GEOMETRY3D_ELEMENTS} phần tử.")

    def resolve_point(ref: Any) -> Optional[Dict[str, Any]]:
        if isinstance(ref, bool):
            return None
        if isinstance(ref, (str, int)):
            return point_map.get(str(ref))
        return None

    def resolve_center(element: Dict[str, Any]) -> Optional[Tuple[float, float, float]]:
        center = element.get("center")
        if isinstance(center, (str, int)) and not isinstance(center, bool):
            point = point_map.get(str(center))
            if point is None:
                return None
            return (float(point["x"]), float(point["y"]), float(point["z"]))
        return _vec3(center)

    for index, element in enumerate(elements[:MAX_GEOMETRY3D_ELEMENTS]):
        label = f"Phần tử thứ {index + 1}"
        if not isinstance(element, dict):
            errors.append(f"{label} của hình khối 3D không hợp lệ.")
            continue
        etype = str(element.get("type") or "")
        if etype not in _GEOMETRY3D_TYPES:
            errors.append(f"{label}: loại hình 3D không hỗ trợ ({etype or 'trống'}).")
            continue
        color = element.get("color")
        if color is not None and not (
            isinstance(color, str) and _HEX_COLOR_RE.match(color)
        ):
            errors.append(f"{label}: màu không hợp lệ.")

        if etype in _GEOMETRY3D_POINT_ELEMENTS or etype == "polygon":
            ids = element.get("pointIds")
            if not isinstance(ids, list) or any(isinstance(item, bool) for item in ids):
                errors.append(f"{label}: thiếu danh sách pointIds.")
                continue
            if etype == "polygon" and len(ids) < 3:
                errors.append(f"{label}: đa giác cần ít nhất 3 điểm.")
                continue
            if etype != "polygon" and len(ids) != 2:
                errors.append(f"{label}: {etype} cần đúng 2 điểm.")
                continue
            missing = [str(item) for item in ids if resolve_point(item) is None]
            if missing:
                errors.append(f"{label}: không tìm thấy điểm {', '.join(missing)}.")
        elif etype == "polyhedron":
            faces = element.get("faces")
            if not isinstance(faces, list) or not faces or len(faces) > 64:
                errors.append(f"{label}: khối đa diện cần danh sách mặt hợp lệ.")
                continue
            for face_index, face in enumerate(faces):
                if not isinstance(face, list) or len(face) < 3:
                    errors.append(f"{label}: mặt thứ {face_index + 1} cần ít nhất 3 điểm.")
                    continue
                missing = [str(item) for item in face if resolve_point(item) is None]
                if missing:
                    errors.append(
                        f"{label}: mặt thứ {face_index + 1} không tìm thấy điểm {', '.join(missing)}."
                    )
        elif etype in {"sphere", "cylinder", "cone"}:
            if resolve_center(element) is None:
                errors.append(f"{label}: thiếu tâm hợp lệ cho {etype}.")
            radius = element.get("radius")
            if not _is_finite_number(radius) or not (0 < float(radius) <= 100):
                errors.append(f"{label}: bán kính phải nằm trong khoảng (0; 100].")
            if etype in {"cylinder", "cone"}:
                height = element.get("height")
                if not _is_finite_number(height) or not (0 < float(height) <= 100):
                    errors.append(f"{label}: chiều cao phải nằm trong khoảng (0; 100].")
        elif etype == "box":
            if resolve_center(element) is None:
                errors.append(f"{label}: thiếu tâm hợp lệ cho hình hộp.")
            size = _vec3(element.get("size"))
            if size is None or any(not (0 < item <= 100) for item in size):
                errors.append(f"{label}: kích thước hình hộp không hợp lệ.")
        elif etype == "label":
            text = element.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > 80:
                errors.append(f"{label}: nhãn phải có nội dung (tối đa 80 ký tự).")
            position = _vec3(element.get("position"))
            point_ref = element.get("pointId")
            if position is None and resolve_point(point_ref) is None:
                errors.append(f"{label}: nhãn cần position hoặc pointId hợp lệ.")
    return errors


def _geometry3d_analysis(spec: VisualizationSpec) -> Dict[str, Any]:
    geometry = spec.geometry if isinstance(spec.geometry, dict) else {}
    points = geometry.get("points") or []
    elements = geometry.get("elements") or []
    xs: List[float] = []
    ys: List[float] = []
    zs: List[float] = []
    valid_points = 0
    for point in points:
        if not isinstance(point, dict):
            continue
        if not all(_is_finite_number(point.get(key)) for key in ("x", "y", "z")):
            continue
        valid_points += 1
        xs.append(float(point["x"]))
        ys.append(float(point["y"]))
        zs.append(float(point["z"]))
    bounds: Dict[str, Any] = {}
    if xs:
        bounds = {
            "x": [round(min(xs), 4), round(max(xs), 4)],
            "y": [round(min(ys), 4), round(max(ys), 4)],
            "z": [round(min(zs), 4), round(max(zs), 4)],
        }
    return {
        "verified_by": "geometry3d",
        "dimension": 3,
        "point_count": valid_points,
        "element_count": len(elements) if isinstance(elements, list) else 0,
        "bounds": bounds,
    }


# ---------------------------------------------------------------------------
# Validate / evaluate
# ---------------------------------------------------------------------------


def validate_spec(spec: VisualizationSpec) -> List[str]:
    errors: List[str] = []
    if not spec.expressions and spec.kind in ("graph2d", "graph3d"):
        errors.append("Cần ít nhất một biểu thức cho hình.")
    if len(spec.expressions) > 8:
        errors.append("Tối đa 8 biểu thức mỗi hình.")
    ids = [expression.id for expression in spec.expressions]
    if len(ids) != len(set(ids)):
        errors.append("Mã biểu thức bị trùng.")
    param_names = [parameter.name for parameter in spec.parameters]
    if len(param_names) != len(set(param_names)):
        errors.append("Tên tham số bị trùng.")
    for parameter in spec.parameters:
        if parameter.name in _RESERVED_NAMES:
            errors.append(f"Tham số không được trùng ký hiệu hệ thống: {parameter.name}")
        if not (parameter.min < parameter.max):
            errors.append(f"Khoảng giá trị tham số {parameter.name} không hợp lệ.")
        if parameter.value < parameter.min - 1e-9 or parameter.value > parameter.max + 1e-9:
            errors.append(f"Giá trị tham số {parameter.name} nằm ngoài khoảng cho phép.")
    params = set(param_names)
    params_by_name = {parameter.name: parameter for parameter in spec.parameters}
    for milestone in spec.parameter_milestones:
        parameter = params_by_name.get(milestone.name)
        if parameter is None:
            errors.append(f"Mốc tham số dùng tên không tồn tại: {milestone.name}")
            continue
        if (
            milestone.value < parameter.min - 1e-9
            or milestone.value > parameter.max + 1e-9
        ):
            errors.append(
                f"Mốc {milestone.label or milestone.value} nằm ngoài khoảng của tham số {milestone.name}."
            )
    for expression in spec.expressions:
        try:
            if spec.kind == "geometry3d":
                continue
            if spec.kind == "graph3d":
                if expression.kind == "explicit":
                    _parse_expr(_surface_expression(expression.expression), {"x", "y"}, params)
                elif expression.kind == "parametric":
                    if not (
                        expression.x_expression.strip()
                        and expression.y_expression.strip()
                        and expression.z_expression.strip()
                    ):
                        errors.append(
                            f"Đường cong 3D {expression.id} cần đủ x(t), y(t), z(t)."
                        )
                        continue
                    for raw in (
                        expression.x_expression,
                        expression.y_expression,
                        expression.z_expression,
                    ):
                        _parse_expr(raw, {"t"}, params)
                    t_range = expression.t_range
                    if t_range and not (t_range[0] < t_range[1]):
                        errors.append(f"Khoảng t của {expression.id} không hợp lệ.")
                elif expression.kind == "parametric_surface":
                    if not (
                        expression.x_expression.strip()
                        and expression.y_expression.strip()
                        and expression.z_expression.strip()
                    ):
                        errors.append(
                            f"Mặt tham số {expression.id} cần đủ x(u, v), y(u, v), z(u, v)."
                        )
                        continue
                    for raw in (
                        expression.x_expression,
                        expression.y_expression,
                        expression.z_expression,
                    ):
                        _parse_expr(raw, {"u", "v"}, params)
                    for range_name, value in (
                        ("u", expression.u_range),
                        ("v", expression.v_range),
                    ):
                        if value and not (value[0] < value[1]):
                            errors.append(
                                f"Khoảng {range_name} của {expression.id} không hợp lệ."
                            )
                elif expression.kind == "implicit":
                    _parse_equation(expression.expression, params, ("x", "y", "z"))
                else:
                    errors.append(
                        f"Hình 3D chưa hỗ trợ dạng {expression.kind}: {expression.id}."
                    )
                continue
            if expression.kind in ("explicit", "inequality"):
                _parse_expr(expression.expression, {"x"}, params)
            elif expression.kind == "parametric":
                if not expression.x_expression.strip() or not expression.y_expression.strip():
                    errors.append(f"Biểu thức tham số {expression.id} thiếu x(t) hoặc y(t).")
                    continue
                _parse_expr(expression.x_expression, {"t"}, params)
                _parse_expr(expression.y_expression, {"t"}, params)
                t_range = expression.t_range
                if t_range and not (t_range[0] < t_range[1]):
                    errors.append(f"Khoảng t của {expression.id} không hợp lệ.")
            elif expression.kind == "polar":
                _parse_expr(expression.expression, {"theta"}, params)
                theta_range = expression.theta_range
                if theta_range and not (theta_range[0] < theta_range[1]):
                    errors.append(f"Khoảng theta của {expression.id} không hợp lệ.")
            elif expression.kind == "implicit":
                _parse_equation(expression.expression, params)
            elif expression.kind == "parametric_surface":
                errors.append(
                    f"Mặt tham số chỉ hỗ trợ trong không gian 3D: {expression.id}."
                )
        except VisualizationError as exc:
            errors.append(f"{expression.id}: {exc}")
    if spec.kind == "geometry3d":
        errors.extend(_validate_geometry3d(spec.geometry))
    if spec.viewport.x[1] - spec.viewport.x[0] <= 0 or spec.viewport.y[1] - spec.viewport.y[0] <= 0:
        errors.append("Viewport không hợp lệ.")
    return errors


def evaluate_spec(request: EvaluateRequest) -> EvaluateResponse:
    spec = request.spec
    errors = validate_spec(spec)
    if errors:
        return EvaluateResponse(
            spec=spec,
            samples={},
            markers=list(spec.markers),
            analysis=dict(spec.analysis),
            errors=errors,
        )
    params = _param_values(spec, request.parameters)
    spec = spec.model_copy(deep=True)
    for parameter in spec.parameters:
        if parameter.name in params:
            parameter.value = params[parameter.name]
    samples: Dict[str, List[List[List[float]]]] = {}
    if spec.kind in ("graph2d", "graph3d") and request.include_samples:
        for expression in spec.expressions:
            if not expression.visible:
                continue
            if spec.kind == "graph3d":
                if expression.kind == "parametric":
                    samples[expression.id] = _sample_curve3d(expression, params)
                elif expression.kind == "parametric_surface":
                    samples[expression.id] = _sample_parametric_surface(
                        expression, params, spec.viewport
                    )
                elif expression.kind == "implicit":
                    samples[expression.id] = _sample_implicit_surface(
                        expression, params, spec.viewport
                    )
                else:
                    samples[expression.id] = _sample_surface(
                        expression, params, spec.viewport
                    )
            else:
                samples[expression.id] = _samples_for_expression(
                    expression, params, spec.viewport
                )
    computed_markers: List[VisualizationMarker] = []
    analysis: Dict[str, Any] = {}
    if spec.kind == "graph2d":
        computed_markers, analysis = _analyze_graph(spec, params)
        preserved_markers = [m for m in spec.markers if not _is_auto_marker(m)]
    elif spec.kind == "graph3d":
        zs = [
            point[2]
            for rows in samples.values()
            for row in rows
            for point in row
            if len(point) >= 3 and math.isfinite(point[2])
        ]
        kinds = {expression.kind for expression in spec.expressions}
        analysis = {
            "verified_by": "sympy",
            "variable": (
                "x, y, z"
                if kinds & {"parametric", "parametric_surface", "implicit"}
                else "x, y"
            ),
            "is_surface": bool(kinds & {"explicit", "parametric_surface", "implicit"}),
            "is_curve3d": "parametric" in kinds,
            "z_min": round(min(zs), 5) if zs else None,
            "z_max": round(max(zs), 5) if zs else None,
        }
        computed_markers = (
            _surface_markers(spec, params) if "explicit" in kinds else []
        )
        preserved_markers = [m for m in spec.markers if m.z is not None]
    elif spec.kind == "geometry3d":
        analysis = _geometry3d_analysis(spec)
        computed_markers = []
        preserved_markers = list(spec.markers)
    else:
        preserved_markers = list(spec.markers)
    # Mốc tham số đang hoạt động: marker phát sáng kèm chú thích khi giá trị
    # tham số trùng mốc (sai số 1e-6).
    active_milestones: List[Dict[str, Any]] = []
    for milestone in spec.parameter_milestones:
        current = params.get(milestone.name)
        if current is None or abs(current - milestone.value) > 1e-6:
            continue
        active_milestones.append(milestone.model_dump(mode="json"))
        if milestone.x is not None and milestone.y is not None:
            computed_markers.append(
                VisualizationMarker(
                    x=milestone.x,
                    y=milestone.y,
                    label=milestone.label or f"{milestone.name} = {milestone.value}",
                    kind="milestone",
                    color=milestone.color,
                    step_id="param-milestone",
                    highlight=True,
                    note=milestone.note,
                )
            )
    if spec.parameter_milestones:
        analysis["active_milestones"] = active_milestones
    markers = _dedupe_markers(list(computed_markers) + preserved_markers)
    # Đánh dấu marker của bước: giữ step_id đã có; marker mới không gắn.
    spec.markers = markers
    if analysis:
        merged_analysis = dict(spec.analysis or {})
        merged_analysis.update(analysis)
        spec.analysis = merged_analysis
    return EvaluateResponse(
        spec=spec,
        samples=samples,
        markers=markers,
        analysis=spec.analysis,
        errors=[],
    )


def validate_visualization(spec: VisualizationSpec) -> VisualizationValidateResponse:
    errors = validate_spec(spec)
    return VisualizationValidateResponse(valid=not errors, errors=errors, spec=spec)


def _identifier_candidates(text: str) -> List[str]:
    found: List[str] = []
    for name in _IDENT_RE.findall(_clean_text(text)):
        if name in _RESERVED_NAMES:
            continue
        if name not in found:
            found.append(name)
    return found


def _auto_parameters(
    expressions: Sequence[VisualizationExpression],
    overrides: Dict[str, float],
) -> List[VisualizationParameter]:
    texts: List[str] = []
    for expression in expressions:
        texts.extend(
            [
                expression.expression,
                expression.x_expression,
                expression.y_expression,
                expression.z_expression,
            ]
        )
    names: List[str] = []
    for name in _identifier_candidates(" ".join(texts)):
        if not re.match(r"^[a-zA-Z][a-zA-Z0-9_]{0,15}$", name):
            continue
        if name not in names:
            names.append(name)
    parameters: List[VisualizationParameter] = []
    for name in names[:8]:
        raw_value = overrides.get(name, 1.0)
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            value = 1.0
        if not math.isfinite(value):
            value = 1.0
        parameters.append(
            VisualizationParameter(
                name=name,
                value=value,
                min=-5.0,
                max=5.0,
                step=0.1,
            )
        )
    return parameters


def _fit_viewport(
    expression: VisualizationExpression,
    params: Dict[str, float],
) -> Viewport:
    if expression.kind != "explicit":
        return Viewport()
    try:
        x_sym = sp.Symbol("x", real=True)
        expr = _substitute(_parse_expr(expression.expression, {"x"}, params.keys()), params)
        poly = sp.Poly(sp.expand(expr), x_sym)
        if poly.degree() != 2:
            return Viewport()
        a = float(poly.coeff_monomial(x_sym**2))
        b = float(poly.coeff_monomial(x_sym))
        c = float(poly.coeff_monomial(1))
        if a == 0:
            return Viewport()
        vx = -b / (2 * a)
        disc = b * b - 4 * a * c
        points = [vx]
        if disc >= 0:
            sqrt_disc = math.sqrt(disc)
            points.extend([(-b - sqrt_disc) / (2 * a), (-b + sqrt_disc) / (2 * a)])
        center = sum(points) / len(points)
        span = max(max(points) - min(points), 3.0) * 0.65 + 2.0
        xmin, xmax = center - span, center + span
        fn = _compile(expr, [x_sym])
        xs = [xmin + (xmax - xmin) * index / 80 for index in range(81)]
        ys = [v for v in (_call(fn, (x,)) for x in xs) if v is not None and abs(v) < 1e4]
        if ys:
            low, high = min(ys), max(ys)
            padding = max((high - low) * 0.18, 1.5)
            return Viewport(x=(xmin, xmax), y=(low - padding, high + padding))
        return Viewport(x=(xmin, xmax))
    except Exception:  # noqa: BLE001
        return Viewport()


def from_expression(request: FromExpressionRequest) -> EvaluateResponse:
    kind = request.kind
    is_3d = request.space == "3d"
    expression_text = (
        _surface_expression(request.expression)
        if is_3d and kind == "explicit"
        else request.expression
    )
    expression = VisualizationExpression(
        id="f1",
        kind=kind,
        expression=expression_text,
        x_expression=request.x_expression,
        y_expression=request.y_expression,
        z_expression=request.z_expression,
        inequality=request.inequality,
        color=(
            {
                "parametric": "#38bdf8",
                "implicit": "#22d3ee",
                "parametric_surface": "#a78bfa",
            }.get(kind, "#4f46e5")
            if is_3d
            else "#4f46e5"
        ),
    )
    if kind == "parametric":
        expression.t_range = request.t_range or (0.0, 2 * math.pi)
    elif kind == "polar":
        expression.theta_range = (0.0, 2 * math.pi)
    elif kind == "parametric_surface":
        expression.u_range = request.u_range or (0.0, 2 * math.pi)
        expression.v_range = request.v_range or (0.0, 2 * math.pi)
    elif is_3d and kind == "implicit":
        expression.domain = request.z_range

    params = _auto_parameters([expression], request.parameters)
    if is_3d:
        if kind == "explicit":
            default_title = f"z = {expression_text}"
        elif kind == "parametric":
            default_title = "Đường cong 3D"
        elif kind == "parametric_surface":
            default_title = "Mặt tham số 3D"
        elif kind == "implicit":
            default_title = f"Mặt ẩn: {request.expression}"
        else:
            default_title = "Hình 3D"
        viewport = request.viewport or Viewport(x=(-4.0, 4.0), y=(-4.0, 4.0))
    else:
        default_title = (
            f"y = {request.expression}"
            if kind in ("explicit", "inequality")
            else (request.title or "Đồ thị tương tác")
        )
        viewport = request.viewport or _fit_viewport(
            expression, {p.name: p.value for p in params}
        )
    template = (
        "surface3d"
        if is_3d and kind == "explicit"
        else (
            f"{kind}_3d"
            if is_3d
            else f"{kind}_graph"
        )
    )
    spec = VisualizationSpec(
        template=template,
        title=request.title or default_title,
        kind="graph3d" if is_3d else "graph2d",
        expressions=[expression],
        parameters=params,
        viewport=viewport,
        step_ids=list(request.step_ids),
        source="from_expression",
    )
    errors = validate_spec(spec)
    if errors:
        return EvaluateResponse(spec=spec, errors=errors)
    result = evaluate_spec(
        EvaluateRequest(spec=spec, include_samples=request.include_samples)
    )
    if is_3d:
        return result
    # Nghiệm/đỉnh nằm ngoài viewport tự động: mở rộng viewport quanh marker.
    if kind in ("explicit", "inequality") and request.viewport is None:
        markers = [m for m in result.markers if m.kind in ("root", "vertex")]
        if markers and result.spec.kind == "graph2d":
            xs = [m.x for m in markers] + [0.0]
            center = (min(xs) + max(xs)) / 2
            span = max(max(xs) - min(xs), 3.0) * 0.8 + 2.0
            viewport = result.spec.viewport.model_copy(
                update={"x": (center - span, center + span)}
            )
            # Giữ y range nếu hợp lý; nới nếu marker vượt ra ngoài.
            ys = [m.y for m in markers]
            low = min(result.spec.viewport.y[0], min(ys) - 1.0)
            high = max(result.spec.viewport.y[1], max(ys) + 1.0)
            viewport = viewport.model_copy(update={"y": (low, high)})
            expanded = result.spec.model_copy(update={"viewport": viewport})
            result = evaluate_spec(
                EvaluateRequest(spec=expanded, include_samples=request.include_samples)
            )
    return result


# ---------------------------------------------------------------------------
# Adapter từ SolutionGraph cũ (tương thích ngược)
# ---------------------------------------------------------------------------


def spec_from_legacy_graph(
    graph: Dict[str, Any],
    *,
    title: str = "",
    step_ids: Optional[Sequence[str]] = None,
) -> Optional[VisualizationSpec]:
    if not isinstance(graph, dict):
        return None
    expression = str(graph.get("expression") or "").strip()
    if not expression:
        return None
    x_range = graph.get("x_range") or [-10, 10]
    y_range = graph.get("y_range") or [-8, 8]
    try:
        x0, x1 = float(x_range[0]), float(x_range[1])
        y0, y1 = float(y_range[0]), float(y_range[1])
        if not (x1 > x0):
            x0, x1 = -10.0, 10.0
        if not (y1 > y0):
            y0, y1 = -8.0, 8.0
    except Exception:  # noqa: BLE001
        x0, x1, y0, y1 = -10.0, 10.0, -8.0, 8.0
    viewport = Viewport(x=(x0, x1), y=(y0, y1))
    params = _auto_parameters(
        [VisualizationExpression(id="f1", kind="explicit", expression=expression)], {}
    )
    markers: List[VisualizationMarker] = []
    for point in graph.get("points") or []:
        try:
            px = float(point.get("x"))
            py = float(point.get("y"))
        except (TypeError, ValueError, AttributeError):
            continue
        if not (math.isfinite(px) and math.isfinite(py)):
            continue
        label = str(point.get("label") or "Điểm")
        lowered = label.lower()
        if "nghi" in lowered:
            kind = "root"
        elif "đỉnh" in lowered or "dinh" in lowered:
            kind = "vertex"
        else:
            kind = "point"
        markers.append(VisualizationMarker(x=px, y=py, label=label, kind=kind))
    spec = VisualizationSpec(
        template="legacy_solution_graph",
        title=title or "Đồ thị hàm số",
        kind="graph2d",
        expressions=[
            VisualizationExpression(
                id="f1",
                kind="explicit",
                expression=expression,
                color="#4f46e5",
                weight=2.5,
            )
        ],
        parameters=params,
        viewport=viewport,
        markers=markers,
        step_ids=list(step_ids or []),
        source="solution",
    )
    return spec


def visualizations_from_question(question: str) -> List[Dict[str, Any]]:
    """Dựng VisualizationSpec từ biểu thức hàm số có trong đề bài (nếu có).

    Chỉ nhận dạng biểu thức dạng ``y = ...`` hoặc ``f(x) = ...``; lỗi hoặc
    không có biểu thức thì trả danh sách rỗng, không làm hỏng việc chấm bài.
    """
    text = _clean_text(question)
    match = re.search(
        r"(?:\by\b|\bf\s*\(\s*x\s*\))\s*=\s*"
        r"([0-9A-Za-z_+\-*/^().\s]{1,160}?)"
        r"(?=(?:[\n,;:]|\.(?!\d)|\bvà\b|\bcó\b|\btại\b|\bvới\b|\bcho\b|$))",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return []
    expression = re.sub(r"\s+", " ", match.group(1)).strip().rstrip(".,;:")
    if not expression:
        return []
    try:
        result = from_expression(
            FromExpressionRequest(
                expression=expression,
                kind="explicit",
                include_samples=False,
            )
        )
        if result.errors:
            return []
        return [result.spec.model_dump(mode="json")]
    except Exception:  # noqa: BLE001
        return []


def evaluate_legacy_graph(graph: Dict[str, Any]) -> Dict[str, Any]:
    """Dựng payload giống SolutionGraph cũ từ engine (dùng cho test adapter)."""
    spec = spec_from_legacy_graph(graph)
    if spec is None:
        return {}
    result = evaluate_spec(EvaluateRequest(spec=spec, include_samples=True))
    segments = result.samples.get("f1") or []
    samples: List[List[float]] = []
    for segment in segments:
        for point in segment:
            if len(point) == 2:
                samples.append([point[0], point[1]])
    samples = samples[:600]
    return {
        "expression": spec.expressions[0].expression,
        "x_range": [spec.viewport.x[0], spec.viewport.x[1]],
        "y_range": [spec.viewport.y[0], spec.viewport.y[1]],
        "samples": samples,
        "points": [
            {"x": marker.x, "y": marker.y, "label": marker.label}
            for marker in result.markers
        ],
    }
