"""Kiểm thử Máy tính tất định: nhanh, chính xác, không gọi AI/RAG."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from ai_engine.math_tools import calculator
from math_constraints import sandbox

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("2 + 3 * 4", "14"),
        ("1/3 + 1/6", "1/2"),
        (r"\frac{1}{2} + \frac{1}{3}", "5/6"),
        (r"\sqrt{50}", "5*sqrt(2)"),
        (r"\sin\left(\frac{\pi}{6}\right)", "1/2"),
        ("2^10", "1024"),
        ("0.1 + 0.2", "3/10"),
        ("50%", "1/2"),
        ("Tính 7*8.", "56"),
        ("Rút gọn (x+1)^2 - x^2", "2*x + 1"),
        (r"\left|x-3\right|", "Abs(x - 3)"),
    ],
)
def test_exact_arithmetic_and_symbolic_expressions(question: str, expected: str):
    result = calculator.calculate_inline(question)
    assert result is not None
    assert result["answer"] == expected
    assert result["exact"] is True
    assert "llm" not in result["method"].lower()


def test_fraction_is_exact_with_decimal_as_secondary_information():
    result = calculator.calculate("1/3 + 1/6", use_cache=False)
    assert result["status"] == "ok"
    assert result["answer"] == "1/2"
    assert result["approximation"] == "0.5"
    assert result["verification"]["status"] == "verified"
    assert result["verification"]["method"] == "sympy_exact"
    assert result["timings"]["total_ms"] >= 0


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("x^2 - 5x + 6 = 0", "2, 3"),
        ("Giải phương trình x^2 - 5x + 6 = 0", "2, 3"),
        (r"Giải phương trình \frac{x}{2} = 0.5", "1"),
        ("x^2 + 1 = 0", "Vô nghiệm"),
        ("1/(x-2) = 0", "Vô nghiệm"),
        ("sqrt(x+2)=x", "2"),
        ("sqrt(x)=-1", "Vô nghiệm"),
        ("|x-1| = 2", "-1, 3"),
    ],
)
def test_equations_are_solved_exactly_and_roots_are_verified(question: str, expected: str):
    result = calculator.calculate(question, use_cache=False)
    assert result["status"] == "ok", result.get("reason")
    assert result["answer"] == expected
    assert result["kind"] == "equation"
    assert result["verification"]["status"] == "verified"


def test_identity_with_denominator_keeps_domain_condition():
    result = calculator.calculate("1/(x-2)=1/(x-2)", use_cache=False)
    assert result["status"] == "ok"
    assert result["kind"] == "equation"
    assert "Vô số nghiệm" in result["answer"]
    assert "điều kiện" in result["answer"]


@pytest.mark.parametrize(
    ("question", "expected", "kind"),
    [
        ("2+2=4", "Đúng", "comparison"),
        ("2+2=5", "Sai", "comparison"),
        ("Tính 10!", "3628800", "factorial"),
        ("Tính C(5,2)", "10", "combination"),
        ("Tính ƯCLN(12,18)", "6", "gcd"),
        (r"\begin{pmatrix}1&2\\3&4\end{pmatrix}", "-2", "matrix_determinant"),
        ("Tính đạo hàm của x^3 + 2x", "3*x**2 + 2", "derivative"),
        (r"Tính đạo hàm của \sin(x)", "cos(x)", "derivative"),
        ("Tính đạo hàm cấp 2 của x^3", "6*x", "derivative"),
        ("Tính tích phân của x^2 từ 0 đến 1", "1/3", "integral"),
        ("Tính nguyên hàm của x^2", "x**3/3 + C", "integral"),
        ("Tính giới hạn của sin(x)/x khi x tiến tới 0", "1", "limit"),
        ("Giải hệ phương trình x + y = 5, x - y = 1", "(3, 2)", "system"),
        ("Giải bất phương trình x^2 - 4 <= 0", "[-2, 2]", "inequality"),
    ],
)
def test_existing_deterministic_tools_are_used_directly(question: str, expected: str, kind: str):
    result = calculator.calculate_inline(question)
    assert result is not None
    assert result["answer"] == expected
    assert result["kind"] == kind


@pytest.mark.parametrize(
    "question",
    [
        "",
        "Một rạp chiếu phim có 100 chỗ ngồi và cần chia đều số ghế.",
        "x + y = 5",
        "f(x)",
        "1/0",
        "2+",
        "2^10001",
        "__import__('os').system('echo hacked')",
        "Tính tổng các nghiệm của x^2 - 5x + 6 = 0",
    ],
)
def test_unsupported_or_ambiguous_input_never_returns_guessed_answer(question: str):
    result = calculator.calculate(question, use_cache=False)
    assert result["status"] == "unsupported"
    assert result["answer"] == ""
    assert result["reason"]


def test_calculator_never_touches_llm_router(monkeypatch):
    import router

    def fail(*_args, **_kwargs):
        raise AssertionError("Máy tính không được gọi LLM")

    monkeypatch.setattr(router, "generate", fail)
    monkeypatch.setattr(router, "generate_stream", fail)
    result = calculator.calculate("Tính 6 * 7", use_cache=False)
    assert result["status"] == "ok"
    assert result["answer"] == "42"
    assert result["kind"] == "arithmetic"
    assert "AI/RAG" in result["verification"]["detail"]


def test_timeout_is_reported_as_structured_status(monkeypatch):
    def timed_out(*_args, **_kwargs):
        raise sandbox.BudgetExceeded("tác vụ vượt quá 0.01s")

    monkeypatch.setattr(sandbox, "run_with_budget", timed_out)
    result = calculator.calculate("2 + 2", timeout_s=0.01)
    assert result["status"] == "timeout"
    assert result["answer"] == ""
    assert "thời gian" in result["reason"]


def test_calculator_endpoint_returns_deterministic_payload():
    from app.api.math import calculate_endpoint
    from app.schemas.math import CalculatorRequest
    from app.main import app

    paths = {route.path for route in app.routes}
    assert "/api/math/calculate" in paths

    response = calculate_endpoint(CalculatorRequest(question="Tính 7 * 8"))
    assert response["status"] == "ok"
    assert response["answer"] == "56"
    assert response["final_answer"] == "56"
    assert response["verification"]["status"] == "verified"


def test_too_long_input_is_rejected_before_worker():
    result = calculator.calculate("1+" * calculator.MAX_CALCULATOR_INPUT)
    assert result["status"] == "unsupported"
    assert "quá dài" in result["reason"]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        (r"x^{2}-5x+6=0", "2, 3"),
        (r"\sqrt[3]{27}", "3"),
        (r"\frac{1}{2}+\frac{1}{3}", "5/6"),
        (r"\sin\left(\frac{\pi}{6}\right)", "1/2"),
    ],
)
def test_keyboard_latex_inputs_are_supported(question: str, expected: str):
    result = calculator.calculate_inline(question)
    assert result is not None
    assert result["answer"] == expected


def test_greek_delta_symbol_is_supported():
    result = calculator.calculate_inline(r"\sqrt{\Delta}")
    assert result is not None
    assert "Delta" in result["answer"]


@pytest.mark.parametrize(
    ("question", "expected", "kind"),
    [
        (r"\lim_{x\to 0} \frac{\sin x}{x}", "1", "limit"),
        (r"\int x^2 dx", "x**3/3 + C", "integral"),
        (r"\int_{0}^{1} x^2 dx", "1/3", "integral"),
        (r"\frac{d}{dx} x^2", "2*x", "derivative"),
    ],
)
def test_keyboard_latex_calculus_keys_are_supported(question: str, expected: str, kind: str):
    result = calculator.calculate_inline(question)
    assert result is not None
    assert result["answer"] == expected
    assert result["kind"] == kind
