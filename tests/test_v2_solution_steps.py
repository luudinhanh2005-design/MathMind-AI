"""Unit test cho bộ dựng lời giải từng bước (step builder) — các dạng phổ biến.

Chỉ kiểm tra logic tất định, không gọi LLM, không gọi cloud.
"""

from __future__ import annotations

from ai_engine.steps import build_solution


def _first(solution):
    assert solution is not None
    return solution


def _clean(text: str) -> str:
    """Bỏ khoảng trắng và ký tự LaTeX để so sánh số phân số đơn giản."""
    return text.replace(" ", "").replace("\\", "")


def test_quadratic_delta_positive():
    solution = _first(build_solution("Giải phương trình 2x² − 5x + 2 = 0"))
    assert solution["topic"] == "algebra"
    assert solution["source"] == "sympy"
    assert len(solution["steps"]) >= 2
    assert _clean("1/2") in _clean(solution["conclusion"]) and "2" in _clean(
        solution["conclusion"]
    )


def test_quadratic_perfect_square():
    solution = _first(build_solution("Giải phương trình x^2 - 5x + 6 = 0"))
    assert "2" in _clean(solution["conclusion"]) and "3" in _clean(
        solution["conclusion"]
    )


def test_linear_equation():
    solution = _first(build_solution("Giải phương trình 3x + 6 = 0"))
    assert "-2" in _clean(solution["conclusion"])


def test_system_of_equations():
    solution = _first(build_solution("Giải hệ phương trình 2x + y = 5; x - y = 1"))
    assert "2" in _clean(solution["conclusion"]) and "1" in _clean(
        solution["conclusion"]
    )


def test_linear_inequality():
    solution = _first(build_solution("Giải bất phương trình 2x - 3 > 5"))
    assert "4" in _clean(solution["conclusion"])


def test_arithmetic_order_of_operations():
    solution = _first(build_solution("Tính 2 + 3 × 4"))
    assert "14" in _clean(solution["conclusion"])


def test_percentage_of_number():
    solution = _first(build_solution("Tính 25% của 80"))
    assert "20" in _clean(solution["conclusion"])


def test_derivative():
    solution = _first(build_solution("Tính đạo hàm của x^3 - 3x + 2"))
    assert solution["topic"] == "calculus"
    assert len(solution["steps"]) >= 2


def test_definite_integral():
    solution = _first(build_solution("Tích phân của x^2 từ 0 đến 2"))
    assert "\\frac{8}{3}" in solution["conclusion"]


def test_gcd():
    solution = _first(build_solution("Tìm ƯCLN(12, 18)"))
    assert solution["topic"] == "number_theory"
    assert "6" in _clean(solution["conclusion"])


def test_prime_factorization():
    solution = _first(build_solution("Phân tích 360 ra thừa số nguyên tố"))
    assert "360" in _clean(solution["conclusion"])


def test_circle_area_uses_pi_symbol():
    solution = _first(build_solution("Tính diện tích hình tròn bán kính 3"))
    assert solution["topic"] == "geometry"
    assert "9π" in _clean(solution["conclusion"])


def test_right_triangle():
    solution = _first(build_solution(
        "Cho tam giác ABC vuông tại A, AB = 3, AC = 4. Tính BC"
    ))
    assert "BC=5" in _clean(solution["conclusion"])


def test_hexagonal_prism_edges():
    solution = _first(build_solution("Một hình lăng trụ lục giác có bao nhiêu cạnh?"))
    assert solution["topic"] == "geometry"
    assert "18" in _clean(solution["conclusion"])


def test_die_even_face_probability():
    solution = _first(build_solution("Gieo một con xúc xắc. Xác suất được mặt chẵn là bao nhiêu?"))
    assert solution["topic"] == "probability"
    assert "\\frac{1}{2}" in solution["conclusion"]


def test_arithmetic_sequence_term():
    solution = _first(
        build_solution("Term thứ 100 của dãy số cấp số cộng 6, 10, 14, 18, ... là gì?")
    )
    assert solution["topic"] == "advanced_multistep"
    assert "402" in _clean(solution["conclusion"])
    solution = _first(
        build_solution(
            "Cùng nhau, Amy và Betty có 20 quả táo. Amy có số lượng táo gấp ba lần "
            "số lượng táo mà Betty có. Amy có bao nhiêu quả táo hơn so với Betty?"
        )
    )
    assert solution["topic"] == "advanced_multistep"
    assert "10" in _clean(solution["conclusion"])


def test_ratio_total_more():
    solution = _first(
        build_solution(
            "Cùng nhau, Amy và Betty có 20 quả táo. Amy có số lượng táo gấp ba lần "
            "số lượng táo mà Betty có. Amy có bao nhiêu quả táo hơn so với Betty?"
        )
    )
    assert solution["topic"] == "advanced_multistep"
    assert "10" in _clean(solution["conclusion"])


def test_work_rate_extra_workers():
    solution = _first(
        build_solution(
            "Mười hai người đã mua hàng hóa cho một chuyến đi cắm trại mười ngày. "
            "Sau đó, họ được tham gia bởi ba người nữa. Số ngày cung cấp hàng hóa sẽ "
            "kéo dài là bao lâu?"
        )
    )
    assert solution["topic"] == "advanced_multistep"
    assert "8" in _clean(solution["conclusion"])


def test_parabola_has_graph():
    solution = _first(build_solution("Khảo sát hàm số y = x^2 - 4x + 3"))
    assert solution["topic"] == "precalculus_graph"
    assert solution["graph"] is not None
    assert "2; -1" in solution["conclusion"]


def test_unknown_shape_returns_none():
    assert build_solution("Giải bài toán hình học bất định này") is None


def test_model_fallback_requires_at_least_two_steps():
    assert build_solution("Hãy giải giúp tôi bài này", answer="Xin lỗi mình chưa biết.") is None


def test_model_fallback_with_steps():
    # Câu builder không nhận dạng (văn học) nên dùng model fallback nếu answer có ≥2 bước.
    answer = (
        "Bước 1: Nhận biết thể loại bài thơ\n"
        "Bước 2: Trích dẫn một số câu thơ minh họa\n"
        "Bước 3: Khảo sát cảm xúc tác giả"
    )
    solution = build_solution("Viết bài thơ về mùa thu", answer=answer)
    assert solution is not None
    assert solution["source"] == "model"
    assert len(solution["steps"]) >= 2
