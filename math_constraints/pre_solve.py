"""Kiểm tra trước khi giải (pre-solve) — chỉ các trường hợp chắc chắn.

Cổng này chạy trước LLM và chỉ chặn khi dữ kiện số học rõ ràng mâu thuẫn
(ví dụ ba cạnh vi phạm bất đẳng thức tam giác). Mọi trường hợp không chắc
chắn trả ``UNKNOWN`` để pipeline tiếp tục giải bình thường.
"""

from __future__ import annotations

import time

from .context import extract_context
from .geometry_rules import check_geometry_givens
from .status import ConstraintReport, make_report, unknown_result


def check_pre_solve(question: str) -> ConstraintReport:
    started = time.perf_counter()
    context = extract_context(question)
    if context.skip_value_check:
        return make_report(
            [unknown_result("CTX-00", "Câu hỏi tham số/biện luận: bỏ qua pre-solve.")],
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    results = check_geometry_givens(question)

    # P2 (mặc định tắt): chỉ chạy khi bật cờ.
    try:
        from . import is_p2_enabled

        if is_p2_enabled():
            from .algebra_rules import check_sin_cos_from_text

            sincos = check_sin_cos_from_text(question)
            if sincos is not None:
                results.append(sincos)
    except Exception:  # noqa: BLE001
        pass

    if not results:
        results = [
            unknown_result(
                "GEO-00",
                "Không đủ dữ kiện hình học chắc chắn để kiểm tra trước khi giải.",
            )
        ]
    return make_report(
        results,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
