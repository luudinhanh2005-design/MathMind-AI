from math_utils import answers_equivalent, extract_boxed, normalize_answer


def test_extract_simple():
    assert extract_boxed(r"Vậy $x = \boxed{3}$.") == "3"


def test_extract_nested_braces():
    text = r"Đáp án là \boxed{\frac{1}{2}}."
    assert extract_boxed(text) == r"\frac{1}{2}"


def test_extract_none():
    assert extract_boxed("không có đáp án") == ""
    assert extract_boxed(r"\boxed{chưa đóng") == ""


def test_extract_last_boxed_wins():
    text = r"Trung gian \boxed{2.5}, cuối cùng \boxed{40}."
    assert extract_boxed(text) == "40"


def test_normalize_answer():
    assert normalize_answer(r"\boxed{\frac{1}{2}}") == "1/2"
    assert normalize_answer(" 5 ") == "5"


def test_answers_equivalent():
    assert answers_equivalent("3", "3")
    assert answers_equivalent(r"\frac{1}{2}", "0.5")
    assert not answers_equivalent(r"\frac{1}{2}", r"\frac{1}{3}")
    assert not answers_equivalent("", "3")


def test_answers_equivalent_ignores_trailing_units():
    assert answers_equivalent(r"65 \text{ vé trẻ em }", "65")
    assert answers_equivalent(r"22.8\ \text{ounces}", "22.8")
    assert answers_equivalent(r"2500\ \text{ft}^{2}", "2500")


def test_answers_equivalent_accepts_assignment_form():
    assert answers_equivalent("(a,b)=(2,12)", "(2,12)")
    assert answers_equivalent("x=3", "3")
    assert not answers_equivalent("x=3", "4")


def test_answers_equivalent_ignores_trailing_condition():
    assert answers_equivalent(r"c=b-1\;(b\neq 1)", "b - 1")
    assert answers_equivalent(r"x=2\ (x>0)", "2")


def test_answers_equivalent_ignores_latex_and_currency_noise():
    assert answers_equivalent(r"\displaystyle a=\frac{23}{2}", r"\frac{23}{2}")
    assert answers_equivalent(r"\$40", "40")
    assert answers_equivalent(r"\frac83", r"\frac{8}{3}")
