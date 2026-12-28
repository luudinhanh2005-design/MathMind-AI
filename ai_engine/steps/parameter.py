"""Builder biện luận tham số m (Phần 3).

Hai dạng được nhận diện tất định, mọi kết luận do SymPy tính:

- Dạng A: phương trình bậc hai ẩn x có tham số m (``x² - 2x + m = 0``),
  hỏi điều kiện về số nghiệm (2 nghiệm phân biệt, nghiệm kép, vô nghiệm,
  có nghiệm). Xét riêng trường hợp hệ số ``a = 0`` nếu ``a`` chứa m.
- Dạng B: đường thẳng ``y = kx + b`` (chứa m) và parabol ``y = ax² + bx + c``,
  hỏi số giao điểm (cắt tại 2 điểm phân biệt, tiếp xúc, không cắt, có điểm
  chung). Lập phương trình hoành độ giao điểm rồi biện luận Δ.

Trả ``None`` khi đề không khớp rõ ràng một trong hai dạng, để các builder khác
hoặc lời giải model tiếp tục xử lý.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    split_symbols,
    standard_transformations,
)

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    step,
)

_X = sp.Symbol("x", real=True)
_Y = sp.Symbol("y", real=True)
_M = sp.Symbol("m", real=True)

_TRANSFORMS = standard_transformations + (
    convert_xor,
    implicit_multiplication_application,
    split_symbols,
)

_LOCAL_DICT = {
    "x": _X,
    "y": _Y,
    "m": _M,
    "pi": sp.pi,
    "sqrt": sp.sqrt,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
}

_EXPR_CHARS_RE = re.compile(r"^[0-9A-Za-z_+\-*/^()., ]+$")
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ALLOWED_IDENTIFIERS = {"x", "y", "m", "pi", "sqrt", "sin", "cos", "tan"}

_CONDITION_GUARDS = (
    "trái dấu",
    "cùng dấu",
    "đối nhau",
    "nghiệm dương",
    "nghiệm âm",
    "nghiệm nguyên",
    "lớn hơn",
    "nhỏ hơn",
    "nhỏ nhất",
    "lớn nhất",
    "tổng",
    "tích",
    "nghịch biến",
    "đồng biến",
    "khoảng cách",
    "biểu thức",
)

_PHRASES = {
    "distinct": "có 2 nghiệm phân biệt",
    "double": "có nghiệm kép",
    "none": "vô nghiệm",
    "at_least_one": "có nghiệm",
}

_PHRASES_INTERSECTION = {
    "distinct": "cắt parabol tại 2 điểm phân biệt",
    "double": "tiếp xúc parabol",
    "none": "không cắt parabol",
    "at_least_one": "cắt parabol",
}


# ---------------------------------------------------------------------------
# Tách phương trình / biểu thức từ đề
# ---------------------------------------------------------------------------

def _parse_candidate(raw: str) -> sp.Expr | None:
    text = (raw or "").strip().strip(".,;:!?")
    text = re.sub(r"\\left|\\right", "", text)
    text = text.replace("{", "(").replace("}", ")")
    if not text or len(text) > 160 or not _EXPR_CHARS_RE.match(text):
        return None
    for name in _IDENT_RE.findall(text):
        if name in _ALLOWED_IDENTIFIERS:
            continue
        # Cho phép dạng viết liền ``mx``, ``mxy``... (split_symbols sẽ tách thành
        # ``m*x``) nhưng vẫn chặn tên biến lạ khác.
        if len(name) > 1 and set(name) <= {"x", "y", "m"}:
            continue
        return None
    try:
        expr = parse_expr(
            text,
            local_dict=_LOCAL_DICT,
            transformations=_TRANSFORMS,
            evaluate=True,
        )
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(expr, sp.Expr):
        return None
    if not expr.free_symbols.issubset({_X, _Y, _M}):
        return None
    return expr


def _extract_equation_pairs(text: str) -> list[tuple[sp.Expr, sp.Expr]]:
    """Tách các phương trình đơn giản ``vế trái = vế phải`` cạnh dấu ``=``."""
    pairs: list[tuple[sp.Expr, sp.Expr]] = []
    seen: set[tuple[str, str]] = set()
    for match in re.finditer(r"=", text):
        index = match.start()
        left_part = text[:index]
        right_part = text[index + 1 :]

        left_tokens = left_part.strip().split()
        right_tokens = right_part.strip().split()
        if not left_tokens or not right_tokens:
            continue

        left_expr: sp.Expr | None = None
        left_raw = ""
        for start in range(len(left_tokens)):
            candidate = " ".join(left_tokens[start:])
            candidate = re.sub(r"^[^0-9A-Za-z(]+", "", candidate)
            parsed = _parse_candidate(candidate)
            if parsed is not None:
                left_expr = parsed
                left_raw = candidate
                break
        if left_expr is None:
            continue

        right_expr: sp.Expr | None = None
        right_raw = ""
        for end in range(len(right_tokens), 0, -1):
            candidate = " ".join(right_tokens[:end])
            candidate = candidate.rstrip(".,;:!?")
            parsed = _parse_candidate(candidate)
            if parsed is not None:
                right_expr = parsed
                right_raw = candidate
                break
        if right_expr is None:
            continue

        key = (left_raw, right_raw)
        if key in seen:
            continue
        seen.add(key)
        pairs.append((left_expr, right_expr))
    return pairs


def extract_math_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:
    """Tách các phương trình đơn giản khỏi đề (dùng chung cho checklist).

    Không dùng bộ lọc token của ``math_constraints.parser`` vì bộ lọc đó có thể
    dán chữ ``m`` trong câu lệnh "Tìm m" vào trước biểu thức thành hệ số.
    """
    return _extract_equation_pairs(normalize_text(question))


def _condition_from_text(lower: str) -> str | None:
    if any(guard in lower for guard in _CONDITION_GUARDS):
        return None
    if "tiếp xúc" in lower:
        return "double"
    if (
        "vô nghiệm" in lower
        or "không có nghiệm" in lower
        or "không cắt" in lower
        or "không có điểm chung" in lower
        or "không giao" in lower
    ):
        return "none"
    if "nghiệm kép" in lower:
        return "double"
    if re.search(r"(?:2|hai)\s+nghiệm\s+(?:thực\s+)?phân\s+biệt", lower):
        return "distinct"
    if re.search(r"(?:2|hai)\s+điểm\s+phân\s+biệt", lower):
        return "distinct"
    if re.search(r"có\s+(?:2|hai)\s+nghiệm", lower):
        return "distinct"
    if (
        re.search(r"có\s+nghiệm", lower)
        or "có điểm chung" in lower
        or "cắt nhau" in lower
        or re.search(r"\bcắt\b", lower)
    ):
        return "at_least_one"
    return None


# ---------------------------------------------------------------------------
# Tập giá trị thực của m
# ---------------------------------------------------------------------------

def _safe_float(expr: sp.Expr) -> float | None:
    try:
        value = complex(sp.N(expr, 15))
        if abs(value.imag) > 1e-8:
            return None
        real = value.real
        if not math.isfinite(real):
            return None
        return float(real)
    except Exception:  # noqa: BLE001
        return None


def _real_roots(expr: sp.Expr, symbol: sp.Symbol) -> list[tuple[sp.Expr, float]]:
    expr = sp.simplify(expr)
    if expr == 0:
        return []
    try:
        solutions = sp.solve(sp.Eq(expr, 0), symbol)
    except Exception:  # noqa: BLE001
        return []
    if not isinstance(solutions, list):
        solutions = [solutions]
    out: list[tuple[sp.Expr, float]] = []
    for item in solutions:
        try:
            if item.is_real is False:
                continue
        except Exception:  # noqa: BLE001
            pass
        value = _safe_float(item)
        if value is None:
            continue
        if any(abs(value - existing[1]) < 1e-9 for existing in out):
            continue
        out.append((sp.simplify(item), value))
    out.sort(key=lambda pair: pair[1])
    return out


def _is_neg_inf(value: sp.Expr) -> bool:
    return value == -sp.oo or value == -sp.S.NegativeInfinity


def _is_pos_inf(value: sp.Expr) -> bool:
    return value == sp.oo or value == sp.S.Infinity


def _real_set_parts(set_obj: object) -> tuple[list[tuple[sp.Expr, sp.Expr, bool, bool]], list[sp.Expr]] | None:
    """Đổi tập SymPy thành ``(khoảng, điểm rời rạc)``."""
    intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]] = []
    points: list[sp.Expr] = []
    if set_obj is None:
        return None
    if set_obj is sp.S.EmptySet or set_obj is False:
        return [], []
    if set_obj is sp.S.Reals or set_obj is True or set_obj is sp.S.UniversalSet:
        return [(-sp.oo, sp.oo, True, True)], []
    if isinstance(set_obj, sp.Interval):
        return [(set_obj.left, set_obj.right, bool(set_obj.left_open), bool(set_obj.right_open))], []
    if isinstance(set_obj, sp.FiniteSet):
        return [], [sp.simplify(item) for item in set_obj]
    if isinstance(set_obj, sp.Union):
        for arg in set_obj.args:
            parts = _real_set_parts(arg)
            if parts is None:
                return None
            intervals.extend(parts[0])
            points.extend(parts[1])
        return intervals, points
    if isinstance(set_obj, sp.Complement):
        base = _real_set_parts(set_obj.args[0])
        removed = _real_set_parts(set_obj.args[1])
        if base is None or removed is None:
            return None
        intervals, points = base
        for lo, hi, lo_open, hi_open in removed[0]:
            # Trừ đoạn khỏi tập: hiếm gặp với bất phương trình bậc hai theo m.
            if _is_neg_inf(lo) and _is_pos_inf(hi):
                return [], []
            if _is_neg_inf(lo):
                intervals, points = _remove_point(intervals, points, hi)
            elif _is_pos_inf(hi):
                intervals, points = _remove_point(intervals, points, lo)
        for point in removed[1]:
            intervals, points = _remove_point(intervals, points, point)
        return intervals, points
    return None


def _cmp(left: sp.Expr, right: sp.Expr) -> int | None:
    if _is_neg_inf(left) and _is_pos_inf(right):
        return -1
    if _is_pos_inf(left) and _is_neg_inf(right):
        return 1
    if _is_neg_inf(left) or _is_neg_inf(right):
        return 1 if _is_neg_inf(right) else -1
    if _is_pos_inf(left) or _is_pos_inf(right):
        return 1 if _is_pos_inf(left) else -1
    lf, rf = _safe_float(left), _safe_float(right)
    if lf is None or rf is None:
        return None
    if abs(lf - rf) < 1e-12:
        return 0
    return -1 if lf < rf else 1


def _same_value(left: sp.Expr, right: sp.Expr) -> bool:
    order = _cmp(left, right)
    if order is not None:
        return order == 0
    try:
        return sp.simplify(left - right) == 0
    except Exception:  # noqa: BLE001
        return False


def _remove_point(
    intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]],
    points: list[sp.Expr],
    target: sp.Expr,
) -> tuple[list[tuple[sp.Expr, sp.Expr, bool, bool]], list[sp.Expr]]:
    kept_points = [point for point in points if not _same_value(point, target)]
    next_intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]] = []
    for lo, hi, lo_open, hi_open in intervals:
        if _same_value(lo, target) and not _is_neg_inf(lo):
            next_intervals.append((lo, hi, True, hi_open))
            continue
        if _same_value(hi, target) and not _is_pos_inf(hi):
            next_intervals.append((lo, hi, lo_open, True))
            continue
        left_order = _cmp(lo, target)
        right_order = _cmp(target, hi)
        if left_order == -1 and right_order == -1:
            next_intervals.append((lo, target, lo_open, True))
            next_intervals.append((target, hi, True, hi_open))
            continue
        next_intervals.append((lo, hi, lo_open, hi_open))
    return next_intervals, kept_points


def _contains(
    intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]],
    points: list[sp.Expr],
    target: sp.Expr,
) -> bool:
    if any(_same_value(point, target) for point in points):
        return True
    for lo, hi, lo_open, hi_open in intervals:
        left = _cmp(lo, target)
        right = _cmp(target, hi)
        if left is None or right is None:
            continue
        if left == 0 and not lo_open:
            return True
        if right == 0 and not hi_open:
            return True
        if left == -1 and right == -1:
            return True
    return False


def _add_point(
    intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]],
    points: list[sp.Expr],
    target: sp.Expr,
) -> tuple[list[tuple[sp.Expr, sp.Expr, bool, bool]], list[sp.Expr]]:
    if _contains(intervals, points, target):
        return intervals, points
    return intervals, [*points, target]


def _solve_inequality(expr: sp.Expr, relation) -> object | None:
    relation_expr = relation(expr, 0)
    try:
        result = sp.solveset(relation_expr, _M, domain=sp.S.Reals)
        if result is not None and not isinstance(result, sp.ConditionSet):
            if _real_set_parts(result) is not None:
                return result
    except Exception:  # noqa: BLE001
        pass
    try:
        return sp.solve_univariate_inequality(relation_expr, _M, relational=False)
    except Exception:  # noqa: BLE001
        return None


def _condition_set(
    a: sp.Expr,
    b: sp.Expr,
    c: sp.Expr,
    condition: str,
) -> dict | None:
    delta = sp.simplify(b**2 - 4 * a * c)
    if condition == "distinct":
        raw = _solve_inequality(delta, sp.Gt)
    elif condition == "double":
        try:
            raw = sp.solveset(sp.Eq(delta, 0), _M, domain=sp.S.Reals)
        except Exception:  # noqa: BLE001
            raw = sp.FiniteSet(*[root for root, _ in _real_roots(delta, _M)])
    elif condition == "none":
        raw = _solve_inequality(delta, sp.Lt)
    else:
        raw = _solve_inequality(delta, sp.Ge)
    if raw is None:
        return None
    parts = _real_set_parts(raw)
    if parts is None:
        return None
    intervals, points = parts
    if any(_is_neg_inf(lo) or _is_pos_inf(hi) for lo, hi, _, _ in intervals):
        pass

    if a.has(_M):
        for a_root, _ in _real_roots(a, _M):
            b0 = sp.simplify(b.subs(_M, a_root))
            c0 = sp.simplify(c.subs(_M, a_root))
            if condition in ("distinct", "double"):
                intervals, points = _remove_point(intervals, points, a_root)
            elif condition == "none":
                if b0 == 0 and c0 != 0:
                    intervals, points = _add_point(intervals, points, a_root)
                else:
                    intervals, points = _remove_point(intervals, points, a_root)
            else:
                if b0 == 0 and c0 != 0:
                    intervals, points = _remove_point(intervals, points, a_root)
                else:
                    intervals, points = _add_point(intervals, points, a_root)

    intervals = sorted(intervals, key=lambda item: _safe_float(item[0]) if _safe_float(item[0]) is not None else -math.inf)
    points = sorted(points, key=lambda item: _safe_float(item) if _safe_float(item) is not None else 0.0)
    return {"delta": delta, "intervals": intervals, "points": points}


def _format_endpoint(value: sp.Expr, use_latex: bool) -> str:
    if use_latex:
        return latex(value)
    return nice_number(value)


def _format_parts(
    intervals: list[tuple[sp.Expr, sp.Expr, bool, bool]],
    points: list[sp.Expr],
    parameter: str = "m",
    *,
    use_latex: bool = False,
) -> str:
    pieces: list[str] = []
    for lo, hi, lo_open, hi_open in intervals:
        lo_inf, hi_inf = _is_neg_inf(lo), _is_pos_inf(hi)
        if lo_inf and hi_inf:
            return r"m \in \mathbb{R}" if use_latex else f"mọi số thực {parameter}"
        if hi_inf:
            lo_text = _format_endpoint(lo, use_latex)
            if use_latex:
                pieces.append(rf"{parameter} {'>' if lo_open else r'\ge'} {lo_text}")
            else:
                pieces.append(f"{parameter} {'>' if lo_open else '≥'} {lo_text}")
        elif lo_inf:
            hi_text = _format_endpoint(hi, use_latex)
            if use_latex:
                pieces.append(rf"{parameter} {'<' if hi_open else r'\le'} {hi_text}")
            else:
                pieces.append(f"{parameter} {'<' if hi_open else '≤'} {hi_text}")
        else:
            lo_text = _format_endpoint(lo, use_latex)
            hi_text = _format_endpoint(hi, use_latex)
            left_op = "<" if lo_open else ("<" if use_latex else "≤")
            right_op = "<" if hi_open else ("<" if use_latex else "≤")
            if use_latex:
                left_op = "<" if lo_open else r"\le"
                right_op = "<" if hi_open else r"\le"
                pieces.append(rf"{lo_text} {left_op} {parameter} {right_op} {hi_text}")
            else:
                pieces.append(f"{lo_text} {left_op} {parameter} {right_op} {hi_text}")
    if points:
        rendered = [
            _format_endpoint(point, use_latex)
            for point in points
        ]
        if len(rendered) == 1:
            pieces.append(rf"{parameter} = {rendered[0]}")
        elif use_latex:
            pieces.append(rf"{parameter} \in \{{{', '.join(rendered)}\}}")
        else:
            pieces.append(f"{parameter} ∈ {{{'; '.join(rendered)}}}")
    joiner = r" \;\text{hoặc}\; " if use_latex else " hoặc "
    return joiner.join(pieces)


# ---------------------------------------------------------------------------
# Hàm chung biện luận và dựng spec đồ thị
# ---------------------------------------------------------------------------

def _eval_at(expr: sp.Expr, m_value: float) -> float | None:
    try:
        value = complex(sp.N(expr.subs(_M, sp.Float(m_value, 15)), 15))
        if abs(value.imag) > 1e-7:
            return None
        real = value.real
        return float(real) if math.isfinite(real) else None
    except Exception:  # noqa: BLE001
        return None


def _condition_holds(a: sp.Expr, b: sp.Expr, c: sp.Expr, condition: str, m_value: float) -> bool:
    a0, b0, c0 = _eval_at(a, m_value), _eval_at(b, m_value), _eval_at(c, m_value)
    if a0 is None or b0 is None or c0 is None:
        return False
    delta = b0 * b0 - 4 * a0 * c0
    eps = 1e-9
    if condition == "distinct":
        return abs(a0) > eps and delta > eps
    if condition == "double":
        return abs(a0) > eps and abs(delta) <= eps
    if condition == "none":
        if abs(delta) <= 1e-7:
            return False
        if abs(a0) > eps:
            return delta < 0
        return abs(b0) <= eps and abs(c0) > eps
    # at_least_one
    if abs(a0) > eps:
        return delta >= -eps
    return abs(b0) > eps or (abs(b0) <= eps and abs(c0) <= eps)


def _pick_range_and_initial(
    a: sp.Expr,
    b: sp.Expr,
    c: sp.Expr,
    condition: str,
    delta: sp.Expr,
    a_roots: list[tuple[sp.Expr, float]],
    delta_roots: list[tuple[sp.Expr, float]],
) -> tuple[float, float, float, float]:
    critical_values = sorted({round(val, 9) for _, val in delta_roots} | {round(val, 9) for _, val in a_roots})
    if critical_values:
        low_c, high_c = critical_values[0], critical_values[-1]
        span = high_c - low_c
        pad = max(2.0, span * 0.4 + 1.0)
        low = low_c - pad
        high = high_c + pad
        if high - low < 4.0:
            extra = (4.0 - (high - low)) / 2.0
            low -= extra
            high += extra
        low = math.floor(low * 4) / 4
        high = math.ceil(high * 4) / 4
    else:
        low, high = -3.0, 3.0
    step_value = 0.05
    milestones_values = [
        val
        for _, val in [*delta_roots, *a_roots]
        if low - 1e-9 <= val <= high + 1e-9
    ]

    def on_grid(raw: float) -> float:
        return round(round(raw / step_value) * step_value, 6)

    def usable(value: float) -> bool:
        return (
            low - 1e-9 <= value <= high + 1e-9
            and all(abs(value - item) > 1e-6 for item in milestones_values)
        )

    initial: float | None = None
    candidates: list[float] = []
    if critical_values:
        first = critical_values[0]
        candidates.extend([first - 1.0, first + 1.0, first - 0.5, first + 0.5])
        for center in critical_values[1:3]:
            candidates.extend([center - 1.0, center + 1.0])
    candidates.extend([0.0, (low + high) / 2.0, low + 1.0, high - 1.0])
    for raw in candidates:
        value = on_grid(raw)
        if usable(value) and _condition_holds(a, b, c, condition, value):
            initial = value
            break
    if initial is None:
        fallback_candidates = (
            [critical_values[0] + 1.0, critical_values[0] - 1.0] if critical_values else []
        ) + [(low + high) / 2.0, low + 0.5, high - 0.5]
        for raw in fallback_candidates:
            value = on_grid(raw)
            if usable(value):
                initial = value
                break
    if initial is None:
        initial = on_grid((low + high) / 2.0)
    return low, high, step_value, initial


def _format_expression(expr: sp.Expr) -> str:
    return sp.sstr(sp.expand(expr)).replace("**", "^").replace(" ", "")


def _viewport_for(sample_exprs: list[sp.Expr], x_low: float, x_high: float, param_samples: list[float]) -> dict:
    y_values: list[float] = [0.0]
    for raw_m in param_samples:
        for expr in sample_exprs:
            for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                x_val = x_low + (x_high - x_low) * t
                try:
                    value = complex(sp.N(expr.subs({_X: x_val, _M: sp.Float(raw_m, 12)}), 12))
                except Exception:  # noqa: BLE001
                    continue
                if abs(value.imag) <= 1e-8 and math.isfinite(value.real) and abs(value.real) < 500:
                    y_values.append(float(value.real))
    low_y, high_y = min(y_values), max(y_values)
    padding = max((high_y - low_y) * 0.15, 1.5)
    low_y -= padding
    high_y += padding
    if high_y - low_y > 160:
        scale = 160 / (high_y - low_y)
        center = (high_y + low_y) / 2
        low_y = center - (center - low_y) * scale
        high_y = center + (high_y - center) * scale
    return {
        "x": [round(x_low, 4), round(x_high, 4)],
        "y": [round(low_y, 4), round(high_y, 4)],
    }


def _milestones_and_spec(
    *,
    parameter: sp.Symbol,
    param_low: float,
    param_high: float,
    param_step: float,
    param_initial: float,
    milestones: list[dict],
    expressions: list[dict],
    viewport: dict,
    title: str,
    caption: str,
    step_ids: list[str],
) -> dict:
    return {
        "version": "1.0",
        "template": "parameter_analysis",
        "title": title,
        "kind": "graph2d",
        "expressions": expressions,
        "parameters": [
            {
                "name": "m",
                "value": float(param_initial),
                "min": float(param_low),
                "max": float(param_high),
                "step": float(param_step),
                "label": "Tham số m",
            }
        ],
        "viewport": viewport,
        "markers": [],
        "parameter_milestones": milestones,
        "analysis": {"verified_by": "sympy"},
        "geometry": {},
        "step_ids": step_ids,
        "caption": caption,
        "source": "sympy_parameter",
    }


def _milestone_label(m_expr: sp.Expr) -> str:
    return f"m = {nice_number(m_expr)}"


def _base_milestone(m_expr: sp.Expr, m_float: float, kind: str, note: str, x: float | None = None, y: float | None = None, label: str | None = None) -> dict:
    item = {
        "name": "m",
        "value": float(m_float),
        "label": label or _milestone_label(m_expr),
        "note": note,
        "kind": kind,
        "color": "#f59e0b",
    }
    if x is not None and y is not None and math.isfinite(x) and math.isfinite(y):
        item["x"] = round(float(x), 6)
        item["y"] = round(float(y), 6)
    return item


# ---------------------------------------------------------------------------
# Dạng A: phương trình bậc hai có tham số m
# ---------------------------------------------------------------------------

def _build_quadratic_parameter(
    lower: str,
    pairs: list[tuple[sp.Expr, sp.Expr]],
    condition: str,
) -> dict | None:
    if len(pairs) != 1:
        return None
    if not ("phương trình" in lower or re.search(r"\bpt\b", lower) or "nghiệm" in lower):
        return None
    lhs, rhs = pairs[0]
    expr = sp.expand(lhs - rhs)
    if not expr.has(_M) or not expr.has(_X):
        return None
    try:
        poly = sp.Poly(expr, _X)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 2:
        return None
    a = sp.simplify(poly.coeff_monomial(_X**2))
    b = sp.simplify(poly.coeff_monomial(_X))
    c = sp.simplify(poly.coeff_monomial(1))
    if a == 0:
        return None
    solved = _condition_set(a, b, c, condition)
    if solved is None:
        return None
    delta = solved["delta"]
    delta_roots = _real_roots(delta, _M)
    a_roots = _real_roots(a, _M) if a.has(_M) else []

    low, high, step_value, initial = _pick_range_and_initial(
        a, b, c, condition, delta, a_roots, delta_roots
    )

    # Gộp mốc: Δ = 0 và a = 0 (nếu có); ưu tiên ghi chú a = 0 khi trùng.
    entries: list[tuple[sp.Expr, float, str]] = [(root, val, "delta") for root, val in delta_roots]
    for root, val in a_roots:
        replaced = False
        for idx, (_, existing_val, _) in enumerate(entries):
            if abs(existing_val - val) < 1e-9:
                entries[idx] = (root, val, "a")
                replaced = True
                break
        if not replaced:
            entries.append((root, val, "a"))
    entries.sort(key=lambda item: item[1])

    def double_root_at(m_expr: sp.Expr) -> float | None:
        a0 = _eval_at(a, _safe_float(m_expr) or 0.0)
        b0 = _eval_at(b, _safe_float(m_expr) or 0.0)
        if a0 is None or b0 is None or abs(a0) < 1e-12:
            return None
        return -b0 / (2 * a0)

    milestones: list[dict] = []
    for root, val, source in entries:
        if source == "a":
            if not (low - 1e-9 <= val <= high + 1e-9):
                continue
            note = "Hệ số a = 0: phương trình không còn là phương trình bậc hai, cần xét riêng."
            milestones.append(
                _base_milestone(root, val, "special", note, label=f"{_milestone_label(root)} (a = 0)")
            )
            continue
        if not (low - 1e-9 <= val <= high + 1e-9):
            continue
        x_root = double_root_at(root)
        kind = "solution" if condition == "double" else "boundary"
        x_coord = x_root if x_root is not None else None
        y_coord = 0.0 if x_root is not None else None
        if x_root is not None:
            note = (
                f"Δ = 0: phương trình có nghiệm kép x = {nice_number(sp.nsimplify(x_root))}"
                " (parabol tiếp xúc trục hoành)."
            )
        else:
            note = "Δ = 0: mốc chuyển tiếp về số nghiệm của phương trình."
        milestones.append(_base_milestone(root, val, kind, note, x=x_coord, y=y_coord))

    parts = (solved["intervals"], solved["points"])
    answer_plain = _format_parts(parts[0], parts[1], use_latex=False)
    answer_latex = _format_parts(parts[0], parts[1], use_latex=True)
    is_empty = not parts[0] and not parts[1]
    is_all = (
        len(parts[0]) == 1
        and _is_neg_inf(parts[0][0][0])
        and _is_pos_inf(parts[0][0][1])
        and not parts[1]
    )
    phrase = _PHRASES[condition]
    if is_empty:
        conclusion = "Vậy không có giá trị m nào thỏa mãn."
    elif is_all:
        conclusion = f"Vậy phương trình {phrase} với mọi số thực m."
    else:
        conclusion = f"Vậy phương trình {phrase} khi và chỉ khi {answer_plain}."

    eq_math = rf"{latex(lhs)} = {latex(rhs)}"
    a_text = latex(a)
    b_text = latex(b)
    c_text = latex(c)
    steps: list[dict] = [
        step(
            order=1,
            title="Xác định hệ số",
            body=(
                f"Phương trình đã cho có dạng a x² + b x + c = 0 với "
                f"a = {nice_number(a)}, b = {nice_number(b)}, c = {nice_number(c)}."
            ),
            math=[eq_math, rf"a = {a_text},\\quad b = {b_text},\\quad c = {c_text}"],
            concept="Phương trình bậc hai một ẩn",
        ),
        step(
            order=2,
            title="Tính biệt thức Δ",
            body="Biệt thức của phương trình bậc hai là Δ = b² − 4ac.",
            math=[rf"\Delta = {b_text}^2 - 4\cdot{a_text}\cdot{c_text} = {latex(delta)}"],
            kind="calculate",
            hints=["Δ = b² − 4ac"],
        ),
    ]
    order = 3
    if a.has(_M):
        a_root_texts = ", ".join(nice_number(root) for root, _ in a_roots) or "không có nghiệm thực"
        steps.append(
            step(
                order=order,
                title="Xét trường hợp a = 0",
                body=(
                    "Vì hệ số a chứa m nên phải xét riêng a = 0 (khi đó phương trình "
                    f"không còn là phương trình bậc hai). Giải a = 0 được m = {a_root_texts}; "
                    "các giá trị này được đối chiếu với điều kiện đề bài."
                ),
                math=[rf"a = 0 \Leftrightarrow m \in \{{{a_root_texts}\}}"],
                kind="derive",
            )
        )
        order += 1
    else:
        steps.append(
            step(
                order=order,
                title="Điều kiện của hệ số a",
                body=f"Hệ số a = {nice_number(a)} ≠ 0 nên phương trình luôn là phương trình bậc hai với mọi m.",
                math=[rf"a = {a_text} \ne 0"],
                kind="derive",
            )
        )
        order += 1

    if condition == "distinct":
        condition_text = "Để phương trình có 2 nghiệm phân biệt, cần Δ > 0."
        condition_math = rf"\Delta > 0 \Leftrightarrow {latex(delta)} > 0"
    elif condition == "double":
        condition_text = "Để phương trình có nghiệm kép, cần Δ = 0."
        condition_math = rf"\Delta = 0 \Leftrightarrow {latex(delta)} = 0"
    elif condition == "none":
        condition_text = "Để phương trình vô nghiệm, cần Δ < 0."
        condition_math = rf"\Delta < 0 \Leftrightarrow {latex(delta)} < 0"
    else:
        condition_text = "Để phương trình có nghiệm, cần Δ ≥ 0."
        condition_math = rf"\Delta \ge 0 \Leftrightarrow {latex(delta)} \ge 0"
    solving_math = [condition_math]
    if delta_roots:
        roots_text = ", ".join(nice_number(root) for root, _ in delta_roots)
        solving_math.append(rf"\Delta = 0 \Leftrightarrow m = {roots_text}")
    steps.append(
        step(
            order=order,
            title="Giải điều kiện theo m",
            body=condition_text,
            math=solving_math,
            kind="calculate",
        )
    )
    order += 1
    steps.append(
        step(
            order=order,
            title="Kết luận",
            body=conclusion,
            math=[rf"m \in {answer_latex}"],
            kind="conclusion",
        )
    )

    # Đồ thị parabol y = a x² + b x + c (coi y = 0 là trục hoành).
    a_init = _eval_at(a, initial)
    b_init = _eval_at(b, initial)
    x_center = 1.0
    if a_init not in (None, 0.0) and b_init is not None:
        x_center = -b_init / (2 * a_init)
    x_low, x_high = x_center - 3.0, x_center + 3.0
    expr = sp.expand(a * _X**2 + b * _X + c)
    param_samples = [low, initial, high, *[item["value"] for item in milestones]]
    viewport = _viewport_for([expr], x_low, x_high, param_samples)

    steps_for_spec = steps
    spec = _milestones_and_spec(
        parameter=_M,
        param_low=low,
        param_high=high,
        param_step=step_value,
        param_initial=initial,
        milestones=milestones,
        expressions=[
            {
                "id": "f1",
                "kind": "explicit",
                "expression": _format_expression(expr),
                "color": "#4f46e5",
                "weight": 2.5,
                "label": "y = f(x)",
            }
        ],
        viewport=viewport,
        title="Đồ thị parabol theo tham số m",
        caption=(
            "Kéo thanh trượt m để xem số nghiệm của phương trình (số giao điểm của "
            "parabol với trục hoành) thay đổi. Chạm một mốc để nhảy đúng tới giá trị đặc biệt."
        ),
        step_ids=[item["id"] for item in steps_for_spec],
    )
    return make_solution(
        topic="algebra",
        topic_label="Đại số",
        title="Biện luận tham số m",
        steps=steps,
        conclusion=conclusion,
        graph=None,
        visualizations=[spec],
    )


# ---------------------------------------------------------------------------
# Dạng B: tương giao đường thẳng và parabol theo tham số m
# ---------------------------------------------------------------------------

def _solve_y(lhs: sp.Expr, rhs: sp.Expr) -> sp.Expr | None:
    diff = sp.expand(lhs - rhs)
    if not diff.has(_Y):
        return None
    try:
        poly = sp.Poly(diff, _Y)
    except Exception:  # noqa: BLE001
        return None
    if poly.degree() != 1:
        return None
    coeff = sp.simplify(poly.coeff_monomial(_Y))
    rest = sp.simplify(diff - coeff * _Y)
    if coeff == 0:
        return None
    return sp.simplify(-rest / coeff)


def _build_intersection_parameter(
    lower: str,
    pairs: list[tuple[sp.Expr, sp.Expr]],
    condition: str,
) -> dict | None:
    if len(pairs) != 2:
        return None
    if not any(key in lower for key in ("cắt", "tiếp xúc", "parabol", "giao")):
        return None
    curves: list[sp.Expr] = []
    for lhs, rhs in pairs:
        y_expr = _solve_y(lhs, rhs)
        if y_expr is None or y_expr.has(_Y):
            return None
        curves.append(sp.expand(y_expr))
    if len(curves) != 2:
        return None
    kinds: list[str] = []
    for curve in curves:
        try:
            poly_x = sp.Poly(curve, _X)
        except Exception:  # noqa: BLE001
            return None
        if poly_x.degree() == 2:
            kinds.append("parabola")
        elif poly_x.degree() <= 1:
            kinds.append("line")
        else:
            return None
    if sorted(kinds) != ["line", "parabola"]:
        return None
    parabola = curves[kinds.index("parabola")]
    line = curves[kinds.index("line")]
    if not parabola.has(_M) and not line.has(_M):
        return None
    difference = sp.expand(parabola - line)
    try:
        poly_int = sp.Poly(difference, _X)
    except Exception:  # noqa: BLE001
        return None
    if poly_int.degree() != 2:
        return None
    a = sp.simplify(poly_int.coeff_monomial(_X**2))
    b = sp.simplify(poly_int.coeff_monomial(_X))
    c = sp.simplify(poly_int.coeff_monomial(1))
    if a == 0:
        return None
    solved = _condition_set(a, b, c, condition)
    if solved is None:
        return None
    delta = solved["delta"]
    delta_roots = _real_roots(delta, _M)
    a_roots = _real_roots(a, _M) if a.has(_M) else []

    low, high, step_value, initial = _pick_range_and_initial(
        a, b, c, condition, delta, a_roots, delta_roots
    )

    entries: list[tuple[sp.Expr, float, str]] = [(root, val, "delta") for root, val in delta_roots]
    for root, val in a_roots:
        replaced = False
        for idx, (_, existing_val, _) in enumerate(entries):
            if abs(existing_val - val) < 1e-9:
                entries[idx] = (root, val, "a")
                replaced = True
                break
        if not replaced:
            entries.append((root, val, "a"))
    entries.sort(key=lambda item: item[1])

    tangent_at = None
    if not a.has(_M):
        a_const = _safe_float(a)
        if a_const not in (None, 0.0):
            # Điểm tiếp xúc của parabol tại đỉnh: x = -b/(2a) khi Δ = 0 (b phụ thuộc m).
            tangent_at = a_const

    milestones: list[dict] = []
    for root, val, source in entries:
        if source == "a":
            if not (low - 1e-9 <= val <= high + 1e-9):
                continue
            note = "Hệ số a = 0: phương trình hoành độ giao điểm không còn bậc hai, cần xét riêng."
            milestones.append(
                _base_milestone(root, val, "special", note, label=f"{_milestone_label(root)} (a = 0)")
            )
            continue
        if not (low - 1e-9 <= val <= high + 1e-9):
            continue
        kind = "solution" if condition == "double" else "boundary"
        x_coord: float | None = None
        y_coord: float | None = None
        x_expr = sp.simplify((-b / (2 * a)).subs(_M, root))
        x_float = _safe_float(x_expr)
        if x_float is not None:
            y_float = _eval_at(parabola, 0.0) if False else None
            try:
                y_expr = sp.simplify(parabola.subs({_X: x_expr, _M: root}))
                y_float = _safe_float(y_expr)
            except Exception:  # noqa: BLE001
                y_float = None
            if y_float is not None:
                x_coord, y_coord = x_float, y_float
        if x_coord is not None and y_coord is not None:
            x_nice = nice_number(sp.nsimplify(x_coord))
            y_nice = nice_number(sp.nsimplify(y_coord))
            note = (
                f"Δ = 0: đường thẳng tiếp xúc parabol tại điểm ({x_nice}; {y_nice})."
            )
        else:
            note = "Δ = 0: mốc chuyển tiếp về số giao điểm của đường thẳng và parabol."
        milestones.append(_base_milestone(root, val, kind, note, x=x_coord, y=y_coord))

    parts = (solved["intervals"], solved["points"])
    answer_plain = _format_parts(parts[0], parts[1], use_latex=False)
    answer_latex = _format_parts(parts[0], parts[1], use_latex=True)
    is_empty = not parts[0] and not parts[1]
    is_all = (
        len(parts[0]) == 1
        and _is_neg_inf(parts[0][0][0])
        and _is_pos_inf(parts[0][0][1])
        and not parts[1]
    )
    phrase = _PHRASES_INTERSECTION[condition]
    if is_empty:
        conclusion = "Vậy không có giá trị m nào thỏa mãn."
    elif is_all:
        conclusion = f"Vậy đường thẳng {phrase} với mọi số thực m."
    else:
        conclusion = f"Vậy đường thẳng {phrase} khi và chỉ khi {answer_plain}."

    parabola_math = latex(parabola)
    line_math = latex(line)
    a_text = latex(a)
    b_text = latex(b)
    c_text = latex(c)
    steps: list[dict] = [
        step(
            order=1,
            title="Lập phương trình hoành độ giao điểm",
            body=(
                "Xét điểm chung của đường thẳng và parabol: hoành độ giao điểm là nghiệm "
                "của phương trình f(x) = g(x), tức là phương trình bậc hai theo x sau."
            ),
            math=[
                rf"{parabola_math} = {line_math}",
                rf"{a_text}x^2 + ({b_text})x + ({c_text}) = 0",
            ],
            concept="Tương giao đường thẳng và parabol",
        ),
        step(
            order=2,
            title="Tính biệt thức Δ",
            body="Biệt thức của phương trình hoành độ giao điểm là Δ = b² − 4ac.",
            math=[rf"\Delta = {b_text}^2 - 4\cdot{a_text}\cdot{c_text} = {latex(delta)}"],
            kind="calculate",
            hints=["Δ = b² − 4ac"],
        ),
    ]
    order = 3
    if a.has(_M):
        a_root_texts = ", ".join(nice_number(root) for root, _ in a_roots) or "không có nghiệm thực"
        steps.append(
            step(
                order=order,
                title="Xét trường hợp a = 0",
                body=(
                    "Vì hệ số a của phương trình hoành độ giao điểm chứa m nên phải xét riêng "
                    f"a = 0. Giải a = 0 được m = {a_root_texts}; các giá trị này được đối chiếu "
                    "với điều kiện đề bài."
                ),
                math=[rf"a = 0 \Leftrightarrow m \in \{{{a_root_texts}\}}"],
                kind="derive",
            )
        )
        order += 1
    else:
        steps.append(
            step(
                order=order,
                title="Điều kiện của hệ số a",
                body=(
                    f"Hệ số a = {nice_number(a)} ≠ 0 nên phương trình hoành độ giao điểm luôn "
                    "là phương trình bậc hai với mọi m."
                ),
                math=[rf"a = {a_text} \ne 0"],
                kind="derive",
            )
        )
        order += 1

    if condition == "distinct":
        condition_text = "Để đường thẳng cắt parabol tại 2 điểm phân biệt, cần Δ > 0."
        condition_math = rf"\Delta > 0 \Leftrightarrow {latex(delta)} > 0"
    elif condition == "double":
        condition_text = "Để đường thẳng tiếp xúc parabol, cần Δ = 0."
        condition_math = rf"\Delta = 0 \Leftrightarrow {latex(delta)} = 0"
    elif condition == "none":
        condition_text = "Để đường thẳng không cắt parabol, cần Δ < 0."
        condition_math = rf"\Delta < 0 \Leftrightarrow {latex(delta)} < 0"
    else:
        condition_text = "Để đường thẳng cắt parabol, cần Δ ≥ 0."
        condition_math = rf"\Delta \ge 0 \Leftrightarrow {latex(delta)} \ge 0"
    solving_math = [condition_math]
    if delta_roots:
        roots_text = ", ".join(nice_number(root) for root, _ in delta_roots)
        solving_math.append(rf"\Delta = 0 \Leftrightarrow m = {roots_text}")
    steps.append(
        step(
            order=order,
            title="Giải điều kiện theo m",
            body=condition_text,
            math=solving_math,
            kind="calculate",
        )
    )
    order += 1
    steps.append(
        step(
            order=order,
            title="Kết luận",
            body=conclusion,
            math=[rf"m \in {answer_latex}"],
            kind="conclusion",
        )
    )

    # Vùng nhìn: quanh hoành độ tiếp xúc/đỉnh của phương trình giao điểm.
    try:
        center_expr = sp.simplify(-b / (2 * a))
        center_val = _eval_at(center_expr, initial)
    except Exception:  # noqa: BLE001
        center_val = None
    x_center = center_val if center_val is not None else 0.5
    x_low, x_high = x_center - 3.0, x_center + 3.0
    param_samples = [low, initial, high, *[item["value"] for item in milestones]]
    viewport = _viewport_for([parabola, line], x_low, x_high, param_samples)
    spec = _milestones_and_spec(
        parameter=_M,
        param_low=low,
        param_high=high,
        param_step=step_value,
        param_initial=initial,
        milestones=milestones,
        expressions=[
            {
                "id": "f1",
                "kind": "explicit",
                "expression": _format_expression(parabola),
                "color": "#4f46e5",
                "weight": 2.5,
                "label": "Parabol",
            },
            {
                "id": "f2",
                "kind": "explicit",
                "expression": _format_expression(line),
                "color": "#0d9488",
                "weight": 2.5,
                "label": "Đường thẳng",
            },
        ],
        viewport=viewport,
        title="Đường thẳng và parabol theo tham số m",
        caption=(
            "Kéo thanh trượt m để xem đường thẳng thay đổi và số giao điểm với parabol. "
            "Chạm một mốc để nhảy đúng tới giá trị tiếp xúc."
        ),
        step_ids=[item["id"] for item in steps],
    )
    return make_solution(
        topic="algebra",
        topic_label="Đại số",
        title="Tương giao đường thẳng và parabol theo tham số m",
        steps=steps,
        conclusion=conclusion,
        graph=None,
        visualizations=[spec],
    )


# ---------------------------------------------------------------------------
# Điểm vào builder
# ---------------------------------------------------------------------------

def build(question: str) -> dict | None:
    text = normalize_text(question)
    lower = text.lower()
    if not text or "m" not in lower:
        return None
    if not re.search(r"(tìm|xác định|biện luận|giá trị nào của)", lower):
        return None
    if "|" in text:
        return None
    condition = _condition_from_text(lower)
    if condition is None:
        return None

    pairs = _extract_equation_pairs(text)
    if not pairs:
        return None

    # Dạng B có 2 phương trình (parabol và đường thẳng); dạng A có 1.
    if len(pairs) >= 2 and any(key in lower for key in ("parabol", "đường thẳng", "cắt", "tiếp xúc")):
        result = _build_intersection_parameter(lower, pairs[:2], condition)
        if result is not None:
            return result
    if len(pairs) == 1:
        return _build_quadratic_parameter(lower, pairs, condition)
    return None
