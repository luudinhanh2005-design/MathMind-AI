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


def test_derived_quantity_stays_unverified():
    question = "Tính tổng các nghiệm của phương trình x^2 - 5x + 6 = 0"
    assert status(question, "5") == "unverified"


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


def test_disabled_verifier_returns_unverified(monkeypatch):
    monkeypatch.setattr(verifier, "VERIFY_ENABLED", False)
    result = verify_answer("Giải phương trình x + 1 = 2", "", "1")
    assert result.status == "unverified"


def test_result_to_dict_contains_retried():
    result = verify_answer("Giải phương trình x + 1 = 2", "", "1")
    payload = result.to_dict()
    assert set(payload) == {"status", "method", "detail", "retried"}
