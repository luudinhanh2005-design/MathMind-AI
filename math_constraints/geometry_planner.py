"""Geometry Proof Planner (P0).

Từ dữ kiện đã cho (givens) và mục tiêu cần chứng minh (goal), sinh **kế hoạch**
các bước chứng minh: định lý nào nên dùng, suy ra gì, còn thiếu điều kiện gì.

Module **không** phụ thuộc SymPy/numpy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .geometry_theorem import (
    GeometryTheorem,
    check_theorem_applies,
    get_theorem,
    suggest_theorems,
)


@dataclass
class ProofStep:
    """Một bước trong kế hoạch chứng minh."""

    step: int
    action: str  # "apply_theorem" | "deduce" | "check_goal" | "missing_condition"
    theorem_id: str | None = None
    description: str = ""
    derived: str | None = None
    depends_on: list[int] = field(default_factory=list)
    missing_conditions: list[str] = field(default_factory=list)


class ProofPlanner:
    """Lập kế hoạch chứng minh hình học."""

    def __init__(self, max_steps: int = 8) -> None:
        self.max_steps = max_steps

    def plan_proof(
        self,
        givens: list[str],
        goal: str,
        *,
        available_theorems: list[str] | None = None,
    ) -> list[ProofStep]:
        """Sinh kế hoạch chứng minh từ ``givens`` hướng đến ``goal``.

        Trả về danh sách ``ProofStep``. Mỗi bước là áp dụng một định lý thỏa
        mãn điều kiện từ dữ kiện hiện tại, suy ra kết luận mới, rồi thêm kết
                                    luận đó vào dữ kiện cho bước tiếp theo.
        Dừng khi đạt mục tiêu, hết định lý gợi ý, hoặc đạt ``max_steps``.
        """

        givens = [str(g).strip() for g in givens if str(g).strip()]
        goal = str(goal or "").strip()
        available = set(available_theorems or [])
        steps: list[ProofStep] = []
        known = list(givens)
        used_theorems: set[str] = set()
        step_no = 0

        while step_no < self.max_steps:
            step_no += 1
            # Gợi ý định lý chưa dùng, có thể áp dụng với dữ kiện hiện tại.
            candidates = suggest_theorems(known, goal)
            chosen = None
            for theorem_id in candidates:
                if available and theorem_id not in available:
                    continue
                if theorem_id in used_theorems:
                    continue
                theorem = get_theorem(theorem_id)
                if theorem is None:
                    continue
                applies, missing = check_theorem_applies(
                    theorem_id, known, goal
                )
                if applies:
                    chosen = theorem
                    break
            if chosen is None:
                # Không còn định lý nào áp dụng được: kiểm tra mục tiêu đã đạt chưa.
                goal_keywords = [w for w in goal.split() if len(w) > 2]
                if any(kw.lower() in " ".join(known).lower() for kw in goal_keywords):
                    steps.append(
                        ProofStep(
                            step=step_no,
                            action="check_goal",
                            description="Mục tiêu đã có trong dữ kiện, coi như đạt.",
                            derived=goal,
                            depends_on=list(range(1, step_no)),
                        )
                    )
                else:
                    steps.append(
                        ProofStep(
                            step=step_no,
                            action="missing_condition",
                            description=(
                                "Không còn định lý có thể áp dụng từ dữ kiện hiện tại; "
                                "cần thêm giả thiết."
                            ),
                            missing_conditions=[goal],
                        )
                    )
                break

            used_theorems.add(chosen.id)
            applies, missing = check_theorem_applies(chosen.id, known, goal)
            steps.append(
                ProofStep(
                    step=step_no,
                    action="apply_theorem",
                    theorem_id=chosen.id,
                    description=f"Áp dụng định lý {chosen.name} ({chosen.id}).",
                    derived=chosen.conclusion,
                    missing_conditions=missing,
                    depends_on=list(range(1, step_no)),
                )
            )
            known.append(chosen.conclusion)

            # Nếu kết luận của định lý này chạm mục tiêu, dừng.
            if goal and chosen.conclusion.lower() in goal.lower():
                break

        return steps

    def plan_summary(self, steps: list[ProofStep]) -> dict[str, Any]:
        """Tóm tắt kế hoạch: số bước, định lý dùng, còn thiếu gì."""

        theorem_ids = [
            s.theorem_id for s in steps if s.action == "apply_theorem" and s.theorem_id
        ]
        missing = []
        for s in steps:
            missing.extend(s.missing_conditions)
        return {
            "num_steps": len(steps),
            "theorems_used": theorem_ids,
            "missing_conditions": missing,
            "complete": not missing and any(
                s.action == "check_goal" for s in steps
            ),
        }


__all__ = [
    "ProofStep",
    "ProofPlanner",
]
