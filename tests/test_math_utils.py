from math_utils import extract_boxed, normalize_answer


def test_extract_simple():
    assert extract_boxed(r"Vậy $x = \boxed{3}$.") == "3"


def test_extract_nested_braces():
    text = r"Đáp án là \boxed{\frac{1}{2}}."
    assert extract_boxed(text) == r"\frac{1}{2}"


def test_extract_none():
    assert extract_boxed("không có đáp án") == ""
    assert extract_boxed(r"\boxed{chưa đóng") == ""


def test_normalize_answer():
    assert normalize_answer(r"\boxed{\frac{1}{2}}") == "1/2"
    assert normalize_answer(" 5 ") == "5"
