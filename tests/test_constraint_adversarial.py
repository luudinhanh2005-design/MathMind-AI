"""Pha 6.1 — Nhóm test Bẫy logic (Adversarial Traps).

Mỗi dòng trong ``data/evaluation/constraints/trap_cases.csv`` là một bẫy logic
khả năng gây chấm sai nếu hệ kiểm chứng không đủ chặt. Mọi case trong nhóm này
phải kết luận **FAIL** (đã bắt được bẫy), kèm rule_id tương ứng nếu CSV khai báo.

Nhóm bao quát:

- Chia hai vế cho ẩn số làm mất nghiệm  (\(x^2 = x \rightarrow x = 1\), thiếu \(x = 0\)) — CMP-01.
- Quên loại nghiệm ngoại lai ở phương trình chứa ẩn ở mẫu hoặc căn thức — DOM-01/EXO-01.
- Biên luận tham số quên xét trường hợp hệ số \(a = 0\) — ALG-04.
- Nhầm lẫn giữa độ và radian (\(\sin(30)\) vs \(\sin(30^\circ)\)) — TRG-01/02.
- Và các bẫy còn lại trong corpus (miền xác định, hình học, đơn vị, …).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from math_constraints.status import Status
from scripts.evaluate_constraints import _read_cases, _run_case

BASE_DIR = Path(__file__).resolve().parents[1]
TRAP_PATH = BASE_DIR / "data" / "evaluation" / "constraints" / "trap_cases.csv"

TRAP_ROWS = _read_cases(TRAP_PATH)


def _failing_rule_ids(report) -> set[str]:
    return {
        item.rule_id.upper()
        for item in report.results
        if item.status is Status.FAIL
    }


@pytest.mark.parametrize(
    "row",
    TRAP_ROWS,
    ids=[row.get("id", "") for row in TRAP_ROWS],
)
def test_adversarial_trap_is_caught(row):
    """Mọi bẫy logic phải bị bắt (FAIL) và đúng rule đã khai báo."""
    report = _run_case(row)

    assert report.overall_status is Status.FAIL, (
        f"{row.get('id')}: mong đợi FAIL, nhận {report.overall_status.value}"
    )

    expected_rule = (row.get("expected_rule") or "").strip().upper()
    if expected_rule:
        assert expected_rule in _failing_rule_ids(report), (
            f"{row.get('id')}: không thấy rule {expected_rule} ở trạng thái FAIL"
        )


def test_adversarial_catch_rate_meets_threshold():
    """Catch rate trên toàn bộ nhóm bẫy phải >= 95% (ngưỡng Pha 5/6)."""
    total = len(TRAP_ROWS)
    caught = 0
    for row in TRAP_ROWS:
        report = _run_case(row)
        if report.overall_status is Status.FAIL:
            caught += 1
    catch_rate = caught / total * 100 if total else 0.0
    assert catch_rate >= 95.0, f"Catch rate {catch_rate:.2f}% < 95% ({caught}/{total})"
