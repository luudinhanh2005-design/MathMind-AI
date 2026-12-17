"""Rule đại số P2 (ALG-01, ALG-02).

Thiết kế an toàn, tương tự geometry_rules.py:

- Tất cả hàm chỉ kết luận ``FAIL`` khi tính toán chắc chắn; thiếu dữ kiện hoặc
  ngữ cảnh không rõ trả ``UNKNOWN``.
- Không tự sửa đáp án; chỉ là cổng chặn / lý do cảnh báo.
- Các hàm ``from_text`` đọc đề bằng regex **thận trọng**; nếu không parse được
  hệ số rõ ràng thì trả ``UNKNOWN`` (hoặc danh sách rỗng).
"""

from __future__ import annotations

import math
import re
from typing import Iterable

import sympy as sp

from .context import normalize_text
from .parser import (
    extract_equations,
    extract_variable,
    normalize_latex,
    parse_expression,
    to_float,
)
from .status import (
    ConstraintResult,
    Status,
    fail_result,
    pass_result,
    unknown_result,
)

_TOL = 1e-7
_NUM = r"-?\d+(?:[.,]\d+)?"


def _num(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _coef(expr: sp.Expr, var: sp.Symbol, power: int) -> float | None:
    """Lấy hệ số của ``var**power``; ``None`` nếu không xác định được."""

    try:
        poly = sp.Poly(sp.expand(expr), var)
    except Exception:  # noqa: BLE001
        return None
    try:
        value = float(poly.nth(power))
    except Exception:  # noqa: BLE001
        return None
    if not math.isfinite(value):
        return None
    return value


def check_quadratic_discriminant(a: float, b: float, c: float) -> ConstraintResult:
    """ALG-01: phương trình bậc hai ``ax²+bx+c=0`` có nghiệm thực đòi hỏi ``Δ = b²-4ac ≥ 0``.

    ``Δ < 0`` nhưng đáp án khẳng định có nghiệm thực -> ``FAIL``.
    """

    coefficients = [_num(a), _num(b), _num(c)]
    if any(value is None for value in coefficients):
        return unknown_result("ALG-01", "Không đọc được hệ số a, b, c.")
    a, b, c = coefficients  # type: ignore[assignment]
    if a == 0:
        return unknown_result("ALG-01", "a = 0: không phải phương trình bậc hai.")
    delta = b * b - 4 * a * c
    if delta < -_TOL:
        return fail_result(
            "ALG-01",
            f"Δ = {delta:g} < 0: phương trình vô nghiệm thực.",
            offending_value={"a": a, "b": b, "c": c, "delta": delta},
        )
    return pass_result("ALG-01", f"Δ = {delta:g} ≥ 0: có nghiệm thực.")


def check_vieta(
    a: float,
    b: float,
    c: float,
    roots: Iterable[float],
    tolerances: Iterable[float] | None = None,
) -> ConstraintResult:
    """ALG-01: Vieta — tổng/tích các nghiệm phải khớp hệ số.

    Với ``x1, x2``: ``x1+x2 = -b/a``, ``x1·x2 = c/a``.

    ``tolerances`` là sai số cho phép của từng nghiệm (thường lấy từ
    ``precision.root_tolerance``). Nếu nghiệm là số làm tròn mà vẫn lệch, trả
    ``UNKNOWN`` thay vì ``FAIL`` để tránh chấm oan.
    """

    coefficients = [_num(a), _num(b), _num(c)]
    root_values = [_num(root) for root in roots]
    if any(value is None for value in coefficients):
        return unknown_result("ALG-01", "Không đọc được hệ số a, b, c.")
    if any(value is None for value in root_values) or len(root_values) != 2:
        return unknown_result("ALG-01", "Không đọc được đủ hai nghiệm để kiểm tra Vieta.")
    a, b, c = coefficients  # type: ignore[assignment]
    r1, r2 = root_values  # type: ignore[misc]
    if a == 0:
        return unknown_result("ALG-01", "a = 0: không áp dụng Vieta bậc hai.")

    if tolerances is None:
        root_tolerances = [1e-9, 1e-9]
    else:
        root_tolerances = [max(float(value), 1e-9) for value in tolerances]
        if len(root_tolerances) != 2:
            root_tolerances = [1e-9, 1e-9]

    sum_target = -b / a
    prod_target = c / a
    sum_tolerance = max(
        _TOL * max(1.0, abs(sum_target)),
        root_tolerances[0] + root_tolerances[1],
    )
    prod_tolerance = max(
        _TOL * max(1.0, abs(prod_target)),
        abs(r1) * root_tolerances[1]
        + abs(r2) * root_tolerances[0]
        + root_tolerances[0] * root_tolerances[1],
    )
    sum_ok = abs((r1 + r2) - sum_target) <= sum_tolerance
    prod_ok = abs(r1 * r2 - prod_target) <= prod_tolerance
    if not (sum_ok and prod_ok):
        if any(tolerance > 1e-9 for tolerance in root_tolerances):
            return unknown_result(
                "ALG-01",
                "Hai nghiệm là số làm tròn: không kết luận sai hệ thức Vieta.",
            )
        return fail_result(
            "ALG-01",
            "Hai nghiệm không thỏa mãn hệ thức Vieta (x1+x2 = -b/a, x1·x2 = c/a).",
            offending_value={
                "a": a,
                "b": b,
                "c": c,
                "x1+x2": r1 + r2,
                "-b/a": sum_target,
                "x1*x2": r1 * r2,
                "c/a": prod_target,
            },
        )
    return pass_result("ALG-01", "Hai nghiệm thỏa mãn hệ thức Vieta.")


def check_quadratic_sign_case(
    a: float,
    b: float,
    c: float,
    case: str,
) -> ConstraintResult:
    """ALG-05: kiểm tra kết luận về dấu/hệ nghiệm của phương trình bậc hai."""

    coefficients = [_num(a), _num(b), _num(c)]
    if any(value is None for value in coefficients):
        return unknown_result("ALG-05", "Không đọc được hệ số a, b, c.")
    a, b, c = coefficients  # type: ignore[assignment]
    if a == 0:
        return unknown_result("ALG-05", "a = 0: không phải phương trình bậc hai.")

    delta = b * b - 4 * a * c
    key = str(case or "").strip().lower()
    if key == "opposite_signs":
        ok = a * c < 0
    elif key == "both_positive":
        ok = delta >= -_TOL and -b / a > 0 and c / a > 0
    elif key == "both_negative":
        ok = delta >= -_TOL and -b / a < 0 and c / a > 0
    elif key == "double_root":
        ok = abs(delta) <= _TOL
    elif key == "no_real":
        ok = delta < -_TOL
    else:
        return unknown_result("ALG-05", "Chưa xác định được kết luận cần kiểm tra.")

    payload = {"a": a, "b": b, "c": c, "delta": delta, "case": key}
    if not ok:
        return fail_result(
            "ALG-05",
            "Kết luận về nghiệm của phương trình bậc hai không khớp hệ số.",
            offending_value=payload,
        )
    return pass_result("ALG-05", "Kết luận về nghiệm của phương trình bậc hai khớp hệ số.")


_QUADRATIC_CLAIMS = (
    ("opposite_signs", ("trai dau",)),
    ("both_positive", ("hai nghiem duong", "2 nghiem duong", "cung duong")),
    ("both_negative", ("hai nghiem am", "2 nghiem am", "cung am")),
    ("double_root", ("nghiem kep",)),
    ("no_real", ("vo nghiem", "khong co nghiem thuc")),
)


def check_quadratic_claim_from_text(
    question: str, answer: str
) -> ConstraintResult | None:
    """ALG-05 từ text: kiểm tra câu trả lời mô tả nghiệm bậc hai."""

    normalized_answer = normalize_text(answer or "")
    if not normalized_answer:
        return None

    claim = None
    for key, patterns in _QUADRATIC_CLAIMS:
        if any(pattern in normalized_answer for pattern in patterns):
            claim = key
            break
    if claim is None:
        return None

    normalized_question = normalize_text(question or "")
    if "he phuong trinh" in normalized_question:
        return None

    parsed = _quadratic_coefficients_from_text(question)
    if parsed is None:
        return None
    a, b, c = parsed
    return check_quadratic_sign_case(a, b, c, claim)


def check_sin_cos_equation(a: float, b: float, c: float) -> ConstraintResult:
    """ALG-02: ``a·sin x + b·cos x = c`` có nghiệm thực đòi hỏi ``a² + b² ≥ c²``.

    Vì giá trị lớn nhất của ``a·sin x + b·cos x`` là ``sqrt(a² + b²)``.
    """

    values = [_num(a), _num(b), _num(c)]
    if any(value is None for value in values):
        return unknown_result("ALG-02", "Không đọc được hệ số a, b, c.")
    a, b, c = values  # type: ignore[assignment]
    amplitude = math.sqrt(a * a + b * b)
    if c > amplitude + _TOL:
        return fail_result(
            "ALG-02",
            f"a·sin x + b·cos x = c vô nghiệm vì c={c:g} > sqrt(a²+b²)={amplitude:g}.",
            offending_value={"a": a, "b": b, "c": c, "amplitude": amplitude},
        )
    return pass_result(
        "ALG-02", f"c={c:g} ≤ sqrt(a²+b²)={amplitude:g}: có thể có nghiệm."
    )


# ---------------------------------------------------------------------------
# Text extraction (conservative)
# ---------------------------------------------------------------------------

def _quadratic_coefficients_from_expressions(expressions, var):
    """Trích ``(a, b, c)`` từ danh sách biểu thức đã parse."""

    if var is None:
        return None
    for expr in expressions or []:
        try:
            poly = sp.Poly(sp.expand(expr), var)
        except Exception:  # noqa: BLE001
            continue
        if poly.degree() != 2:
            continue
        a = _coef(expr, var, 2)
        b = _coef(expr, var, 1)
        c = _coef(expr, var, 0)
        if a is None or b is None or c is None:
            continue
        return a, b, c
    return None


def _quadratic_coefficients_from_text(question: str):
    """Trích (a, b, c) từ phương trình bậc hai trong đề; ``None`` nếu không rõ."""

    equations = extract_equations(question or "")
    expressions = [left - right for left, right in equations]
    var = extract_variable(expressions)
    return _quadratic_coefficients_from_expressions(expressions, var)


def check_quadratic_from_expressions(
    expressions,
    var,
    roots: Iterable[float],
    tolerances: Iterable[float] | None = None,
) -> list[ConstraintResult]:
    """ALG-01 từ biểu thức đã parse (tránh parse lại đề)."""

    parsed = _quadratic_coefficients_from_expressions(expressions, var)
    if parsed is None:
        return []
    a, b, c = parsed
    return [
        check_quadratic_discriminant(a, b, c),
        check_vieta(a, b, c, roots, tolerances),
    ]


def check_quadratic_from_text(
    question: str,
    roots: Iterable[float],
    tolerances: Iterable[float] | None = None,
) -> list[ConstraintResult]:
    """ALG-01 từ đề: Δ + Vieta. Trả danh sách (có thể rỗng nếu không nhận diện được)."""

    equations = extract_equations(question or "")
    expressions = [left - right for left, right in equations]
    var = extract_variable(expressions)
    return check_quadratic_from_expressions(expressions, var, roots, tolerances)


_TRIG_ARG = r"(?:\([^()]*\)|[a-zA-Z0-9_]+)"
_COEFF_PATTERN = r"[+-]?(?:\d+(?:\.\d+)?)?"


def _parse_coefficient(text: str) -> float | None:
    value = (text or "").strip()
    if value in ("", "+"):
        return 1.0
    if value == "-":
        return -1.0
    return _num(value)


def _sin_cos_coefficients_from_text(question: str) -> tuple[float, float, float] | None:
    """Trích (a, b, c) từ ``a sin u + b cos v = c`` (hỗ trợ hệ số 1 ẩn)."""

    text = normalize_latex(question or "").replace(" ", "")
    if "sin" not in text or "cos" not in text or "=" not in text:
        return None
    pattern = re.compile(
        rf"(?P<k1>{_COEFF_PATTERN})\*?(?P<f1>sin|cos){_TRIG_ARG}"
        rf"(?P<sign>[+-])(?P<k2>{_COEFF_PATTERN})\*?(?P<f2>sin|cos){_TRIG_ARG}"
        rf"=(?P<c>[+-]?\d+(?:\.\d+)?)"
    )
    match = pattern.search(text)
    if not match:
        return None
    if {match.group("f1"), match.group("f2")} != {"sin", "cos"}:
        return None
    k1 = _parse_coefficient(match.group("k1"))
    k2 = _parse_coefficient(match.group("sign") + match.group("k2"))
    c = _num(match.group("c"))
    if k1 is None or k2 is None or c is None:
        return None
    return k1, k2, c


def check_sin_cos_from_text(question: str) -> ConstraintResult | None:
    """ALG-02 từ đề: kiểm tra a² + b² ≥ c². ``None`` nếu không nhận diện được."""

    parsed = _sin_cos_coefficients_from_text(question)
    if parsed is None:
        return None
    a, b, c = parsed
    return check_sin_cos_equation(a, b, c)


# ---------------------------------------------------------------------------
# ALG-03: sin x = m / cos x = m (miền giá trị [-1; 1])
# ---------------------------------------------------------------------------

_TRIG_SIDE_RE = re.compile(
    r"^(?P<coef>[+-]?(?:\d+(?:\.\d+)?)?)\s*\*?\s*"
    r"(?P<func>sin|cos)\s*"
    r"(?:\(\s*(?P<arg_paren>[^()]+?)\s*\)|(?P<arg_plain>[a-zA-Z][a-zA-Z0-9_]*))\s*$"
)
# sin²x / sin^2 x / cos^2(x): không áp dụng rule bậc nhất.
_SQUARED_TRIG_RE = re.compile(r"(?:sin|cos)\s*(?:\^|\*\*)\s*\d|(?:sin|cos)²")


def check_sin_cos_value(func: str, coefficient: float, rhs: float) -> ConstraintResult:
    """ALG-03: ``k·sin x = c`` (hoặc cos) chỉ có nghiệm khi ``|c/k| ≤ 1``."""

    values = [_num(coefficient), _num(rhs)]
    if any(value is None for value in values):
        return unknown_result("ALG-03", "Không đọc được hệ số phương trình lượng giác.")
    coefficient, rhs = values  # type: ignore[assignment]
    if coefficient == 0:
        return unknown_result("ALG-03", "Hệ số bằng 0: không phải phương trình lượng giác.")
    ratio = rhs / coefficient
    if abs(ratio) > 1 + _TOL:
        return fail_result(
            "ALG-03",
            f"{func} x = {ratio:g} vô nghiệm vì |{ratio:g}| > 1.",
            offending_value={"func": func, "coefficient": coefficient, "rhs": rhs, "ratio": ratio},
        )
    return pass_result(
        "ALG-03", f"{func} x = {ratio:g} nằm trong miền giá trị [-1; 1]."
    )


def _trig_side(side: str) -> tuple[str, float] | None:
    """Nhận diện một vế dạng ``k·sin(u)`` / ``k·cos(u)``; ``None`` nếu không rõ."""

    match = _TRIG_SIDE_RE.match((side or "").strip())
    if not match:
        return None
    argument = match.group("arg_paren") or match.group("arg_plain")
    if not argument or not argument.strip():
        return None
    coefficient_text = match.group("coef")
    if coefficient_text in ("", "+"):
        coefficient = 1.0
    elif coefficient_text == "-":
        coefficient = -1.0
    else:
        coefficient = _num(coefficient_text)
    if coefficient is None:
        return None
    return match.group("func"), coefficient


def _constant_value(text: str) -> float | None:
    expression = parse_expression(text)
    if expression is None or expression.free_symbols:
        return None
    return to_float(expression)


def _parameterized_quadratic(
    question: str, var: str = "x", param: str = "m"
) -> tuple | None:
    """Trích hệ số (a, b, c) từ phương trình chứa tham số dùng sympy.Poly.

    Dùng extract_equations để lấy phương trình từ text, tránh văn bản Việt.
    Fallback: dùng parse_expression trực tiếp trên đoạn chứa '='.
    Trả về (a_expr, b_expr, c_expr) là các sympy.Expr (có thể chứa tham số).
    ``None`` nếu không parse được.
    """
    from .parser import extract_equations, parse_expression

    equations = extract_equations(question or "")
    expressions: list[sp.Expr] = []
    if equations:
        for left_expr, right_expr in equations:
            expressions.append(left_expr - right_expr)
    else:
        # Fallback: parse trực tiếp từ các phương trình trong đề
        for phrase in ("= 0", "=0", "= 0."):
            idx = (question or "").find(phrase)
            if idx <= 0:
                continue
            # Lấy đoạn ngắn phía trước dấu =
            segment = question[max(0, idx - 60):idx + 3].strip()
            # Tìm vị trí bắt đầu: trước số/hệ số hoặc trước '('
            start = 0
            for sep in (";", ",", ". "):
                pos = segment.rfind(sep, 0, len(segment) - 20)
                if pos > start:
                    start = pos + 1
            expr_text = segment[start:].replace("= 0", "").replace("=0", "").strip()
            if not expr_text:
                continue
            parsed = parse_expression(expr_text)
            if parsed is not None:
                expressions.append(parsed)

    if not expressions:
        return None

    x = sp.Symbol(var)
    param_sym = sp.Symbol(param)

    for expr in expressions:
        try:
            poly = sp.Poly(sp.expand(expr), x)
        except Exception:
            continue
        if poly.degree() != 2:
            continue
        try:
            a_expr = poly.nth(2)
            b_expr = poly.nth(1)
            c_expr = poly.nth(0)
        except Exception:
            continue
        # Kiểm tra: chỉ chứa tham số và hằng số
        all_symbols: set[sp.Symbol] = set()
        for e in (a_expr, b_expr, c_expr):
            all_symbols |= e.free_symbols
        extra = all_symbols - {param_sym}
        if extra:
            continue
        return (a_expr, b_expr, c_expr)

    return None

    return None


def _to_float_sympy(expr) -> float | None:
    """Chuyển biểu thức sympy sang float nếu nó là hằng số (không chứa tham số)."""
    if expr.is_Number:
        return float(expr)
    if expr.free_symbols:
        return None
    try:
        return float(expr)
    except Exception:
        return None


def _eval_with_param(expr, param_sym: sp.Symbol, param_value: float) -> float:
    """Thế giá trị tham số vào biểu thức, trả về float."""
    substituted = expr.subs(param_sym, param_value)
    return float(sp.N(substituted))


def _check_param_condition(
    a_expr,
    b_expr,
    c_expr,
    param_sym: sp.Symbol,
    param_values: list[float],
    condition: str,
    distinct: bool,
) -> list[ConstraintResult]:
    """ALG-04/05: Kiểm tra điều kiện tham số cho phương trình bậc hai.

    Thế từng giá trị tham số vào (a,b,c), kiểm tra điều kiện.
    Trả FAIL nếu BẤT KỲ giá trị nào vi phạm.
    """
    results: list[ConstraintResult] = []
    for pval in param_values:
        a = _eval_with_param(a_expr, param_sym, pval)
        b = _eval_with_param(b_expr, param_sym, pval)
        c = _eval_with_param(c_expr, param_sym, pval)
        result = _check_single_param_value(a, b, c, pval, condition, distinct)
        if result.status is Status.FAIL:
            return [result]
        results.append(result)
    return results


def _check_single_param_value(
    a: float, b: float, c: float, pval: float, condition: str, distinct: bool
) -> ConstraintResult:
    """Kiểm tra một giá trị tham số đơn lẻ với điều kiện đã cho."""

    # Xác định delta
    delta = b * b - 4 * a * c

    # Kiểm tra a == 0 (suy biến bậc nhất)
    if abs(a) <= _TOL:
        return _check_linear_case(b, c, pval, condition, distinct)

    # Bậc 2:
    if condition == "double_root":
        ok = abs(delta) <= _TOL
    elif condition == "no_real":
        ok = delta < -_TOL
    elif condition == "has_root":
        ok = delta >= -_TOL
    elif condition == "two_distinct_roots":
        ok = delta > _TOL
    elif condition == "two_roots":
        ok = delta >= -_TOL
    elif condition == "opposite_signs":
        ok = a * c < 0 and delta >= -_TOL
    elif condition == "both_positive":
        if distinct:
            ok = delta > _TOL and -b / a > 0 and c / a > 0
        else:
            ok = delta >= -_TOL and -b / a > 0 and c / a > 0
    elif condition == "both_positive_distinct":
        ok = delta > _TOL and -b / a > 0 and c / a > 0
    elif condition == "both_negative":
        if distinct:
            ok = delta > _TOL and -b / a < 0 and c / a > 0
        else:
            ok = delta >= -_TOL and -b / a < 0 and c / a > 0
    elif condition == "both_negative_distinct":
        ok = delta > _TOL and -b / a < 0 and c / a > 0
    else:
        return unknown_result("ALG-04", f"Không xác định được điều kiện '{condition}'.")

    payload = {"a": a, "b": b, "c": c, "delta": delta, "condition": condition, "param_value": pval}
    if not ok:
        return fail_result("ALG-04", f"Giá trị tham số {pval:g} không thỏa mãn điều kiện '{condition}'.", offending_value=payload)
    return pass_result("ALG-04", f"Giá trị tham số {pval:g} thỏa mãn điều kiện '{condition}'.")


def _check_linear_case(
    b: float, c: float, pval: float, condition: str, distinct: bool
) -> ConstraintResult:
    """Kiểm tra trường hợp suy biến bậc nhất (a=0)."""

    payload = {"a": 0.0, "b": b, "c": c, "condition": condition, "param_value": pval}
    degree1_has_root = abs(b) > _TOL or (abs(b) <= _TOL and abs(c) <= _TOL)

    # Các điều kiện cần bậc 2
    if condition in ("double_root", "two_distinct_roots", "two_roots", "opposite_signs",
                     "both_positive", "both_positive_distinct", "both_negative", "both_negative_distinct"):
        return fail_result(
            "ALG-04",
            f"Giá trị tham số {pval:g} làm a=0 (suy biến bậc nhất), không thỏa mãn điều kiện '{condition}' (cần bậc 2).",
            offending_value=payload,
        )

    if condition == "no_real":
        # Vô nghiệm: b=0, c≠0
        if abs(b) <= _TOL and abs(c) > _TOL:
            return pass_result("ALG-04", f"Giá trị tham số {pval:g}: a=0, b=0, c≠0 → vô nghiệm.", offending_value=payload)
        return fail_result("ALG-04", f"Giá trị tham số {pval:g}: a=0 nhưng phương trình bậc nhất vẫn có nghiệm (b≠0 hoặc c=0).", offending_value=payload)

    if condition == "has_root":
        if degree1_has_root:
            return pass_result("ALG-04", f"Giá trị tham số {pval:g}: a=0 và phương trình bậc nhất có nghiệm.", offending_value=payload)
        return fail_result("ALG-04", f"Giá trị tham số {pval:g}: a=0, b=0, c≠0 → vô nghiệm.", offending_value=payload)

    return unknown_result("ALG-04", f"Không xác định được điều kiện '{condition}' cho trường hợp a=0.")


def check_parameter_condition_from_text(question: str, answer: str) -> list[ConstraintResult]:
    """ALG-04/05 từ text: kiểm tra điều kiện tham số cho phương trình bậc hai.

    Chỉ chạy khi context phát hiện tham số + condition_type rõ ràng.
    """
    from .context import extract_context, _parse_discrete_values

    context = extract_context(question)
    if not context.parameter_var or not context.condition_type:
        return []

    parsed = _parameterized_quadratic(question, "x", context.parameter_var)
    if parsed is None:
        return []

    a_expr, b_expr, c_expr = parsed
    param_sym = sp.Symbol(context.parameter_var)

    # Parse đáp án
    values = _parse_discrete_values(answer)
    if values is None:
        return []

    distinct_check = context.distinct
    # Nếu condition_type đã bao hàm "distinct" thì ưu tiên
    if "_distinct" in context.condition_type:
        distinct_check = True
    # Loại bỏ _distinct suffix
    base_condition = context.condition_type.replace("_distinct", "")

    return _check_param_condition(a_expr, b_expr, c_expr, param_sym, values, base_condition, distinct_check)


def check_sin_cos_value_from_text(question: str) -> ConstraintResult | None:
    """ALG-03 từ đề: ``sin x = m`` / ``cos x = m``. ``None`` nếu không nhận diện được."""

    text = question or ""
    if _SQUARED_TRIG_RE.search(text):
        return None
    normalized = normalize_latex(text)
    if normalized.count("=") != 1:
        return None
    left, right = normalized.split("=", 1)

    left_term = _trig_side(left)
    right_term = _trig_side(right)
    if (left_term is None) == (right_term is None):
        return None

    if left_term is not None:
        func, coefficient = left_term
        constant = _constant_value(right)
    else:
        func, coefficient = right_term
        constant = _constant_value(left)
    if constant is None:
        return None
    return check_sin_cos_value(func, coefficient, constant)
