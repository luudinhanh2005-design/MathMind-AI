"""Test solver-first deterministic SymPy solver."""

import solver_first


def test_quadratic_equation_is_solved():
    result = solver_first.try_solve("Giải phương trình x^2 - 5x + 6 = 0")
    assert result is not None
    assert "2" in result["answer"] and "3" in result["answer"]


def test_linear_equation():
    result = solver_first.try_solve("Giải phương trình 3x - 7 = 2")
    assert result is not None
    assert result["answer"] == "3"


def test_no_real_roots_over_real_domain():
    result = solver_first.try_solve(
        "Giải phương trình x^2 + 1 = 0 trên tập số thực"
    )
    assert result is not None
    assert result["answer"] == "vô nghiệm"


def test_no_real_roots_by_default():
    # Đề THPT không nói gì: nghiệm vẫn lấy phần thực.
    result = solver_first.try_solve("Giải phương trình x^2 + 1 = 0")
    assert result is not None
    assert result["answer"] == "vô nghiệm"


def test_system_plain_text():
    result = solver_first.try_solve(
        "Giải hệ phương trình x + y = 5, x - y = 1"
    )
    assert result is not None
    assert result["answer"] == "(3, 2)"


def test_inequality_closed_interval():
    result = solver_first.try_solve("Giải bất phương trình x^2 - 4 <= 0")
    assert result is not None
    assert result["answer"] == "[-2, 2]"


def test_inequality_open_interval():
    result = solver_first.try_solve("Giải bất phương trình x - 1 > 0")
    assert result is not None
    assert "1" in result["answer"]


def test_derived_quantity_is_not_solved():
    assert solver_first.try_solve("Tính tổng các nghiệm của x^2 - 5x + 6 = 0") is None
    assert solver_first.try_solve("Có bao nhiêu nghiệm?") is None


def test_word_problem_is_not_solved():
    assert (
        solver_first.try_solve("Một rạp chiếu phim có 100 chỗ ngồi") is None
    )


def test_geometry_is_not_solved():
    """Solver hình học cũ đoán sai gần như toàn bộ, phải trả None."""
    questions = (
        # Hỏi chu vi, nhưng solver cũ trả diện tích 15*10/2 = 75.
        "Hai cạnh của một tam giác cân có độ dài 15 cm và 10 cm. "
        "Chu vi lớn nhất có thể của tam giác này là bao nhiêu?",
        # Góc 90 bị lấy làm cạnh: 90*8/2 = 360.
        "Trong tam giác vuông JKL, góc JLK = 90 độ, KL = 8 và tan K = 15/8. "
        "Tìm JL.",
        # Hỏi độ dài cung, solver cũ trả diện tích pi*4^2.
        "Một phần tư hình tròn có bán kính 4 inch. "
        "Độ dài cung của phần tư hình tròn là bao nhiêu?",
        "Tính diện tích hình chữ nhật có chiều dài 5 và chiều rộng 3.",
    )
    for question in questions:
        assert solver_first.try_solve(question) is None


def test_multi_inequality_is_solved():
    # Hai bất phương trình nối bằng "và" -> solver gộp về tập nghiệm giao.
    result = solver_first.try_solve("Giải bất phương trình 2x + 1 > 7 và x < 20")
    assert result is not None
    assert result["kind"] == "inequality"
    assert "3" in result["answer"] or "3.5" in result["answer"]


def test_multi_inequality_intersects():
    # (2, 11) = (x > 2) giao (x < 11); bai "x - 1 < 10" -> x < 11.
    result = solver_first.try_solve("Giải bất phương trình x^2 - 4 > 0 và x - 1 < 10")
    assert result is not None
    assert result["kind"] == "inequality"
    assert str(result["answer"]).startswith("(")


def test_derivative_polynomial():
    result = solver_first.try_solve("Tính đạo hàm của x^3 - 2x")
    assert result is not None
    assert result["kind"] == "derivative"
    assert "3" in result["answer"] and "x**2" in result["answer"]


def test_derivative_of_definition():
    result = solver_first.try_solve("Tính đạo hàm của y = x^2 * sin(x)")
    assert result is not None
    assert result["kind"] == "derivative"


def test_derivative_exponential():
    result = solver_first.try_solve("Đạo hàm của x**2 * e**x")
    assert result is not None
    assert result["kind"] == "derivative"


def test_simplify_difference_of_squares():
    result = solver_first.try_solve("Rút gọn (x+1)^2 - x^2")
    assert result is not None
    assert result["kind"] == "simplify"
    assert "2" in result["answer"]
