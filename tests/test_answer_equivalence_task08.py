import pytest
from answer_equivalence import compare_answers


def test_percent_latex_equals_plain_number():
    # TASK 07.2 evidence: id 3005/3434 false negative (75% vs 75, 50% vs 50)
    r = compare_answers(r"75\%", "75")
    assert r["verdict"] == "PASS"
    assert r["method"] in {"percent_equivalent", "symbolic", "numeric"}


def test_plain_number_equals_percent_latex():
    r = compare_answers("50", r"50\%")
    assert r["verdict"] == "PASS"


def test_percent_does_not_make_wrong_answer_pass():
    r = compare_answers(r"75\%", "74")
    assert r["verdict"] == "FAIL"


def test_percent_fraction_equivalence_still_works():
    # Must not regress: symbolic interpretation of percent remains valid.
    r = compare_answers(r"25\%", r"\frac{1}{4}")
    assert r["verdict"] == "PASS"
