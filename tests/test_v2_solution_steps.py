"""Unit test cho bộ dựng lời giải từng bước (step builder) — các dạng phổ biến.

Chỉ kiểm tra logic tất định, không gọi LLM, không gọi cloud.
"""

from __future__ import annotations

from ai_engine.steps import build_solution
from ai_engine.steps.builder import from_model_answer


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
    # Tiêu đề không được lặp tiền tố "Bước N" (frontend tự đánh số).
    assert all(not s["title"].lower().startswith("bước") for s in solution["steps"])


def test_circle_equation_and_tangent():
    solution = _first(
        build_solution(
            "Trong mặt phẳng Oxy, cho đường tròn (C): x^2 + y^2 - 4x + 6y - 12 = 0. "
            "a) Tìm tọa độ tâm I và bán kính R của đường tròn (C). "
            "b) Viết phương trình tiếp tuyến của (C) tại điểm M(5; 1)."
        )
    )
    assert solution["source"] == "sympy"
    math_text = " ".join(
        line for s in solution["steps"] for line in s["math"]
    )
    assert "I(2; -3)" in math_text
    assert "R = \\sqrt{25} = 5" in math_text
    assert "3 x + 4 y - 19 = 0" in solution["conclusion"]


def test_external_tangents_solution_is_correct():
    solution = _first(
        build_solution(
            "Cho đường tròn (O; R) và một điểm A nằm ngoài đường tròn sao cho OA = 2R. "
            "Từ A kẻ hai tiếp tuyến AB, AC đến đường tròn (O) (B, C là các tiếp điểm). "
            "Gọi H là giao điểm của OA và BC. "
            "a) Chứng minh tứ giác ABOC nội tiếp được đường tròn. "
            "b) Tính độ dài đoạn thẳng AB và BC theo R. "
            "c) Kẻ đường kính BD của đường tròn (O). Chứng minh DC song song với OA."
        )
    )
    assert solution["source"] == "sympy"
    assert "ABOC nội tiếp" in solution["conclusion"]
    assert "AB = R√3" in solution["conclusion"]
    assert "BC = R√3" in solution["conclusion"]
    assert "DC ∥ OA" in solution["conclusion"]
    math_text = " ".join(line for s in solution["steps"] for line in s["math"])
    assert "\\angle ABO = \\angle ACO = 90^\\circ" in math_text
    # Không còn kết luận vô lý kiểu góc 0° hay BC = 0.
    assert "= 0^\\circ" not in math_text
    assert "\\angle BOC" not in math_text


def test_right_triangle_with_altitude_solves_all_parts():
    solution = _first(
        build_solution(
            "Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. "
            "Kẻ đường cao AH (H thuộc BC). "
            "a) Vẽ hình minh họa bài toán (ký hiệu đầy đủ các góc vuông) "
            "và tính độ dài cạnh huyền BC. "
            "b) Tính độ dài đường cao AH và đoạn thẳng BH."
        )
    )
    assert solution["source"] == "sympy"
    assert "BC = 10" in solution["conclusion"]
    assert "AH = 24/5" in solution["conclusion"]
    assert "BH = 18/5" in solution["conclusion"]
    math_text = " ".join(line for s in solution["steps"] for line in s["math"])
    assert "AH^2 = BH \\cdot CH" in math_text
    step5 = next(s for s in solution["steps"] if s["order"] == 5)
    assert "AB² = BH·BC" in step5["body"]
    assert "b'·c'" not in step5["body"]
    assert "AH = \\sqrt{\\frac{576}{25}} = \\frac{24}{5}" in math_text


def test_latex_wrapped_external_tangents_uses_builder():
    question = (
        "Đề bài: Cho đường tròn $(O; R)$ và một điểm $A$ nằm ngoài đường tròn "
        "sao cho $OA = 2R$. Từ $A$ kẻ hai tiếp tuyến $AB, AC$ đến đường tròn "
        "$(O)$ ($B, C$ là các tiếp điểm). Gọi $H$ là giao điểm của $OA$ và $BC$. "
        "a) Vẽ hình minh họa bài toán và chứng minh tứ giác $ABOC$ nội tiếp được "
        "đường tròn. b) Tính độ dài đoạn thẳng $AB$ và $BC$ theo $R$. "
        "c) Kẻ đường kính $BD$ của đường tròn $(O)$. Chứng minh $DC$ song song với $OA$."
    )
    solution = _first(build_solution(question, answer="a) Vẽ hình. Ta có OH."))
    assert solution["source"] == "sympy"
    assert "ABOC nội tiếp" in solution["conclusion"]
    assert "AB = R√3" in solution["conclusion"]
    assert "BC = R√3" in solution["conclusion"]
    assert "DC ∥ OA" in solution["conclusion"]


def test_model_fallback_parses_bold_markdown_step_headings():
    answer = (
        "**Bước 1: Xác định chiều cao của khối chóp**\n\n"
        "Vì $SA \\perp (ABC)$ nên $SA$ là đường cao của khối chóp. $h = SA = 2a$.\n\n"
        "**Bước 2: Tính diện tích đáy**\n\n"
        "Tam giác $ABC$ vuông tại $B$, có $AB = a$, $BC = a\\sqrt{3}$. Diện tích đáy:\n"
        "\\[\n[ABC] = \\frac{1}{2}\\cdot AB\\cdot BC = \\frac{a^2\\sqrt{3}}{2}.\n\\]\n\n"
        "**Bước 3: Áp dụng công thức thể tích khối chóp**\n\n"
        "Thể tích $V$ của khối chóp có đáy $ABC$ và chiều cao $h$ là\n"
        "\\[\nV = \\frac{1}{3}[ABC]\\cdot h.\n\\]\n"
        "Thay các giá trị vừa tính được:\n"
        "\\[\nV = \\frac{1}{3}\\left(\\frac{a^2\\sqrt{3}}{2}\\right)(2a)"
        " = \\frac{a^3\\sqrt{3}}{3}.\n\\]\n"
    )
    solution = from_model_answer(answer)
    assert solution is not None
    assert len(solution["steps"]) == 3
    assert [s["title"] for s in solution["steps"]] == [
        "Xác định chiều cao của khối chóp",
        "Tính diện tích đáy",
        "Áp dụng công thức thể tích khối chóp",
    ]
    for item in solution["steps"]:
        assert item["body"].strip() != "**"
        assert "**" not in item["body"]
        assert "**" not in item["title"]
    assert solution["conclusion"] != "$h$"
    assert "\\frac{a^3\\sqrt{3}}{3}" in solution["conclusion"]


def test_model_fallback_does_not_use_bare_variable_as_conclusion():
    answer = (
        "Bước 1: Phân tích đề.\nThể tích phụ thuộc vào $h$.\n"
        "Bước 2: Trình bày lời giải.\nĐường cao là $h$.\n"
    )
    solution = from_model_answer(answer)
    assert solution is not None
    assert solution["conclusion"] == ""


def test_model_fallback_boxed_outside_math_is_still_conclusion():
    answer = (
        "Bước 1: Biến đổi phương trình.\n"
        "Bước 2: Kết luận.\n"
        "Vậy \\boxed{\\frac{a^3\\sqrt{3}}{3}}."
    )
    solution = from_model_answer(answer)
    assert solution is not None
    assert solution["conclusion"] == "$\\frac{a^3\\sqrt{3}}{3}$"


def test_repetitive_model_answer_is_cut():
    repetitive = "Ta có OH song song với BC. " * 60
    answer = "Bước 1: Vẽ hình minh họa.\nBước 2: " + repetitive
    solution = _first(build_solution("Viết một đoạn văn về mùa thu", answer=answer))
    body = solution["steps"][-1]["body"]
    assert body.count("song song với BC") <= 8
    assert body.endswith("…")
    assert solution["steps"][-1].get("warning")

