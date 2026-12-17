"""Trạng thái và cấu trúc kết quả cho hệ thống điều kiện ràng buộc.

Module này là nền tảng của package ``math_constraints``: mọi rule trả về
``ConstraintResult`` và được tổng hợp thành ``ConstraintReport``.

Nguyên tắc an toàn: mặc định ``UNKNOWN``. Chỉ trả ``FAIL`` khi chắc chắn vi
phạm, tránh chấm oan đáp án đúng.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable


class Status(str, Enum):
    """Kết quả của một rule hoặc của cả báo cáo."""

    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class ConstraintResult:
    """Kết quả của một rule đơn lẻ."""

    rule_id: str
    status: Status
    message: str
    offending_value: Any = None
    source: str = ""


@dataclass
class ConstraintReport:
    """Tổng hợp nhiều ``ConstraintResult``.

    ``overall_status``:
    - ``FAIL`` nếu có ít nhất một FAIL;
    - ``PASS`` nếu có ít nhất một PASS và không có FAIL;
    - ``UNKNOWN`` nếu còn lại.
    """

    results: list[ConstraintResult] = field(default_factory=list)
    latency_ms: float = 0.0

    @property
    def overall_status(self) -> Status:
        statuses = {result.status for result in self.results}
        if Status.FAIL in statuses:
            return Status.FAIL
        if Status.PASS in statuses:
            return Status.PASS
        return Status.UNKNOWN

    @property
    def is_valid(self) -> bool:
        """True khi không có vi phạm (PASS hoặc UNKNOWN)."""
        return self.overall_status is not Status.FAIL

    def get_failure_reasons(self) -> list[str]:
        return [
            f"[{result.rule_id}] {result.message}"
            for result in self.results
            if result.status is Status.FAIL
        ]

    def extend(self, results: Iterable[ConstraintResult]) -> "ConstraintReport":
        self.results.extend(results)
        return self


def pass_result(
    rule_id: str, message: str = "", source: str = ""
) -> ConstraintResult:
    return ConstraintResult(
        rule_id=rule_id, status=Status.PASS, message=message, source=source
    )


def fail_result(
    rule_id: str,
    message: str,
    offending_value: Any = None,
    source: str = "",
) -> ConstraintResult:
    return ConstraintResult(
        rule_id=rule_id,
        status=Status.FAIL,
        message=message,
        offending_value=offending_value,
        source=source,
    )


def unknown_result(
    rule_id: str, message: str = "", source: str = ""
) -> ConstraintResult:
    return ConstraintResult(
        rule_id=rule_id, status=Status.UNKNOWN, message=message, source=source
    )


def make_report(
    results: Iterable[ConstraintResult] | None = None,
    latency_ms: float = 0.0,
) -> ConstraintReport:
    return ConstraintReport(list(results or []), latency_ms=latency_ms)


def merge_reports(reports: Iterable[ConstraintReport]) -> ConstraintReport:
    merged = ConstraintReport()
    for report in reports:
        merged.results.extend(report.results)
        merged.latency_ms += report.latency_ms
    return merged
