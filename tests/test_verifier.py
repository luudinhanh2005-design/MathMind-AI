"""Test bộ kiểm chứng đáp án bằng SymPy.

Nguyên tắc: verifier chỉ báo ``failed`` khi chắc chắn sai; mọi trường hợp
không đủ chắc chắn phải là ``unverified``.
"""

import verifier
from verifier import verify_answer


def status(question: str, answer: str) -> str:
    return verify_answer(question, "", answer).status


def test_correct_roots_are_verified():
    result = verify_answer("Giải phương trình x^2 - 5x + 6 = 0", "", "{2,3}")
    assert result.status == "verified"
    assert result.method == "sympy_equation"


def test_wrong_roots_fail():
    result = verify_answer("Giải phương trình x^2 - 5x + 6 = 0", "", "4")
    assert result.status == "failed"


def test_partially_wrong_root_set_fails():
    assert status("Giải phương trình x^2 - 5x + 6 = 0", "{2,4}") == "failed"


def test_extraneous_root_is_rejected():
    question = r"Giải phương trình $\dfrac{x^2-1}{x-1}=0$"
    assert status(question, "1") == "failed"
    assert status(question, "-1") == "verified"


def test_no_solution_is_verified():
    question = "Giải phương trình x^2 + 1 = 0 trên tập số thực"
    assert status(question, "vô nghiệm") == "verified"


def test_claiming_no_solution_when_one_exists_fails():
    question = "Giải phương trình x^2 - 4 = 0"
    assert status(question, "vô nghiệm") == "failed"


def test_system_correct_pair_is_verified():
    question = r"Giải hệ phương trình $\begin{cases} x+y=3 \\ x-y=1 \end{cases}$"
    assert status(question, "(2,1)") == "verified"


def test_system_wrong_pair_fails():
    question = r"Giải hệ phương trình $\begin{cases} x+y=3 \\ x-y=1 \end{cases}$"
    assert status(question, "(3,1)") == "failed"


def test_word_problem_stays_unverified():
    question = (
        "Một rạp chiếu phim có 100 chỗ ngồi. Rạp bán vé người lớn giá 10 đô-la "
        "và vé trẻ em giá 6 đô-la, thu được 680 đô-la. Hỏi có bao nhiêu vé trẻ em?"
    )
    assert status(question, "65") == "unverified"


def test_root_count_is_verified_via_discriminant():
    """Δ = 1 > 0: x^2 - 5x + 6 = 0 có 2 nghiệm."""
    question = "Có bao nhiêu nghiệm của phương trình x^2 - 5x + 6 = 0?"
    assert status(question, "2") == "verified"
    assert status(question, "1") == "failed"
    question_no_real = "Có bao nhiêu nghiệm của phương trình x^2 + 1 = 0?"
    assert status(question_no_real, "0") == "verified"


def test_root_count_cubic_stays_unverified():
    question = "Có bao nhiêu nghiệm của phương trình x^3 - 6x^2 + 11x - 6 = 0?"
    assert status(question, "3") == "unverified"


def test_sum_of_roots_is_verified_via_vieta():
    """Vi-et: tổng các nghiệm của x^2 - 5x + 6 = 0 là 5."""
    question = "Tính tổng các nghiệm của phương trình x^2 - 5x + 6 = 0"
    assert status(question, "5") == "verified"
    """Vi-et: tổng các nghiệm của x^2 - 5x + 6 = 0 không phải 4."""
    assert status(question, "4") == "failed"


def test_derived_quantity_stays_unverified():
    """Không phải Vi-et bậc hai -> vẫn unverified."""
    question = (
        "Một rạp chiếu phim có 100 chỗ ngồi. Rạp bán vé người lớn giá 10 đô-la "
        "và vé trẻ em giá 6 đô-la, thu được 680 đô-la. Hỏi có bao nhiêu vé trẻ em?"
    )
    assert status(question, "65") == "unverified"


def test_unparseable_answer_stays_unverified():
    question = "Giải phương trình x + 1 = 2"
    assert status(question, r"\text{không rõ}") == "unverified"


def test_expression_without_equals_stays_unverified():
    assert status("Thu gọn biểu thức (x+1)^2", "x^2+2x+1") == "unverified"


def test_nested_fraction_in_denominator_is_parsed():
    """Regression: ``2^{x+1}`` từng bị hiểu thành phép nhân."""
    question = r"Giải cho $x$: $$\dfrac{66-2^x}{2^x+3}=\dfrac{4-2^x}{2^{x+1}+6}$$"
    assert status(question, "7") == "verified"
    assert status(question, "6") == "failed"


def test_sqrt_is_supported():
    question = r"Giải phương trình $\sqrt{x+1}=2$"
    assert status(question, "3") == "verified"
    assert status(question, "4") == "failed"


def test_inequality_plain_text_is_verified():
    """Đề không có $...$ vẫn phải nhận được bất phương trình."""
    question = "Giải bất phương trình x^2 - 5x + 6 > 0"
    assert status(question, "4") == "verified"
    assert status(question, "2") == "failed"


def test_inequality_interval_is_verified():
    question = "Giải bất phương trình x^2 - 4 <= 0"
    assert status(question, "[-2, 2]") == "verified"
    # Khoảng ngược (trái >= phải) chắc chắn sai.
    assert status(question, "(3, 1)") == "failed"


def test_inequality_answer_as_inequality():
    question = "Giải bất phương trình x - 1 > 0"
    assert status(question, "x > 1") == "verified"
    # Không chắc sai thì phải là unverified, không được failed.
    assert status(question, "x < 1") == "unverified"


def test_condition_is_not_treated_as_inequality_problem():
    """Điều kiện phụ "cho x > 0" không được dùng để kết luận đáp án."""
    question = "Cho x > 0. Tìm giá trị nhỏ nhất của x + 1/x"
    assert status(question, "2") == "unverified"


def test_condition_inequalities_do_not_fail_derived_answer():
    """Regression: $p>1$, $q>1$ là điều kiện, đáp án 1 là đại lượng suy ra."""
    question = (
        r"Cho hai số thực $p>1$ và $q>1$ sao cho $\frac{1}{p} + \frac{1}{q} = 1$, "
        r"giá trị của $(p-1)(q-1)$ là bao nhiêu?"
    )
    assert status(question, "1") == "unverified"


def test_counting_inequality_question_does_not_fail_count():
    """Regression: đáp án là số lượng số nguyên, không phải giá trị của n."""
    question = (
        r"Bao nhiêu số nguyên $n$ thỏa mãn cả hai bất phương trình "
        r"$4n + 3 < 25$ và $-7n + 5 < 24$?"
    )
    assert status(question, "8") == "unverified"


def test_expression_value_is_verified():
    assert status("Tính giá trị của 2^3 + 1", "9") == "verified"


def test_disabled_verifier_returns_unverified(monkeypatch):
    monkeypatch.setattr(verifier, "VERIFY_ENABLED", False)
    result = verify_answer("Giải phương trình x + 1 = 2", "", "1")
    assert result.status == "unverified"


def test_result_to_dict_contains_retried():
    result = verify_answer("Giải phương trình x + 1 = 2", "", "1")
    payload = result.to_dict()
    assert set(payload) == {"status", "method", "detail", "retried"}
