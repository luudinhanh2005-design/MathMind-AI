"""CMP-01: phát hiện đáp án bị **thiếu nghiệm**.

Rule chỉ chạy khi:

- đề là một phương trình đa thức/hữu tỉ một ẩn (không phải hệ/bất phương
  trình/tham số/chứng minh);
- đáp án là tập nghiệm hữu hạn, **chính xác** (không phải số làm tròn);
- bật cờ ``MATH_CONSTRAINTS_CMP_ENABLED=1``.

Nếu không đủ điều kiện → ``None``/``UNKNOWN``, tuyệt đối không FAIL oan.
"""

from __future__ import annotations

import os
import re

import sympy as sp

from .context import extract_context
from .intervals import parse_set
from .parser import (
    TimeBudget,
    extract_equations,
    extract_variable,
    parse_expression,
    to_float,
)
from .precision import is_approximate_root, split_root_text
from .status import ConstraintResult, Status, fail_result, pass_result, unknown_result

CMP_ENABLED = os.getenv("MATH_CONSTRAINTS_CMP_ENABLED", "0").strip().lower() in {
    "1",
    "true",
    "yes",
}

_MAX_DEGREE = 4
_MAX_OPERATIONS = 250

_SKIP_KEYWORDS = (
    "hệ phương trình",
    "he phuong trinh",
    "hệ bất phương trình",
    "he bat phuong trinh",
    "bất phương trình",
    "bat phuong trinh",
    "chứng minh",
    "chung minh",
)


def is_cmp_enabled() -> bool:
    return CMP_ENABLED


def _is_supported_question(question: str) -> bool:
    text = (question or "").lower()
    if any(keyword in text for keyword in _SKIP_KEYWORDS):
        return False
    context = extract_context(question)
    if context.skip_value_check or context.asks_parameter:
        return False
    equations = extract_equations(question)
    return len(equations) == 1


def _finite_roots(solution_set) -> list[sp.Expr] | None:
    if solution_set in (sp.EmptySet, sp.S.EmptySet):
        return []
    if isinstance(solution_set, sp.FiniteSet):
        return list(solution_set)
    if isinstance(solution_set, sp.Union):
        roots: list[sp.Expr] = []
        for argument in solution_set.args:
            if not isinstance(argument, sp.FiniteSet):
                return None
            roots.extend(argument)
        return roots
    return None


def _parse_answer_roots(answer: str) -> list[sp.Expr] | None:
    """Trả danh sách nghiệm **chính xác** trong đáp án; ``None`` nếu không chắc."""

    text = (answer or "").strip()
    if not text:
        return None

    parsed_set = parse_set(text)
    if isinstance(parsed_set, sp.FiniteSet) and parsed_set:
        roots: list[sp.Expr] = []
        for item in parsed_set:
            if is_approximate_root(item):
                return None
            roots.append(item)
        return roots

    candidates: list[str] = [
        match.group(1).strip()
        for match in re.finditer(r"[a-zA-Z]\s*=\s*([^,;=\n]+)", text)
    ]
    if not candidates:
        # Tôn trọng dấu phẩy thập phân kiểu Việt Nam ("1,41").
        candidates = [
            part
            for part in split_root_text(text)
            if part
        ]
    roots = []
    for candidate in candidates:
        cleaned = re.sub(r"^[a-zA-Z]\s*=\s*", "", candidate).strip()
        if not cleaned or is_approximate_root(cleaned):
            return None
        expression = parse_expression(cleaned)
        if expression is None or expression.free_symbols:
            return None
        roots.append(expression)
    return roots or None


def _same_root(left: sp.Expr, right: sp.Expr) -> bool:
    left_value = to_float(left)
    right_value = to_float(right)
    if left_value is not None and right_value is not None:
        return abs(left_value - right_value) <= 1e-9 * max(
            1.0, abs(left_value), abs(right_value)
        )
    try:
        difference = sp.simplify(left - right)
        if difference == 0:
            return True
    except Exception:  # noqa: BLE001
        pass
    return False


def _real_roots_fast(numerator: sp.Expr, variable: sp.Symbol) -> list[sp.Expr] | None:
    """Nghiệm thực của đa thức hệ số hữu tỉ; ``None`` nếu không áp dụng được.

    ``Poly.real_roots`` nhanh hơn hẳn ``solveset`` cho đa thức bậc ≤ 4, vốn là
    phạm vi duy nhất của CMP-01. Trả ``None`` khi đa thức còn ký hiệu khác
    (tham số) hoặc SymPy không tách được nghiệm thực.
    """

    try:
        polynomial = sp.Poly(sp.expand(numerator), variable)
        if polynomial.free_symbols - {variable}:
            return None
        if not polynomial.get_domain().is_Exact:
            return None
        roots = polynomial.real_roots()
    except Exception:  # noqa: BLE001
        return None
    unique: list[sp.Expr] = []
    for root in roots:
        if not any(_same_root(root, kept) for kept in unique):
            unique.append(root)
    return unique


def check_missing_roots(
    question: str,
    answer: str,
    budget: TimeBudget | None = None,
) -> ConstraintResult | None:
    """So tập nghiệm tự giải với đáp án; chỉ FAIL khi chắc chắn thiếu nghiệm."""

    if not is_cmp_enabled():
        return None
    if budget is None:
        budget = TimeBudget(1.5)
    if not budget.check():
        return None
    if not _is_supported_question(question):
        return None

    equations = extract_equations(question)
    if len(equations) != 1:
        return None
    left, right = equations[0]
    expression = left - right
    if sp.count_ops(expression) > _MAX_OPERATIONS:
        return None

    var = extract_variable([expression])
    if var is None:
        return None

    try:
        rational = sp.cancel(sp.together(expression))
        numerator, _denominator = sp.fraction(rational)
        polynomial = sp.Poly(numerator, var)
    except Exception:  # noqa: BLE001
        return None
    if polynomial.degree() < 1 or polynomial.degree() > _MAX_DEGREE:
        return None

    answer_roots = _parse_answer_roots(answer)
    if answer_roots is None:
        return None

    expected_roots = _real_roots_fast(numerator, var)
    if expected_roots is None:
        try:
            solution_set = sp.solveset(numerator, var, domain=sp.S.Reals)
        except Exception:  # noqa: BLE001
            return None
        if not budget.check():
            return unknown_result("CMP-01", "Hết thời gian khi tự giải phương trình.")

        expected_roots = _finite_roots(solution_set)
        if expected_roots is None:
            return unknown_result("CMP-01", "Không xác định được tập nghiệm hữu hạn.")

    # Tôn trọng điều kiện khoảng trong đề (ví dụ "x > 0 và x^2 = 4").
    context = extract_context(question)
    applicable_bounds = [bound for bound in context.bounds if bound.var == var.name]
    if applicable_bounds:
        filtered_roots: list[sp.Expr] = []
        for root in expected_roots:
            number = to_float(root)
            if number is None:
                return unknown_result(
                    "CMP-01", "Không so sánh được nghiệm với điều kiện khoảng."
                )
            if all(bound.contains(number) for bound in applicable_bounds):
                filtered_roots.append(root)
        expected_roots = filtered_roots

    missing = [
        root
        for root in expected_roots
        if not any(_same_root(root, given) for given in answer_roots)
    ]
    if missing:
        return fail_result(
            "CMP-01",
            "Đáp án thiếu nghiệm: " + ", ".join(sp.sstr(root) for root in missing),
            offending_value=[sp.sstr(root) for root in missing],
        )
    return pass_result("CMP-01", "Đáp án có đủ các nghiệm tìm được.")
