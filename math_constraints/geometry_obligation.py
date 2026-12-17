"""Proof Obligation Tracking (P0).

Theo dõi **cáchProof Obligation Tracking (P0).

Theo dõi *các mệnh đề còn thiếu* khi chứng minh hình học: đã chứng minh được gì,
còn thiếu gì, bị block ở đâu. Dùng để sinh phản hồi có cấu trúc thay vì chỉ
"sai" / "đúng".

Module **không** phụ thuộc SymPy/numpy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    fail_result,
    make_report,
    pass_result,
    unknown_result,
)


@dataclass
class ProofObligation:
    """Một mệnh đề cần chứng minh."""

    id: str
    statement: str
    status: str = "open"  # "open" | "proven" | "blocked"
    reason: str = ""
    depends_on: list[str] = field(default_factory=list)
    evidence: str = ""


class ObligationTracker:
    """Quản lý danh sách các obligation trong một bài chứng minh."""

    def __init__(self, goal: str, givens: list[str] | None = None) -> None:
        self.goal = str(goal or "").strip()
        self.obligations: list[ProofObligation] = []
        self._next_id = 1
        # Mục tiêu chính luôn là obligation đầu tiên.
        if self.goal:
            self.add_obligation(self.goal, reason="Mục tiêu cần chứng minh")
        for given in (givens or []):
            given = str(given).strip()
            if given:
                self.add_obligation(
                    given, reason="Được cho trong đề bài", status="proven"
                )

    def add_obligation(
        self,
        statement: str,
        *,
        reason: str = "",
        status: str = "open",
        depends_on: list[str] | None = None,
    ) -> str:
        """Thêm obligation mới, trả về ID."""

        obligation_id = f"OBL-{self._next_id}"
        self._next_id += 1
        self.obligations.append(
            ProofObligation(
                id=obligation_id,
                statement=statement,
                status=status,
                reason=reason,
                depends_on=list(depends_on or []),
            )
        )
        return obligation_id

    def prove(self, obligation_id: str, evidence: str = "") -> bool:
        """Đánh dấu obligation đã chứng minh."""

        for obligation in self.obligations:
            if obligation.id == obligation_id:
                obligation.status = "proven"
                obligation.evidence = evidence or obligation.evidence
                return True
        return False

    def block(self, obligation_id: str, reason: str) -> bool:
        """Đánh dấu obligation bị block (không thể chứng minh với dữ kiện hiện tại)."""

        for obligation in self.obligations:
            if obligation.id == obligation_id:
                obligation.status = "blocked"
                obligation.reason = reason
                return True
        return False

    def remaining(self) -> list[ProofObligation]:
        """Danh sách obligation chưa chứng minh."""

        return [o for o in self.obligations if o.status == "open"]

    def blocked(self) -> list[ProofObligation]:
        """Danh sách obligation bị block."""

        return [o for o in self.obligations if o.status == "blocked"]

    def status(self) -> str:
        """Tổng thể: "complete" | "blocked" | "incomplete"."""

        if any(o.status == "blocked" for o in self.obligations):
            return "blocked"
        if self.remaining():
            return "incomplete"
        return "complete"

    def report(self) -> ConstraintReport:
        """Báo cáo ràng buộc cho hệ thống chấm điểm."""

        results: list[ConstraintResult] = []
        for obligation in self.obligations:
            if obligation.status == "proven":
                results.append(
                    pass_result(
                        obligation.id,
                        f"Đã chứng minh: {obligation.statement}",
                        source="geometry_obligation",
                    )
                )
            elif obligation.status == "blocked":
                results.append(
                    fail_result(
                        obligation.id,
                        f"Bị block: {obligation.reason}",
                        offending_value=obligation.statement,
                        source="geometry_obligation",
                    )
                )
            else:
                results.append(
                    unknown_result(
                        obligation.id,
                        f"Chưa chứng minh: {obligation.statement}",
                        source="geometry_obligation",
                    )
                )
        return make_report(results)


__all__ = [
    "ProofObligation",
    "ObligationTracker",
]
