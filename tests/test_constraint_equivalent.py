"""Pha 6.2 — Nhóm test Tương đương hình thức (Equivalent Valid).

Mỗi dòng trong ``data/evaluation/constraints/valid_cases.csv`` là một đáp án
đúng nhưng viết ở dạng khác, hệ kiểm chứng **không được chấm oan** (phải không
kết luận FAIL). Mục tiêu: false-reject = 0%.

Nhóm bao quát:

- Cùng một đáp án nhưng viết khác dạng:
  \(0.5\) vs \(\frac{1}{2}\); \(x \in (1; 2)\) vs \(1 < x < 2\);
  \(2\sqrt{3}\) vs \(\sqrt{12}\); \(\{1; 2\}\) vs \(\{2; 1\}\).
- Quy đổi đơn vị cùng chiều: \(40\text{ cm}\) vs \(0.4\text{ m}\);
  \(1\text{ km}\) vs \(1000\text{ m}\).
- Các trường hợp hợp lệ khác trong corpus (miền xác định, hình học an toàn, …).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from math_constraints.status import Status
from scripts.evaluate_constraints import _read_cases, _run_case

BASE_DIR = Path(__file__).resolve().parents[1]
VALID_PATH = BASE_DIR / "data" / "evaluation" / "constraints" / "valid_cases.csv"

VALID_ROWS = _read_cases(VALID_PATH)


@pytest.mark.parametrize(
    "row",
    VALID_ROWS,
    ids=[row.get("id", "") for row in VALID_ROWS],
)
def test_equivalent_valid_not_rejected(row):
    """Mọi đáp án tương đương hợp lệ phải không bị chấm oan (không FAIL)."""
    report = _run_case(row)

    assert report.overall_status is not Status.FAIL, (
        f"{row.get('id')}: chấm oan valid case "
        f"({report.overall_status.value})"
    )


def test_equivalent_zero_false_reject():
    """False-reject trên toàn bộ nhóm valid phải bằng 0% (invariant Pha 5/6)."""
    rejected = [
        row.get("id")
        for row in VALID_ROWS
        if _run_case(row).overall_status is Status.FAIL
    ]
    assert rejected == [], f"False-reject trên các case: {rejected}"
