"""Geometry Engine cho MathMind-AI V2: Parser, Asy Parser, Modular Solver và Verifier."""

from __future__ import annotations

from ai_engine.geometry.asy_parser import extract_asy_block, parse_asy
from ai_engine.geometry.parser import GeometryParser
from ai_engine.geometry.schemas import (
    CONTRADICTORY,
    DiagramData,
    FAILED,
    GeometryObject,
    GeometryProblem,
    GeometryRelation,
    GeometrySolution,
    GeometryTarget,
    GeometryVerificationResult,
    INSUFFICIENT_DATA,
    PARSED,
    SOLVED,
    TIMEOUT,
    UNSUPPORTED,
    UNVERIFIED,
    VERIFIED,
)
from ai_engine.geometry.solvers import GeometrySolver
from ai_engine.geometry.verifier import GeometryVerifier

_default_parser = GeometryParser()
_default_solver = GeometrySolver()
_default_verifier = GeometryVerifier()


def parse(problem: str, asy_code: str | None = None) -> GeometryProblem:
    return _default_parser.parse(problem, asy_code=asy_code)


def solve(
    problem: GeometryProblem, *, max_steps: int = 20, timeout_s: float = 2.0
) -> GeometrySolution:
    return _default_solver.solve(problem, max_steps=max_steps, timeout_s=timeout_s)


def verify(
    problem: GeometryProblem,
    solution: GeometrySolution | None = None,
    *,
    llm_answer: str | None = None,
    llm_final_answer: str | None = None,
) -> GeometryVerificationResult:
    return _default_verifier.verify(
        problem,
        solution,
        llm_answer=llm_answer,
        llm_final_answer=llm_final_answer,
    )


__all__ = [
    "GeometryParser",
    "GeometrySolver",
    "GeometryVerifier",
    "GeometryProblem",
    "GeometrySolution",
    "GeometryVerificationResult",
    "GeometryObject",
    "GeometryRelation",
    "GeometryTarget",
    "DiagramData",
    "parse",
    "solve",
    "verify",
    "parse_asy",
    "extract_asy_block",
    "VERIFIED",
    "FAILED",
    "UNVERIFIED",
    "INSUFFICIENT_DATA",
    "UNSUPPORTED",
    "SOLVED",
    "PARSED",
    "CONTRADICTORY",
    "TIMEOUT",
]
