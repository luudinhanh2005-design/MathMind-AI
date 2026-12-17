"""Solution Consistency Checker (P1).

Chặn mâu thuẫn giữa **lời giải từng bước** và **đáp án cuối cùng** đưa ra.

Nguyên tắc an toàn: chỉ trả ``FAIL`` khi chắc chắn hai bên khác nhau (cả hai
đều parse được giá trị/tập nghiệm và không khớp). Không parse được -> ``UNKNOWN``,
không bao giờ FAIL oan.
"""

from __future__ import annotations

import re
from typing import Any

from .answer_extractor import normalize_answer
from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    fail_result,
    make_report,
    pass_result,
    unknown_result,
)


def _last_conclusion_line(solution: str) -> str:
    """Lấy dòng kết luận cuối cùng của lời giải (dùng để đối chiếu)."""

    if not solution:
        return ""
    lines = [ln.strip() for ln in str(solution).splitlines() if ln.strip()]
    if not lines:
        return ""
    # Ưu tiên dòng chứa \boxed{} ở cuối.
    for ln in reversed(lines):
        if "\\boxed" in ln:
            return ln
    # Sau đó dòng nêu kết luận bằng chữ/ký hiệu.
    for ln in reversed(lines):
        if re.search(
            r"\b(vậy|cho|kết luận|ket luan|=>|⇒|∴|vậy nên)\b", ln, re.IGNORECASE
        ):
            return ln
    return lines[-1]


def _extract_values(answer_text: str) -> list[Any] | None:
    """Trích danh sách giá trị từ đáp án/chuỗi kết luận; ``None`` nếu không parse."""

    if not answer_text:
        return None
    normalized = normalize_answer(answer_text)
    if not normalized["success"]:
        return None
    return normalized["answer"]


def _values_equal(first: Any, second: Any) -> bool:
    """So hai giá trị (số/tuple/chuỗi) xem có khớp không."""

    if isinstance(first, tuple) and isinstance(second, tuple):
        if len(first) != len(second):
            return False
        return all(_values_equal(a, b) for a, b in zip(first, second))
    if isinstance(first, (int, float)) and isinstance(second, (int, float)):
        return abs(float(first) - float(second)) < 1e-9
    if isinstance(first, str) and isinstance(second, str):
        return first.strip().lower() == second.strip().lower()
    return str(first) == str(second)


def check_solution_consistency(
    question: str,
    solution: str,
    final_answer: str,
) -> ConstraintReport:
    """Kiểm tra mâu thuẫn giữa lời giải và đáp án cuối.

    Trả về ``ConstraintReport`` với rule ``CONS-01``:

    - ``FAIL``: lời giải kết luận một giá trị, đáp án cuối là giá trị khác.
    - ``UNKNOWN``: không parse được một trong hai bên.
    - ``PASS``: hai bên khớp (hoặc một bên trống -> bỏ qua).
    """

    started_ms = 0.0
    import time

    started_ms = time.perf_counter()

    results: list[ConstraintResult] = []

    if not solution or not final_answer:
        return make_report(
            [unknown_result("CONS-00", "Thiếu lời giải hoặc đáp án cuối để đối chiếu.")],
            latency_ms=(time.perf_counter() - started_ms) * 1000,
        )

    conclusion_line = _last_conclusion_line(solution)
    solution_values = _extract_values(conclusion_line)
    final_values = _extract_values(final_answer)

    if solution_values is None and final_values is None:
        return make_report(
            [
                unknown_result(
                    "CONS-00",
                    "Không parse được giá trị từ lời giải và đáp án cuối.",
                )
            ],
            latency_ms=(time.perf_counter() - started_ms) * 1000,
        )

    if solution_values is None or final_values is None:
        return make_report(
            [
                unknown_result(
                    "CONS-00",
                    "Chỉ parse được một bên, không đủ để đối chiếu.",
                )
            ],
            latency_ms=(time.perf_counter() - started_ms) * 1000,
        )

    # So sánh tập giá trị hai chiều: mọi giá trị ở bên này đều phải có ở bên kia
    # (đủ cho trường hợp đáp án đa nghiệm liệt kê khác thứ tự).
    def _in_list(value, lst):
        return any(_values_equal(value, other) for other in lst)

    solution_subset = all(_in_list(sv, final_values) for sv in solution_values)
    final_subset = all(_in_list(fv, solution_values) for fv in final_values)
    matched = solution_subset and final_subset

    if matched:
        return make_report(
            [
                pass_result(
                    "CONS-01",
                    "Kết luận lời giải khớp với đáp án cuối cùng.",
                    source="consistency",
                )
            ],
            latency_ms=(time.perf_counter() - started_ms) * 1000,
        )

    return make_report(
        [
            fail_result(
                "CONS-01",
                (
                    "Mâu thuẫn: lời giải kết luận "
                    f"{', '.join(str(v) for v in solution_values)} "
                    f"nhưng đáp án cuối là "
                    f"{', '.join(str(v) for v in final_values)}."
                ),
                offending_value={
                    "solution": solution_values,
                    "final_answer": final_values,
                },
                source="consistency",
            )
        ],
        latency_ms=(time.perf_counter() - started_ms) * 1000,
    )


__all__ = ["check_solution_consistency"]
