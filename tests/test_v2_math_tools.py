"""Test math tools tất định (SymPy), không gọi LLM."""

from __future__ import annotations

import pytest

from ai_engine.math_tools import solve


def test_derivative():
    result = solve("Tính đạo hàm của hàm số y = x^3 + 2x")
    assert result is not None
    assert result.kind == "derivative"
    assert result.answer == "3*x**2 + 2"


def test_definite_integral():
    result = solve("Tính tích phân của x^2 từ 0 đến 1")
    assert result is not None
    assert result.kind == "integral"
    assert result.answer == "1/3"


def test_limit():
    result = solve("Tính giới hạn của sin(x)/x khi x tiến tới 0")
    assert result is not None
    assert result.kind == "limit"
    assert result.answer == "1"


def test_combination():
    result = solve("Có bao nhiêu cách chọn 3 học sinh từ 10 học sinh?")
    assert result is not None
    assert result.kind == "combination"
    assert result.answer == "120"


def test_gcd():
    result = solve("ƯCLN(12, 18) bằng bao nhiêu?")
    assert result is not None
    assert result.kind == "gcd"
    assert result.answer == "6"


def test_prime_factorization():
    result = solve("Phân tích 360 ra thừa số nguyên tố")
    assert result is not None
    assert result.kind == "prime_factorization"
    assert "2^3" in result.answer and "3^2" in result.answer


def test_primality():
    result = solve("Kiểm tra 97 có phải số nguyên tố")
    assert result is not None
    assert result.kind == "primality"
    assert result.answer == "có"


def test_unknown_returns_none():
    assert solve("Kể tên các hành tinh trong hệ Mặt Trời") is None


@pytest.mark.parametrize(
    "question",
    [
        "Ngày mai trời có mưa không?",
        "Viết một bài thơ về mùa thu",
    ],
)
def test_non_math_returns_none(question):
    assert solve(question) is None
