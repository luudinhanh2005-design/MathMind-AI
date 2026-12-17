"""Pipeline chấm đáp án 3 trạng thái: PASS / FAIL / UNKNOWN.

Thứ tự (short-circuit khi chắc chắn FAIL, nhưng vẫn giữ các PASS đã có):

1. Tiền kiểm tra hình học (``check_pre_solve``) — FAIL cứng.
2. ``CMP-01`` thiếu nghiệm (chỉ khi được bật).
3. ``check_roots`` (khi caller truyền danh sách nghiệm).
4. ``check_answer`` (miền giá trị, đơn vị, tập nghiệm).
5. ``TRG-01/02`` lượng giác.

Mọi bước nặng chạy trong sandbox; hết ngân sách → thêm ``SBOX-00 UNKNOWN``
và trả phần còn lại. Không bao giờ để exception thoát ra ngoài.
"""

from __future__ import annotations

import os
import time
from typing import Any

from . import sandbox
from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    make_report,
    unknown_result,
)

PIPELINE_ENABLED = os.getenv(
    "MATH_CONSTRAINTS_PIPELINE", "0"
).strip().lower() in {"1", "true", "yes"}

_MIN_STAGE_BUDGET = 0.05


def is_pipeline_enabled() -> bool:
    return PIPELINE_ENABLED


def _result_from_dict(data: dict[str, Any]) -> ConstraintResult:
    try:
        status = Status(str(data.get("status", "UNKNOWN")).upper())
    except ValueError:
        status = Status.UNKNOWN
    return ConstraintResult(
        rule_id=str(data.get("rule_id", "")),
        status=status,
        message=str(data.get("message", "")),
        offending_value=data.get("offending_value"),
        source=str(data.get("source", "")),
    )


def _has_failure(results: list[ConstraintResult]) -> bool:
    return any(item.status is Status.FAIL for item in results)


def _run_stage(
    kind: str,
    payload: dict[str, Any],
    results: list[ConstraintResult],
    remaining: float,
) -> float:
    """Chạy một stage sandbox, thêm kết quả; trả thời gian còn lại."""

    timeout = max(min(remaining, 1.5), _MIN_STAGE_BUDGET)
    started = time.perf_counter()
    try:
        data = sandbox.run_with_budget(kind, payload, timeout=timeout)
    except sandbox.BudgetExceeded:
        results.append(
            unknown_result(
                "SBOX-00",
                f"Bỏ qua bước {kind}: vượt ngân sách thời gian/độ phức tạp.",
            )
        )
        return 0.0
    except Exception as exc:  # noqa: BLE001 - lỗi sandbox không được làm hỏng request
        results.append(
            unknown_result("SBOX-00", f"Bỏ qua bước {kind}: {type(exc).__name__}.")
        )
        return max(remaining - (time.perf_counter() - started), 0.0)

    elapsed = time.perf_counter() - started
    if isinstance(data, list):
        results.extend(_result_from_dict(item) for item in data if isinstance(item, dict))
    return max(remaining - elapsed, 0.0)


def _finalize(
    results: list[ConstraintResult],
    started: float,
    question: str,
    answer: str,
    solution: str | None,
) -> ConstraintReport:
    """Đóng gói report + ghi log observability (nếu được bật)."""

    report = make_report(results, latency_ms=(time.perf_counter() - started) * 1000)
    try:
        from .observability import maybe_record

        maybe_record(
            report,
            question=question,
            answer=answer,
            solution=solution,
            source="pipeline",
        )
    except Exception:  # noqa: BLE001 - log lỗi không được làm hỏng chấm điểm
        pass
    return report


def evaluate_answer(
    question: str,
    answer: str,
    roots: list | None = None,
    *,
    solution: str | None = None,
    variable: str | None = None,
    budget: float = 1.5,
) -> ConstraintReport:
    """Chấm ``answer`` cho ``question`` bằng toàn bộ hệ ràng buộc.

    ``solution`` (tuỳ chọn): lời giải từng bước của LLM; khi có, pipeline chạy
    thêm kiểm tra tương đương giữa các bước (STEP-01..04).
    """

    started = time.perf_counter()
    results: list[ConstraintResult] = []

    try:
        remaining = max(float(budget), _MIN_STAGE_BUDGET)

        # 1) Tiền kiểm tra hình học.
        try:
            from .pre_solve import check_pre_solve

            pre_report = check_pre_solve(question)
            # Chỉ giữ kết quả có thông tin (PASS/FAIL); UNKNOWN GEO-00 chỉ là
            # dấu hiệu "không áp dụng" nên bỏ để report gọn.
            if any(item.status is not Status.UNKNOWN for item in pre_report.results):
                results.extend(pre_report.results)
        except Exception:  # noqa: BLE001
            pass

        if _has_failure(results):
            return _finalize(results, started, question, answer, solution)

        # 2) CMP-01: chỉ chạy khi được bật.
        try:
            from .completeness import is_cmp_enabled

            cmp_enabled = is_cmp_enabled()
        except Exception:  # noqa: BLE001
            cmp_enabled = False
        if cmp_enabled and answer:
            remaining = _run_stage(
                "missing_roots",
                {"question": question, "answer": answer, "cmp": True},
                results,
                remaining,
            )
            if _has_failure(results):
                return _finalize(results, started, question, answer, solution)

        # 3) Kiểm tra nghiệm ngoại lai nếu có danh sách nghiệm.
        if roots:
            remaining = _run_stage(
                "roots", {"question": question, "roots": list(roots)}, results, remaining
            )
            if _has_failure(results):
                return _finalize(results, started, question, answer, solution)

        # 4) Kiểm tra tương đương từng bước của lời giải (nếu có).
        if solution:
            remaining = _run_stage(
                "steps",
                {"solution": solution, "variable": variable},
                results,
                remaining,
            )
            if _has_failure(results):
                return _finalize(results, started, question, answer, solution)

        # 5) Miền giá trị / đơn vị / tập nghiệm của đáp án cuối.
        if answer:
            remaining = _run_stage(
                "answer", {"question": question, "answer": answer}, results, remaining
            )
            if _has_failure(results):
                return _finalize(results, started, question, answer, solution)

        # 6) Lượng giác: rẻ, chạy inline.
        try:
            from .trig_rules import check_angle_ambiguity, check_trig_range

            range_result = check_trig_range(question)
            if range_result is not None:
                results.append(range_result)
            ambiguity_result = check_angle_ambiguity(question, answer or "")
            if ambiguity_result is not None:
                results.append(ambiguity_result)
        except Exception:  # noqa: BLE001
            pass

    except Exception as exc:  # noqa: BLE001 - tuyệt đối không để exception thoát
        results.append(
            unknown_result("SBOX-00", f"Pipeline lỗi: {type(exc).__name__}.")
        )

    return _finalize(results, started, question, answer, solution)
