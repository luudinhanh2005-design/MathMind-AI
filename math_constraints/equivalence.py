"""So sánh tương đương biểu thức: symbolic + numeric spot-check (EQV-01/02).

Nguyên tắc an toàn:

- Symbolic chỉ kết luận PASS khi chắc chắn hiệu bằng 0.
- Numeric chỉ PASS khi đủ ``n`` điểm hợp lệ và **tất cả** khớp; chỉ FAIL khi
  đủ ``>= 8`` điểm hợp lệ và **tất cả** lệch. Còn lại UNKNOWN.
- Không dùng numeric để kết luận sai khi biểu thức có nhánh/gián đoạn.
"""

from __future__ import annotations

import math

import sympy as sp

from .parser import TimeBudget, parse_expression, to_float
from .status import Status

_EXACT_TOL = 1e-9
_ROUNDING_HINT_TOL = 1e-4

# Điểm mẫu cố định, tránh 0 và các giá trị hay làm mẫu thức bằng 0.
_SAMPLE_POINTS: tuple[float, ...] = (
    -9.7, -7.3, -5.9, -4.1, -3.3, -2.7, -1.9, -1.3,
    -0.7, 0.7, 1.3, 1.9, 2.7, 3.3, 4.1, 5.9, 7.3, 9.7,
)


def _budget_ok(budget: TimeBudget | None) -> bool:
    return budget is None or budget.check()


def symbolic_difference(
    a: sp.Expr,
    b: sp.Expr,
    budget: TimeBudget | None = None,
) -> sp.Expr | None:
    """Trả ``a - b`` đã rút gọn; ``None`` nếu không kết luận được."""

    try:
        remainder = sp.expand(a - b)
        if remainder == 0:
            return sp.Integer(0)
        steps = (
            sp.simplify,
            sp.radsimp,
            lambda expr: sp.cancel(sp.together(expr)),
            sp.trigsimp,
        )
        for step in steps:
            if not _budget_ok(budget):
                return None
            try:
                next_value = step(remainder)
            except Exception:  # noqa: BLE001
                continue
            if next_value == 0:
                return sp.Integer(0)
            remainder = next_value
        return remainder
    except Exception:  # noqa: BLE001
        return None


def _evaluate_real(expression: sp.Expr, var: sp.Symbol, value: float) -> float | None:
    try:
        substituted = expression.subs(var, value)
    except Exception:  # noqa: BLE001
        return None
    number = to_float(substituted)
    if number is None or not math.isfinite(number):
        return None
    return number


def numeric_spot_check(
    a: sp.Expr,
    b: sp.Expr,
    var: sp.Symbol,
    n: int = 10,
    tol: float = 1e-7,
) -> Status:
    """So hai biểu thức tại tối đa ``n`` điểm hợp lệ."""

    matches = 0
    mismatches = 0
    valid = 0
    for point in _SAMPLE_POINTS:
        left_value = _evaluate_real(a, var, point)
        right_value = _evaluate_real(b, var, point)
        if left_value is None or right_value is None:
            continue
        valid += 1
        scale = max(1.0, abs(left_value), abs(right_value))
        if abs(left_value - right_value) <= tol * scale:
            matches += 1
        else:
            mismatches += 1
        if valid >= n:
            break

    if valid >= n and matches == valid:
        return Status.PASS
    if valid >= max(8, n - 2) and matches == 0 and mismatches == valid:
        return Status.FAIL
    return Status.UNKNOWN


def _constant_verdict(a: sp.Expr, b: sp.Expr) -> Status:
    left = to_float(a)
    right = to_float(b)
    if left is None or right is None:
        return Status.UNKNOWN
    scale = max(1.0, abs(left), abs(right))
    difference = abs(left - right)
    if difference <= _EXACT_TOL * scale:
        return Status.PASS
    # Hai hằng số gần nhau có thể chỉ là làm tròn: không kết luận sai.
    if difference <= _ROUNDING_HINT_TOL * scale:
        return Status.UNKNOWN
    return Status.FAIL


def expressions_equivalent(
    a: str,
    b: str,
    budget: TimeBudget | None = None,
) -> Status:
    """So hai chuỗi biểu thức, trả ``Status.PASS/FAIL/UNKNOWN``."""

    left = parse_expression(a)
    right = parse_expression(b)
    if left is None or right is None:
        return Status.UNKNOWN

    symbols = left.free_symbols | right.free_symbols
    if not symbols:
        return _constant_verdict(left, right)
    if len(symbols) != 1:
        return Status.UNKNOWN

    var = next(iter(symbols))
    difference = symbolic_difference(left, right, budget)
    if difference is not None:
        if difference == 0:
            return Status.PASS
        if not difference.free_symbols:
            value = to_float(difference)
            if value is not None and abs(value) > _EXACT_TOL:
                return Status.FAIL
    return numeric_spot_check(left, right, var)
