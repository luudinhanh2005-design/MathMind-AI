"""Base utilities và kiểm soát ngân sách suy luận cho Geometry Solvers."""

from __future__ import annotations

import dataclasses
import time
from typing import Any

import sympy as sp

from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    GeometryProblem,
    GeometrySolution,
    INSUFFICIENT_DATA,
    SOLVED,
    TIMEOUT,
    UNSUPPORTED,
)


def to_sympy(value: Any) -> sp.Expr:
    if isinstance(value, sp.Expr):
        return value
    if isinstance(value, int):
        return sp.Integer(value)
    if isinstance(value, float):
        return sp.nsimplify(value, rational=True, tolerance=1e-9)
    return sp.sympify(str(value).replace(",", "."))


def fmt(expr: sp.Expr) -> str:
    simplified = sp.simplify(expr)
    return sp.sstr(simplified)


def to_float(expr: sp.Expr) -> float | None:
    try:
        return round(float(sp.N(expr)), 8)
    except Exception:  # noqa: BLE001
        return None


def make_solved(
    *,
    method: str,
    expr: sp.Expr | str,
    unit: str = "",
    steps: list[str] | None = None,
    formulas: list[str] | None = None,
    calculations: list[dict[str, Any]] | None = None,
    intermediates: dict[str, Any] | None = None,
    elapsed_ms: float = 0.0,
) -> GeometrySolution:
    if isinstance(expr, sp.Expr):
        exact = fmt(expr)
        num_val = to_float(expr)
    else:
        exact = str(expr)
        num_val = None
    final_ans = f"{exact} {unit}".strip() if unit and unit not in exact else exact
    return GeometrySolution(
        status=SOLVED,
        method=method,
        final_answer=final_ans,
        unit=unit,
        exact_expr=exact,
        numeric_value=num_val,
        steps=list(steps or []),
        formulas=list(formulas or []),
        calculations=list(calculations or []),
        intermediates=dict(intermediates or {}),
        elapsed_ms=elapsed_ms,
    )


def make_status(status: str, reason: str, elapsed_ms: float = 0.0) -> GeometrySolution:
    return GeometrySolution(status=status, reason=reason, elapsed_ms=elapsed_ms)


@dataclasses.dataclass
class SolverBudget:
    max_steps: int = 20
    timeout_s: float = 2.0
    started_at: float = dataclasses.field(default_factory=time.perf_counter)
    steps_used: int = 0
    applied_rules: set[str] = dataclasses.field(default_factory=set)

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started_at) * 1000.0

    def is_expired(self) -> bool:
        return (time.perf_counter() - self.started_at) > self.timeout_s or self.steps_used >= self.max_steps

    def record_rule(self, rule_key: str) -> bool:
        """Ghi nhận rule đã chạy; trả False nếu lặp vô hạn hoặc hết budget."""
        if rule_key in self.applied_rules or self.is_expired():
            return False
        self.applied_rules.add(rule_key)
        self.steps_used += 1
        return True
