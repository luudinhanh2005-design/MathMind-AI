"""Test Solution Consistency Checker (P1)."""

from __future__ import annotations

import pytest

from math_constraints.consistency import check_solution_consistency
from math_constraints.status import Status


@pytest.mark.parametrize(
    "solution, final_answer, expect",
    [
        # Đáp án cuối khớp kết luận lời giải.
        ("x^2 = 4\nx = 2, x = -2", r"\boxed{2; -2}", Status.PASS),
        ("x = 5", r"\boxed{5}", Status.PASS),
        # Mâu thuẫn: lời giải nhiều nghiệm, đáp án cuối chỉ một.
        ("x^2 = 4\nx = 2, x = -2", r"\boxed{2}", Status.FAIL),
        # Mâu thuẫn: lời giải một nghiệm, đáp án cuối nhiều.
        ("x = 2", r"\boxed{2; -2}", Status.FAIL),
        # Khác giá trị rõ ràng.
        ("x = 3", r"\boxed{7}", Status.FAIL),
    ],
)
def test_consistency_match_or_fail(solution, final_answer, expect):
    report = check_solution_consistency("x^2 = 4", solution, final_answer)
    statuses = {item.status for item in report.results}
    assert Status(expect.value) in statuses


def test_consistency_unknown_when_unparsed():
    report = check_solution_consistency(
        "x \in (1; 2)", "x = abcdef", r"\boxed{xyz}"
    )
    assert report.overall_status is Status.UNKNOWN


def test_consistency_skips_when_missing():
    report = check_solution_consistency("x = 1", "", r"\boxed{1}")
    assert report.overall_status is Status.UNKNOWN

    report = check_solution_consistency("x = 1", "x = 1", "")
    assert report.overall_status is Status.UNKNOWN
