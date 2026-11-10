"""Solver tất định bằng SymPy.

Khi parser tự tin về dạng bài (phương trình / hệ / bất phương trình một ẩn),
giải trực tiếp để:

- LLM nhận đáp án chính xác, không phải tự đoán;
- Đáp án cuối luôn đúng bất kể model sinh gì;
- Câu giải ngắn gọn, không cần self-consistency.

Nếu parser không chắc chắn (bài hình học, chứng minh, word problem, đại lượng
suy ra, nhiều ẩn, vô số nghiệm...), hàm trả về ``None`` và pipeline chạy
bình thường.
"""

from __future__ import annotations

import re

import sympy

from verifier import (
    _extract_equations,
    _extract_inequalities,
    _is_derived_quantity,
    _is_inequality_request,
    _is_solve_request,
    _is_system_request,
)

_REAL_DOMAIN_HINTS = (
    "số thực",
    "trên r",
    "trên tập r",
    "tập r",
    "thuộc r",
    "∈ ℝ",
    "thuộc ℝ",
    "trên ℝ",
)

_REL = {
    ">": sympy.Gt,
    "<": sympy.Lt,
    ">=": sympy.Ge,
    "<=": sympy.Le,
}


def _fmt_root(value) -> str:
    return sympy.sstr(sympy.simplify(sympy.N(value, 12) if value.has(sympy.Float) else sympy.simplify(value)))


def _sort_key(text: str):
    try:
        return (0, float(sympy.sympify(text)))
    except Exception:  # noqa: BLE001
        return (1, str(text))


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(item for item in items if item))


def _restrict_real(question: str) -> bool:
    text = str(question or "").lower()
    return any(hint in text for hint in _REAL_DOMAIN_HINTS)


_DERIVATIVE_PATTERNS = (
    re.compile(r"tính\s+đạo\s+hàm\s+của\s+(.+?)(?:[.!?]|$)", re.I | re.S),
    re.compile(r"đạo\s+hàm\s+của\s+hàm\s*(?:số\s+)?(.+?)(?:[.!?]|$)", re.I | re.S),
    re.compile(r"tính\s+đạo\s+hàm\s+(.+?)(?:[.!?]|$)", re.I | re.S),
    re.compile(r"đạo\s+hàm\s+của\s+(.+?)(?:[.!?]|$)", re.I | re.S),
)
_DIFF_PATTERNS = (
    re.compile(r"đạo\s+hàm\s+(.+?)(?:[.!?]|$)", re.I | re.S),
)
_SIMPLIFY_PATTERNS = (
    re.compile(r"rút\s+gọn\s+(?:biểu\s+thức\s+)?(.+?)(?:[.!?]|$)", re.I | re.S),
)

# Biến chính khi đề đạo hàm/rút gọn không nói rõ.
_DEFAULT_VARIABLES = ("x", "y", "t", "z")


def _main_variable(expr) -> sympy.Symbol | None:
    symbols = set(expr.free_symbols)
    for name in _DEFAULT_VARIABLES:
        symbol = sympy.Symbol(name)
        if symbol in symbols:
            return symbol
    if len(symbols) == 1:
        return next(iter(symbols))
    return None


def _try_parse_expression(raw: str):
    candidate = str(raw or "").strip()
    if not candidate or len(candidate) > 200:
        return None
    # Nếu là dạng "y = ..." / "f(x) = ...": chỉ lấy vế phải.
    if "=" in candidate:
        rhs = candidate.split("=", 1)[-1].strip()
        if rhs:
            candidate = rhs
    # Bỏ từ nối ở đầu: "của x^2 * e^x" -> "x^2 * e^x".
    candidate = re.sub(r"^của\s+", "", candidate, flags=re.I).strip()
    # Trong giải tích, "e" thường là số Euler.
    candidate = re.sub(r"\be\b", "E", candidate)
    try:
        import verifier

        return verifier._sympify_side(candidate)
    except Exception:  # noqa: BLE001 - parse thất bại: bỏ qua
        return None


def _solve_derivative(question: str) -> dict | None:
    for pattern in (*_DERIVATIVE_PATTERNS, *_DIFF_PATTERNS):
        match = pattern.search(question)
        if not match:
            continue
        expr = _try_parse_expression(match.group(1))
        if expr is None:
            continue
        symbol = _main_variable(expr)
        if symbol is None:
            continue
        try:
            derivative = sympy.diff(expr, symbol)
        except Exception:  # noqa: BLE001
            continue
        text = _fmt_root(sympy.simplify(derivative))
        if not text or len(text) > 60:
            continue
        return {"kind": "derivative", "answer": text}
    return None


def _solve_simplify(question: str) -> dict | None:
    for pattern in _SIMPLIFY_PATTERNS:
        match = pattern.search(question)
        if not match:
            continue
        expr = _try_parse_expression(match.group(1))
        if expr is None:
            continue
        try:
            simple = sympy.simplify(expr)
        except Exception:  # noqa: BLE001
            continue
        text = _fmt_root(simple)
        if not text or len(text) > 80:
            continue
        return {"kind": "simplify", "answer": text}
    return None


def _solve_single_equation(equation, question: str) -> dict | None:
    if len(equation.symbols) != 1:
        return None
    symbol = next(iter(equation.symbols))
    try:
        solutions = sympy.solve(equation.expr, symbol)
    except Exception:  # noqa: BLE001 - không giải chắc chắn được: bỏ qua
        return None

    text = str(question or "").lower()
    mentions_complex = "phức" in text
    # Mặc định đề THPT là nghiệm thực; chỉ giữ nghiệm phức khi đề hỏi rõ.
    if _restrict_real(question) or not mentions_complex:
        solutions = [sol for sol in solutions if sol.is_real is not False]

    if not solutions:
        # Phương trình đồng nhất (x = x): SymPy trả rỗng nhưng mọi x đều thoả.
        if sympy.simplify(equation.expr) == 0:
            return {"kind": "equation", "answer": "vô số nghiệm"}
        return {"kind": "equation", "answer": "vô nghiệm"}

    formatted = _dedupe([_fmt_root(sol) for sol in solutions])
    if any(len(item) > 40 for item in formatted):
        return None  # nghiệm quá phức tạp: để LLM xử lý
    if len(formatted) == 1:
        return {"kind": "equation", "answer": formatted[0]}
    return {"kind": "equation", "answer": ", ".join(sorted(formatted, key=_sort_key))}


def _solve_system(equations: list, question: str) -> dict | None:
    if len(equations) != 2:
        return None
    symbols = set()
    for equation in equations:
        symbols |= set(equation.symbols)
    if len(symbols) != 2:
        return None
    ordered = sorted(symbols, key=str)
    try:
        solutions = sympy.solve(
            [equation.expr for equation in equations], ordered, dict=True
        )
    except Exception:  # noqa: BLE001
        return None
    if not solutions:
        return {"kind": "system", "answer": "vô nghiệm"}
    if len(solutions) != 1:
        # Nhiều hoặc vô số nghiệm: để LLM xử lý, vì format đáp án phức tạp.
        return None
    pair = solutions[0]
    first, second = ordered
    return {
        "kind": "system",
        "answer": f"({_fmt_root(pair[first])}, {_fmt_root(pair[second])})",
    }


def _fmt_endpoint(value) -> str:
    if value is sympy.oo:
        return "∞"
    if value is sympy.S.NegativeInfinity or value == -sympy.oo:
        return "-∞"
    return _fmt_root(value)


def _fmt_interval(interval) -> str | None:
    try:
        left = "(" if interval.left_open else "["
        right = ")" if interval.right_open else "]"
        return f"{left}{_fmt_endpoint(interval.left)}, {_fmt_endpoint(interval.right)}{right}"
    except Exception:  # noqa: BLE001
        return None


def _fmt_solution_set(solution) -> str | None:
    if isinstance(solution, sympy.Interval):
        return _fmt_interval(solution)
    if isinstance(solution, sympy.Union):
        return " ∪ ".join(
            part for part in (_fmt_interval(arg) for arg in solution.args) if part
        )
    return None


def _solve_inequality(question: str) -> dict | None:
    inequalities = _extract_inequalities(question)
    if len(inequalities) != 1:
        return None
    inequality = inequalities[0]
    if len(inequality.symbols) != 1:
        return None
    symbol = next(iter(inequality.symbols))
    relation = _REL.get(inequality.op)
    if relation is None:
        return None
    try:
        solution = sympy.solve_univariate_inequality(
            relation(inequality.expr, 0), symbol, relational=False
        )
    except Exception:  # noqa: BLE001 - không giải chắc chắn được: bỏ qua
        return None
    if solution == sympy.S.Reals or solution is True:
        return {"kind": "inequality", "answer": "mọi số thực"}
    if solution in (sympy.S.EmptySet, False):
        return {"kind": "inequality", "answer": "vô nghiệm"}
    text = _fmt_solution_set(solution)
    if not text:
        return None
    return {"kind": "inequality", "answer": text}


def try_solve(question: str) -> dict | None:
    """Giải trực tiếp nếu parser chắc chắn, ngược lại trả ``None``."""
    text = str(question or "")
    derivative = _solve_derivative(text)
    if derivative is not None:
        return derivative
    simplification = _solve_simplify(text)
    if simplification is not None:
        return simplification

    if _is_derived_quantity(text):
        # Đại lượng suy ra (tổng đếm, số nghiệm...) không phải giá trị biến.
        return None

    try:
        if _is_system_request(text):
            equations = _extract_equations(text)
            if equations:
                result = _solve_system(equations, text)
                if result:
                    return result

        if _is_inequality_request(text):
            inequality_result = _solve_inequality(text)
            if inequality_result:
                return inequality_result

        # Bỏ các cụm chỉ miền xác định để nhận diện "giải" không nhầm thành
        # "bài toán khác".
        check_text = text
        for phrase in (
            "trên tập số thực",
            "trên tập số phức",
            "trên tập r",
            "trên tập c",
            "trên tập hợp số thực",
            "thuộc r",
            "thuộc c",
            "trên r",
            "trên c",
        ):
            check_text = re.sub(re.escape(phrase), " ", check_text, flags=re.I)

        if not _is_solve_request(check_text):
            return None
        equations = _extract_equations(text)
        if len(equations) != 1:
            return None
        return _solve_single_equation(equations[0], text)
    except Exception:  # noqa: BLE001 - solver lỗi: quay về pipeline thường
        return None
