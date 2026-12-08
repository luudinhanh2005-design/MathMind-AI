import pytest
from answer_equivalence import compare_answers

def test_mbox_unit_equivalent_to_text_unit():
    # TASK 05 evidence: id 3254 baseline/task03 UNPARSEABLE due to \mbox not recognized
    r = compare_answers(r"144\text{ m}^3", r"144 \mbox{ m}^3")
    assert r["verdict"] == "PASS"

def test_mbox_cm2():
    r = compare_answers(r"25\text{ cm}^2", r"25\mbox{ cm}^2")
    assert r["verdict"] == "PASS"

def test_mbox_does_not_make_wrong_answer_pass():
    r = compare_answers(r"144\text{ m}^3", r"145 \mbox{ m}^3")
    assert r["verdict"] == "FAIL"

def test_sqrt_fraction_unparseable_is_not_pass():
    # TASK 05: these were UNPARSEABLE; answers are mathematically wrong. Must not become PASS.
    r = compare_answers(r"\frac{6 \sqrt{105}}{7}", r"\sqrt{15}")
    assert r["verdict"] in {"FAIL", "UNPARSEABLE"}

def test_refusal_not_pass():
    r = compare_answers("Không thể xác định chính xác góc quay", r"180^{\circ}")
    assert r["verdict"] != "PASS"

def test_formula_not_pass():
    r = compare_answers(r"\pi r^2", r"25\pi")
    assert r["verdict"] != "PASS"
