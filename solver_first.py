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
import unicodedata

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


def _intervals_of(solution) -> list:
    if isinstance(solution, sympy.Interval):
        return [solution]
    if isinstance(solution, sympy.Union):
        out = []
        for arg in solution.args:
            out.extend(_intervals_of(arg))
        return out
    return []


def _intersect_interval(a, b):
    left, left_open = a.left, a.left_open
    if b.left > left or (b.left == left and b.left_open and not left_open):
        left, left_open = b.left, b.left_open
    right, right_open = a.right, a.right_open
    if b.right < right or (b.right == right and b.right_open and not right_open):
        right, right_open = b.right, b.right_open
    if left is None or right is None or left >= right:
        return None
    return sympy.Interval(left, right, left_open=left_open, right_open=right_open)


def _solve_inequalities(inequalities: list) -> dict | None:
    """Giai nhieu nhieu buong phuong trinh (AND) -> cap tap nghiem giao nhau."""
    if not inequalities:
        return None
    solved: list = []
    for ineq in inequalities:
        if len(ineq.symbols) != 1:
            return None
        symbol = next(iter(ineq.symbols))
        relation = _REL.get(ineq.op)
        if relation is None:
            return None
        try:
            solution = sympy.solve_univariate_inequality(
                relation(ineq.expr, 0), symbol, relational=False
            )
        except Exception:  # noqa: BLE001 - khong giai duoc: bo qua
            return None
        if solution is True or solution == sympy.S.Reals:
            return {"kind": "inequality", "answer": "moi so thuc"}
        if solution in (sympy.S.EmptySet, False):
            return {"kind": "inequality", "answer": "vo nghiem"}
        intervals = _intervals_of(solution)
        if not intervals:
            return None
        solved.append(intervals)

    if len(solved) == 1:
        intervals = solved[0]
        if len(intervals) == 1:
            text = _fmt_solution_set(intervals[0])
        else:
            text = " \u2214 ".join(_fmt_solution_set(item) for item in intervals if item)
        if not text:
            return None
        return {"kind": "inequality", "answer": text}

    current: list = []
    for intervals in solved:
        if not current:
            current = list(intervals)
            continue
        merged: list = []
        for a in current:
            for b in intervals:
                inter = _intersect_interval(a, b)
                if inter is not None:
                    merged.append(inter)
        current = merged
    if not current:
        return {"kind": "inequality", "answer": "vo nghiem"}
    first = current[0]
    if len(current) == 1:
        text = _fmt_solution_set(first)
    else:
        text = " \u2214 ".join(_fmt_solution_set(item) for item in current if item)
    if not text:
        return None
    return {"kind": "inequality", "answer": text}


def _solve_inequality(question: str) -> dict | None:
    """Giai bat phuong trinh (co the gom nhieu dieu kien)."""
    return _solve_inequalities(_extract_inequalities(question))


_GEOMETRY_WORDS = (
    "dien tich",
    "chu vi",
    "hinh hoc",
    "tam giac",
    "hinh tron",
    "hinh cau",
    "hinh chu nhat",
    "hinh hop",
    "hinh chop",
    "hinh thang",
    "hinh vuong",
)


def _norm_key(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", str(text).lower())
    cleaned = "".join(ch for ch in decomposed if ch.isascii() and (ch.isalnum() or ch == " "))
    return " ".join(cleaned.split())


def _fmt_number(value) -> str:
    number = float(value)
    if number == int(number):
        return str(int(number))
    return f"{number:.2f}"


def _solve_geometry(question: str) -> dict | None:
    """Giai bai toan hinh hoc co ban (dien tich / chu vi) bang dinh luat."""
    text = str(question or "")
    key = _norm_key(text)
    if not any(w in key for w in _GEOMETRY_WORDS):
        return None
    nums: list = []
    for match in re.finditer(r"\d+(?:\.\d+)?", text):
        value = float(match.group())
        if not nums or abs(nums[-1] - value) > 1e-9:
            nums.append(value)
    if not nums:
        return None

    def _num(idx: int):
        return sympy.Rational(str(nums[idx])) if idx < len(nums) else None

    wants_perimeter = "chu vi" in key
    wants_area = "dien tich" in key

    # Hinh tron / hinh cau: C = 2*pi*r, S = pi*r^2
    if "hinh tron" in key or "hinh cau" in key:
        radius = _num(0)
        if radius is None:
            return None
        if wants_perimeter:
            return {"kind": "geometry", "answer": _fmt_number(2 * sympy.pi * radius)}
        return {"kind": "geometry", "answer": _fmt_number(sympy.pi * radius * radius)}

    # Tam giac: chu vi = tong 3 canh; dien tich = c1 * c2 / 2
    if "tam giac" in key:
        if wants_perimeter and len(nums) >= 3:
            return {"kind": "geometry", "answer": _fmt_number(sum(sympy.Rational(str(n)) for n in nums[:3]))}
        if len(nums) >= 2:
            base, height = sympy.Rational(str(nums[0])), sympy.Rational(str(nums[1]))
            return {"kind": "geometry", "answer": _fmt_number(base * height / 2)}

    # Hinh chu nhat / hinh vuong / hinh hop
    if "hinh chu nhat" in key or "hinh vuong" in key or "hinh hop" in key:
        if len(nums) < 2:
            return None
        a, b = sympy.Rational(str(nums[0])), sympy.Rational(str(nums[1]))
        if wants_area:
            return {"kind": "geometry", "answer": _fmt_number(a * b)}
        if wants_perimeter:
            return {"kind": "geometry", "answer": _fmt_number(2 * (a + b))}

    # Hinh thang: S = (n + c) * cao / 2
    if wants_area and "hinh thang" in key and len(nums) >= 3:
        a, b, h = sympy.Rational(str(nums[0])), sympy.Rational(str(nums[1])), sympy.Rational(str(nums[2]))
        return {"kind": "geometry", "answer": _fmt_number((a + b) * h / 2)}

    return None


def try_solve(question: str) -> dict | None:
    """Giải trực tiếp nếu parser chắc chắn, ngược lại trả ``None``."""
    text = str(question or "")
    geometry_result = _solve_geometry(text)
    if geometry_result is not None:
        return geometry_result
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
            inequalities = _extract_inequalities(text)
            inequality_result = _solve_inequalities(inequalities)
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
