"""Math tools package."""

from __future__ import annotations

from .engine import (
    MathToolResult,
    safe_parse,
    solve,
    solve_algebra,
    solve_combinatorics,
    solve_derivative,
    solve_graph,
    solve_integral,
    solve_limit,
    solve_number_theory,
)

__all__ = [
    "MathToolResult",
    "safe_parse",
    "solve",
    "solve_algebra",
    "solve_combinatorics",
    "solve_derivative",
    "solve_graph",
    "solve_integral",
    "solve_limit",
    "solve_number_theory",
]
