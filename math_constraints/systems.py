"""Rule hệ phương trình bậc nhất hai ẩn (ALG-04).

Chỉ kết luận ``FAIL`` khi trích được **đúng** hệ hai phương trình tuyến tính
hai ẩn và câu trả lời nêu rõ kết luận (duy nhất / vô nghiệm / vô số nghiệm).
Mọi trường hợp mơ hồ trả ``None`` hoặc ``UNKNOWN``.
"""

from __future__ import annotations

import math
import re
from typing import Any

import sympy as sp

from .context import normalize_text
from .parser import extract_equations, parse_expression
from .status import ConstraintResult, fail_result, pass_result, unknown_result

_TOL = 1e-7

_UNIQUE = "unique"
_NONE = "none"
_INFINITE = "infinite"

_CLAIM_PATTERNS = (
    (_INFINITE, ("vo so nghiem", "vo dinh", "nghiem dung voi moi", "moi nghiem")),
    (_NONE, ("vo nghiem", "khong co nghiem")),
    (_UNIQUE, ("nghiem duy nhat",)),
    ("at_least_one", ("co nghiem",)),
)


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def classify_linear_system(
    a1: float,
    b1: float,
    c1: float,
    a2: float,
    b2: float,
    c2: float,
) -> str:
    """Phân loại nghiệm hệ ``a1x+b1y=c1``, ``a2x+b2y=c2``."""

    determinant = a1 * b2 - a2 * b1
    delta_x = c1 * b2 - c2 * b1
    delta_y = a1 * c2 - a2 * c1
    if abs(determinant) > _TOL:
        return _UNIQUE
    if abs(delta_x) > _TOL or abs(delta_y) > _TOL:
        return _NONE
    return _INFINITE


def check_system_classification(
    a1: float,
    b1: float,
    c1: float,
    a2: float,
    b2: float,
    c2: float,
    claim: str,
) -> ConstraintResult:
    """ALG-04: so sánh kết luận ``claim`` với định thức thực tế."""

    values = [_number(v) for v in (a1, b1, c1, a2, b2, c2)]
    if any(value is None for value in values):
        return unknown_result("ALG-04", "Không đọc được hệ số của hệ phương trình.")
    a1, b1, c1, a2, b2, c2 = values  # type: ignore[assignment]

    actual = classify_linear_system(a1, b1, c1, a2, b2, c2)
    key = str(claim or "").strip().lower()
    if key == _UNIQUE:
        ok = actual == _UNIQUE
    elif key == _NONE:
        ok = actual == _NONE
    elif key == _INFINITE:
        ok = actual == _INFINITE
    elif key == "at_least_one":
        ok = actual in {_UNIQUE, _INFINITE}
    else:
        return unknown_result("ALG-04", "Chưa xác định được kết luận cần kiểm tra.")

    payload = {
        "a1": a1,
        "b1": b1,
        "c1": c1,
        "a2": a2,
        "b2": b2,
        "c2": c2,
        "actual": actual,
        "claim": key,
    }
    if not ok:
        return fail_result(
            "ALG-04",
            "Kết luận về số nghiệm của hệ không khớp định thức (D, Dx, Dy).",
            offending_value=payload,
        )
    return pass_result("ALG-04", "Kết luận số nghiệm của hệ khớp định thức.")


def _linear_coefficients(
    equations: list[tuple[sp.Expr, sp.Expr]],
) -> tuple[sp.Symbol, sp.Symbol, list[tuple[float, float, float]]] | None:
    symbols: set[sp.Symbol] = set()
    parsed: list[tuple[sp.Expr, sp.Expr]] = []
    for left, right in equations:
        try:
            expression = sp.expand(left - right)
        except Exception:  # noqa: BLE001
            continue
        if expression.free_symbols:
            parsed.append((expression, right))
            symbols |= expression.free_symbols
    if len(symbols) != 2:
        return None
    first, second = sorted(symbols, key=lambda item: item.name)

    coefficients: list[tuple[float, float, float]] = []
    seen: set[tuple[float, float, float]] = set()
    for expression, _right in parsed:
        if expression.free_symbols - {first, second}:
            return None
        try:
            polynomial = sp.Poly(expression, first, second)
        except Exception:  # noqa: BLE001
            return None
        if polynomial.total_degree() > 1:
            continue
        a = _number(polynomial.coeff_monomial(first))
        b = _number(polynomial.coeff_monomial(second))
        constant = _number(polynomial.coeff_monomial(1))
        if a is None or b is None or constant is None:
            return None
        key = (round(a, 9), round(b, 9), round(-constant, 9))
        if key in seen:
            continue
        seen.add(key)
        coefficients.append((a, b, -constant))

    if len(coefficients) != 2:
        return None
    return first, second, coefficients


def extract_linear_system(
    question: str,
) -> tuple[str, str, tuple[float, float, float], tuple[float, float, float]] | None:
    """Trích hệ 2 phương trình tuyến tính 2 ẩn; ``None`` nếu không chắc."""

    equations = extract_equations(question or "")
    if len(equations) < 2:
        return None
    parsed = _linear_coefficients(equations)
    if parsed is None:
        return None
    first, second, coefficients = parsed
    (a1, b1, c1), (a2, b2, c2) = coefficients
    return first.name, second.name, (a1, b1, c1), (a2, b2, c2)


def _extract_claim(answer: str) -> str | None:
    text = normalize_text(answer or "")
    if not text:
        return None
    for claim, patterns in _CLAIM_PATTERNS:
        if any(pattern in text for pattern in patterns):
            return claim
    return None


def check_system_answer(question: str, answer: str) -> ConstraintResult | None:
    """ALG-04 từ text: kiểm tra câu trả lời dạng kết luận số nghiệm."""

    claim = _extract_claim(answer)
    if claim is None:
        return None
    system = extract_linear_system(question)
    if system is None:
        return None
    _first, _second, (a1, b1, c1), (a2, b2, c2) = system
    return check_system_classification(a1, b1, c1, a2, b2, c2, claim)
