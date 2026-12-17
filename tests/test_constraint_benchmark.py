"""Test Pha 5.3 + Pha 6: benchmark CSV theo từng case + invariant không chấm oan.

Mỗi dòng trong ``data/evaluation/constraints/*.csv`` là một test độc lập, nên
khi một rule hồi quy, pytest chỉ đích danh case (ID) bị hỏng. Ngoài ra có test
invariant chạy toàn bộ valid một lượt để bắt bất kỳ false-reject nào.

Hai nhóm test Pha 6 được tách ra file độc lập:

- ``tests/test_constraint_adversarial.py`` (6.1): nhóm bẫy logic, mọi case
  phải kết luận FAIL (đã bắt được bẫy).
- ``tests/test_constraint_equivalent.py`` (6.2): nhóm tương đương hợp lệ,
  mọi case phải không bị chấm oan (không FAIL).

File này giữ tổng quan: invariant false-reject = 0%, ngưỡng kích thước corpus,
và kiểm tra schema/ID duy nhất của CSV.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from math_constraints.status import Status
from scripts.evaluate_constraints import _read_cases, _run_case

BASE_DIR = Path(__file__).resolve().parents[1]
TRAP_PATH = BASE_DIR / "data" / "evaluation" / "constraints" / "trap_cases.csv"
VALID_PATH = BASE_DIR / "data" / "evaluation" / "constraints" / "valid_cases.csv"

TRAP_ROWS = _read_cases(TRAP_PATH)
VALID_ROWS = _read_cases(VALID_PATH)

REQUIRED_COLUMNS = {
    "id",
    "category",
    "stage",
    "question",
    "expected_status",
    "answer",
    "roots",
}


def _failing_rule_ids(report) -> set[str]:
    return {item.rule_id.upper() for item in report.results if item.status is Status.FAIL}


@pytest.mark.parametrize(
    "row", TRAP_ROWS, ids=[row.get("id", "") for row in TRAP_ROWS]
)
def test_trap_case_is_caught(row):
    report = _run_case(row)
    assert report.overall_status is Status.FAIL, (
        f"{row.get('id')}: mong đợi FAIL, nhận {report.overall_status.value}"
    )
    expected_rule = (row.get("expected_rule") or "").strip().upper()
    if expected_rule:
        assert expected_rule in _failing_rule_ids(report), (
            f"{row.get('id')}: không thấy rule {expected_rule} ở trạng thái FAIL"
        )


@pytest.mark.parametrize(
    "row", VALID_ROWS, ids=[row.get("id", "") for row in VALID_ROWS]
)
def test_valid_case_not_rejected(row):
    report = _run_case(row)
    assert report.overall_status is not Status.FAIL, (
        f"{row.get('id')}: chấm oan valid case ({report.overall_status.value})"
    )


def test_all_valid_cases_have_zero_false_reject():
    rejected = [
        row.get("id")
        for row in VALID_ROWS
        if _run_case(row).overall_status is Status.FAIL
    ]
    assert rejected == []


def test_corpus_meets_phase5_size_thresholds():
    # Ngưỡng DoD Pha 5: đủ lớn để đo có ý nghĩa, không chỉ vài case mẫu.
    assert len(TRAP_ROWS) >= 150
    assert len(VALID_ROWS) >= 100


def test_csv_schema_and_unique_ids():
    for path, rows in ((TRAP_PATH, TRAP_ROWS), (VALID_PATH, VALID_ROWS)):
        assert rows, f"{path.name} rỗng"
        assert REQUIRED_COLUMNS <= set(rows[0]), f"{path.name} thiếu cột bắt buộc"
        ids = [row.get("id") for row in rows]
        assert len(ids) == len(set(ids)), f"{path.name} có ID trùng"
