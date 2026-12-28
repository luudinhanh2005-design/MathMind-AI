"""Math tools tất định cho MathMind-AI V2.

Mỗi tool chỉ trả kết quả khi nhận dạng được dạng bài *chắc chắn*. Nếu không
chắc chắn, trả ``None`` để pipeline để LLM xử lý — không đoán bừa.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
_ALLOWED = re.compile(r"^[0-9A-Za-z_+\-*/^().,\s√π∞]+$")
_SAFE_NAMES = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "cot": sp.cot,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "sinh": sp.sinh,
    "cosh": sp.cosh,
    "tanh": sp.tanh,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
    "pi": sp.pi,
    "e": sp.E,
    "inf": sp.oo,
}


@dataclasses.dataclass
class MathToolResult:
    kind: str
    answer: str
    method: str
    steps: list[str] = dataclasses.field(default_factory=list)
    expression: str = ""
    certain: bool = True
    data: dict[str, Any] = dataclasses.field(default_factory=dict)
    constraint_violations: list[str] = dataclasses.field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "answer": self.answer,
            "method": self.method,
            "steps": self.steps,
            "expression": self.expression,
            "certain": self.certain,
            "data": self.data,
            "constraint_violations": list(self.constraint_violations),
        }


def _clean_expr(raw: str) -> str:
    text = str(raw or "").strip()
    text = (
        text.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("√", "sqrt")
        .replace("π", "pi")
        .replace("∞", "oo")
    )
    text = re.sub(r"\\left|\\right", "", text)
    text = re.sub(r"\\[,;:!]", " ", text)
    text = re.sub(r"\\cdot|\\times", "*", text)
    text = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"((\1)/(\2))", text)
    text = text.replace("{", "(").replace("}", ")")
    text = re.sub(r"\s+", " ", text).strip(" .,;:")
    # Bỏ hậu tố tiếng Việt/đơn vị nếu dính vào biểu thức.
    text = re.sub(r"\s*(?:với|tại|khi|trên|theo)\s+.*$", "", text, flags=re.I)
    text = re.sub(r"\s*dx\s*$", "", text, flags=re.I)
    return text


def safe_parse(raw: str) -> sp.Expr | None:
    text = _clean_expr(raw)
    if not text or len(text) > 300:
        return None
    if "__" in text or not _ALLOWED.match(text):
        return None
    local = dict(_SAFE_NAMES)
    for letter in "xyzabcmntuvw":
        local.setdefault(letter, sp.Symbol(letter, real=True))
    try:
        expr = parse_expr(
            text,
            local_dict=local,
            transformations=_TRANSFORMS,
            evaluate=True,
        )
        if not isinstance(expr, sp.Expr):
            return None
        return sp.simplify(expr)
    except Exception:  # noqa: BLE001 - parser không chắc chắn
        return None


def _fmt(value: Any) -> str:
    try:
        return sp.sstr(value)
    except Exception:  # noqa: BLE001
        return str(value)


def _extract_after(text: str, patterns: list[str]) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.I)
        if match:
            return match.group(1).strip()
    return ""


def _find_variable(text: str) -> str:
    lowered = text.lower()
    match = re.search(r"(?:theo|biến)\s+([a-zA-Z])", lowered)
    if match:
        return match.group(1)
    for candidate in ("x", "t", "y", "z", "n"):
        if re.search(rf"\b{candidate}\b", lowered):
            return candidate
    return "x"


def solve_derivative(question: str) -> MathToolResult | None:
    expr_raw = _extract_after(
        question,
        [
            r"đạo\s+hàm(?:\s+cấp\s+\d+)?\s+(?:của\s+)?(?:hàm\s+số\s+)?(?:y\s*=\s*)?(.+?)(?:\s+tại\s+|\s*$)",
            r"tính\s+[dyf]\s*/\s*d[a-z]\s*(?:của\s+)?(.+)$",
        ],
    )
    if not expr_raw:
        return None
    expr = safe_parse(expr_raw)
    if expr is None:
        return None
    var = sp.Symbol(_find_variable(question), real=True)
    if var not in expr.free_symbols:
        return None
    order_match = re.search(r"đạo\s+hàm\s+cấp\s+(\d+)", question, flags=re.I)
    order = int(order_match.group(1)) if order_match else 1
    result = sp.diff(expr, var, order)
    return MathToolResult(
        kind="derivative",
        answer=_fmt(result),
        method="sympy_diff",
        expression=_fmt(expr),
        steps=[f"Đạo hàm cấp {order} theo {var}: {_fmt(result)}"],
    )


def solve_integral(question: str) -> MathToolResult | None:
    expr_raw = _extract_after(
        question,
        [
            r"tích\s+phân(?:\s+xác\s+định)?\s+(?:của\s+)?(?:hàm\s+số\s+)?(.+?)(?:\s+từ\s+|\s*$)",
            r"nguyên\s+hàm\s+(?:của\s+)?(.+)$",
        ],
    )
    if not expr_raw:
        return None
    expr = safe_parse(expr_raw)
    if expr is None:
        return None
    var = sp.Symbol(_find_variable(question), real=True)
    if var not in expr.free_symbols:
        return None
    bounds = re.search(
        r"từ\s+(-?[\w./]+)\s+(?:đến|tới)\s+(-?[\w./]+)", question, flags=re.I
    )
    if bounds and "tích phân" in question.lower():
        low = safe_parse(bounds.group(1))
        high = safe_parse(bounds.group(2))
        if low is None or high is None:
            return None
        result = sp.integrate(expr, (var, low, high))
        method = "sympy_definite_integral"
        steps = [
            f"Tính tích phân của {_fmt(expr)} theo {var}",
            f"Thay cận {_fmt(low)} → {_fmt(high)}: {_fmt(result)}",
        ]
    else:
        result = sp.integrate(expr, var)
        method = "sympy_indefinite_integral"
        steps = [f"Nguyên hàm theo {var}: {_fmt(result)} + C"]
    return MathToolResult(
        kind="integral",
        answer=_fmt(result),
        method=method,
        expression=_fmt(expr),
        steps=steps,
    )


def solve_limit(question: str) -> MathToolResult | None:
    expr_raw = _extract_after(
        question,
        [
            r"giới\s+hạn\s+(?:của\s+)?(.+?)\s+khi\s+",
            r"lim\s*(?:\(?\s*)(.+?)(?:\s*\))?\s*(?:khi|x\s*→|x\s*->)",
        ],
    )
    if not expr_raw:
        return None
    expr = safe_parse(expr_raw)
    if expr is None:
        return None
    var = sp.Symbol(_find_variable(question), real=True)
    point_match = re.search(
        r"(?:tiến\s+tới|dần\s+tới|→|->)\s*([^\s,.;]+)", question, flags=re.I
    )
    if not point_match:
        return None
    point = safe_parse(point_match.group(1))
    if point is None:
        return None
    try:
        result = sp.limit(expr, var, point)
    except Exception:  # noqa: BLE001
        return None
    return MathToolResult(
        kind="limit",
        answer=_fmt(result),
        method="sympy_limit",
        expression=_fmt(expr),
        steps=[f"Giới hạn của {_fmt(expr)} khi {var} → {_fmt(point)}: {_fmt(result)}"],
    )


def solve_graph(question: str) -> MathToolResult | None:
    if not re.search(r"(vẽ|khảo\s+sát|đồ\s+thị)", question, flags=re.I):
        return None
    expr_raw = _extract_after(
        question,
        [r"y\s*=\s*(.+)$", r"hàm\s+số\s+(.+)$"],
    )
    if not expr_raw:
        return None
    expr_raw = re.sub(r"^y\s*=\s*", "", expr_raw, flags=re.I)
    expr = safe_parse(expr_raw)
    if expr is None:
        return None
    var = sp.Symbol("x", real=True)
    if var not in expr.free_symbols:
        return None
    try:
        derivative = sp.diff(expr, var)
        critical = [item for item in sp.solve(derivative, var) if item.is_real]
        samples = [
            [round(float(xv), 4), round(float(expr.subs(var, xv)), 4)]
            for xv in [i / 4 for i in range(-40, 41)]
        ]
    except Exception:  # noqa: BLE001
        return None
    return MathToolResult(
        kind="graph",
        answer=_fmt(expr),
        method="sympy_graph",
        expression=_fmt(expr),
        steps=[
            f"Đạo hàm: {_fmt(derivative)}",
            "Điểm tới hạn: " + (", ".join(_fmt(x) for x in critical) or "không có"),
        ],
        data={"samples": samples, "critical_points": [_fmt(x) for x in critical]},
    )


_GEOMETRY_QUESTION_RE = re.compile(
    r"\b(?:điểm|toạ\s+độ|tọa\s+độ|tam\s+giác|đường\s+thẳng|trục|parabol|đồ\s+thị|hình|đỉnh)\b",
    flags=re.IGNORECASE,
)


def solve_combinatorics(question: str) -> MathToolResult | None:
    lowered = question.lower()
    # Standard C(n, k) / A(n, k): first argument is n, second is k.
    # Bỏ qua khi đề nói về điểm/toạ độ: "A(3, 3)" là tên điểm, không phải
    # chỉnh hợp, và "C(5, 0)" là đỉnh tam giác, không phải tổ hợp.
    match = (
        None
        if _GEOMETRY_QUESTION_RE.search(question)
        else re.search(r"([ca])\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", lowered)
    )
    if match:
        letter = match.group(1)
        n, k = int(match.group(2)), int(match.group(3))
        if 0 <= k <= n:
            if letter == "c":
                value = sp.binomial(n, k)
                return MathToolResult(
                    kind="combination",
                    answer=_fmt(value),
                    method="sympy_binomial",
                    steps=[f"C({n}, {k}) = {value}"],
                )
            value = sp.factorial(n) / sp.factorial(n - k)
            return MathToolResult(
                kind="permutation",
                answer=_fmt(value),
                method="sympy_permutation",
                steps=[f"A({n}, {k}) = {value}"],
            )
    # Tổ hợp: C(n,k) / "tổ hợp chập k của n" / "chọn k ... từ n"
    patterns = [
        r"tổ\s+hợp\s+chập\s+(\d+)\s+của\s+(\d+)",
        r"chọn\s+(\d+)\s+(?:người|học\s+sinh|vật|số|phần\s+tử)?\s*từ\s+(\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, lowered)
        if match:
            k, n = int(match.group(1)), int(match.group(2))
            if 0 <= k <= n:
                value = sp.binomial(n, k)
                return MathToolResult(
                    kind="combination",
                    answer=_fmt(value),
                    method="sympy_binomial",
                    steps=[f"C({n}, {k}) = {value}"],
                )
    # Chỉnh hợp
    for pattern in [
        r"chỉnh\s+hợp\s+chập\s+(\d+)\s+của\s+(\d+)",
    ]:
        match = re.search(pattern, lowered)
        if match:
            k, n = int(match.group(1)), int(match.group(2))
            if 0 <= k <= n:
                value = sp.factorial(n) / sp.factorial(n - k)
                return MathToolResult(
                    kind="permutation",
                    answer=_fmt(value),
                    method="sympy_permutation",
                    steps=[f"A({n}, {k}) = {value}"],
                )
    # Giai thừa đơn giản
    match = re.search(r"\b(\d{1,4})\s*!", lowered)
    if match and "tính" in lowered:
        n = int(match.group(1))
        return MathToolResult(
            kind="factorial",
            answer=_fmt(sp.factorial(n)),
            method="sympy_factorial",
            steps=[f"{n}! = {sp.factorial(n)}"],
        )
    return None


def solve_number_theory(question: str) -> MathToolResult | None:
    lowered = question.lower()
    match = re.search(r"(?:[uư]cln|gcd)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", lowered)
    if match:
        a, b = int(match.group(1)), int(match.group(2))
        return MathToolResult(
            kind="gcd",
            answer=str(sp.gcd(a, b)),
            method="sympy_gcd",
            steps=[f"ƯCLN({a}, {b}) = {sp.gcd(a, b)}"],
        )
    match = re.search(r"(?:bcnn|lcm)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", lowered)
    if match:
        a, b = int(match.group(1)), int(match.group(2))
        return MathToolResult(
            kind="lcm",
            answer=str(sp.lcm(a, b)),
            method="sympy_lcm",
            steps=[f"BCNN({a}, {b}) = {sp.lcm(a, b)}"],
        )
    match = re.search(r"(?:phân\s+tích|thừa\s+số\s+nguyên\s+tố)\D*(\d+)", lowered)
    if match:
        n = int(match.group(1))
        if n > 10**9:
            return None
        factors = sp.factorint(n)
        parts = []
        for prime, power in sorted(factors.items()):
            parts.append(f"{prime}^{power}" if power > 1 else str(prime))
        return MathToolResult(
            kind="prime_factorization",
            answer=" × ".join(parts),
            method="sympy_factorint",
            steps=[f"{n} = " + " × ".join(parts)],
        )
    match = re.search(r"(?:kiểm\s+tra\s+)?(\d+)\s+(?:có\s+phải\s+)?(?:là\s+)?số\s+nguyên\s+tố", lowered)
    if match:
        n = int(match.group(1))
        if n > 10**12:
            return None
        is_prime = sp.isprime(n)
        return MathToolResult(
            kind="primality",
            answer="có" if is_prime else "không",
            method="sympy_isprime",
            steps=[f"{n} {'là' if is_prime else 'không là'} số nguyên tố"],
        )
    match = re.search(
        r"(\d+)\s*\^\s*(\d+)\s*(?:mod|chia\s+lấy\s+dư\s+cho)\s*(\d+)",
        lowered,
    )
    if match:
        base, exponent, modulus = (int(match.group(i)) for i in (1, 2, 3))
        value = pow(base, exponent, modulus)
        return MathToolResult(
            kind="modular_exponent",
            answer=str(value),
            method="pow_mod",
            steps=[f"{base}^{exponent} mod {modulus} = {value}"],
        )
    return None


def _steps_enabled() -> bool:
    """Bật kiểm tra từng bước (mặc định bật, tắt bằng ``MATH_CONSTRAINTS_STEPS=0``)."""

    import os

    value = os.environ.get("MATH_CONSTRAINTS_STEPS", "1").strip().lower()
    return value in {"1", "true", "yes", "on"}


def _apply_constraint_guards(question: str, result: MathToolResult) -> MathToolResult:
    """Đánh dấu ``certain=False`` nếu đáp án vi phạm ràng buộc chắc chắn.

    Chỉ áp dụng trên đáp án cuối cùng; mọi trường hợp không chắc chắn đều
    được bỏ qua (UNKNOWN), tránh chấm oan.
    """

    try:
        from math_constraints import check_answer, check_roots, split_root_text
        from math_constraints.status import Status
    except Exception:  # noqa: BLE001 - thiếu package thì giữ nguyên hành vi cũ
        return result

    violations: list[str] = []
    steps_text = "\n".join(str(step) for step in (result.steps or []))
    solution = steps_text if (_steps_enabled() and steps_text.strip()) else None

    # Pipeline mới (mặc định tắt): gom mọi rule deterministic vào một chỗ.
    try:
        from math_constraints.pipeline import evaluate_answer, is_pipeline_enabled

        if is_pipeline_enabled():
            roots = (
                split_root_text(result.answer or "")
                if result.kind == "equation"
                else None
            )
            report = evaluate_answer(
                question, result.answer, roots, solution=solution
            )
            violations.extend(report.get_failure_reasons())
            if violations:
                result.constraint_violations = list(dict.fromkeys(violations))
                result.certain = False
            return result
    except Exception:  # noqa: BLE001 - pipeline lỗi thì rơi về hành vi cũ
        pass

    try:
        report = check_answer(question, result.answer)
        violations.extend(report.get_failure_reasons())
    except Exception:  # noqa: BLE001 - lỗi kiểm tra không được làm hỏng request
        pass

    if result.kind == "equation":
        roots = split_root_text(result.answer or "")
        if roots:
            try:
                for item in check_roots(question, roots):
                    if item.status is Status.FAIL:
                        violations.append(f"[{item.rule_id}] {item.message}")
            except Exception:  # noqa: BLE001
                pass

    if solution:
        try:
            from math_constraints import check_solution_steps

            for item in check_solution_steps(solution):
                if item.status is Status.FAIL:
                    violations.append(f"[{item.rule_id}] {item.message}")
        except Exception:  # noqa: BLE001
            pass

    if violations:
        # Giữ đáp án gốc để debug nhưng đánh dấu không chắc chắn để pipeline
        # chuyển sang xác minh/fallback thay vì dùng ngay.
        result.constraint_violations = list(dict.fromkeys(violations))
        result.certain = False
    return result


def solve_algebra(question: str) -> MathToolResult | None:
    try:
        from solver_first import try_solve
    except Exception:  # noqa: BLE001
        return None
    result = try_solve(question)
    if not result:
        return None
    kind = str(result.get("kind", "algebra"))
    if kind not in {"equation", "system", "inequality", "derivative", "simplify"}:
        return None
    tool_result = MathToolResult(
        kind=kind,
        answer=str(result.get("answer", "")),
        method="sympy_solver_first",
        steps=list(result.get("steps", []) or []),
        certain=True,
    )
    return _apply_constraint_guards(question, tool_result)


def solve(question: str) -> MathToolResult | None:
    """Chạy các tool theo thứ tự ưu tiên; trả None nếu không chắc chắn."""
    from verifier import asks_derived_quantity

    if asks_derived_quantity(question):
        return None
    for tool in (
        solve_combinatorics,
        solve_number_theory,
        solve_limit,
        solve_integral,
        solve_derivative,
        solve_graph,
        solve_algebra,
    ):
        try:
            result = tool(question)
        except Exception:  # noqa: BLE001 - tool lỗi không được làm hỏng request
            result = None
        if result is not None and result.certain:
            return result
    return None
