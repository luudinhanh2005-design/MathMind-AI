"""Các rule miền giá trị áp dụng lên đáp án cuối cùng.

Nhóm DOM-05..DOM-07 và kiểm tra số phức (EXO-02). Chỉ chạy khi ngữ cảnh đã
xác định rõ loại đại lượng; nếu không chắc chắn trả ``UNKNOWN``.
"""

from __future__ import annotations

import time

import sympy as sp

from .context import QuantityType, QuestionContext, extract_context
from .parser import has_complex, parse_answer_candidates, to_float
from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    fail_result,
    make_report,
    pass_result,
    unknown_result,
)


def check_complex_value(
    context: QuestionContext,
    value: sp.Expr,
    rule_id: str = "EXO-02",
) -> ConstraintResult:
    if has_complex(value) and not context.mentions_complex:
        return fail_result(
            rule_id,
            "Bài toán trên tập số thực nhưng đáp án chứa phần ảo.",
            offending_value=sp.sstr(value),
        )
    if has_complex(value):
        return pass_result(rule_id, "Đề có nhắc số phức nên nghiệm phức hợp lệ.")
    return pass_result(rule_id, "Đáp án là số thực.")


def check_domain_value(
    context: QuestionContext,
    value: sp.Expr,
) -> ConstraintResult | None:
    """Kiểm tra miền giá trị theo loại đại lượng; ``None`` nếu không áp dụng."""

    quantity = context.quantity
    if quantity in (QuantityType.UNKNOWN, QuantityType.REAL_NUMBER):
        return None

    number = to_float(value)
    if number is None:
        return unknown_result(
            _rule_for_quantity(quantity),
            "Không xác định được giá trị số của đáp án để kiểm tra miền.",
        )

    if quantity is QuantityType.POSITIVE_LENGTH:
        if number <= 0:
            return fail_result(
                "DOM-06",
                "Đại lượng hình học/thực tế phải là số dương.",
                offending_value=number,
            )
        return pass_result("DOM-06", "Độ dài/diện tích/thể tích dương.")

    if quantity is QuantityType.POSITIVE_INT:
        if number <= 0 or abs(number - round(number)) > 1e-9:
            return fail_result(
                "DOM-06",
                "Đại lượng đếm phải là số nguyên dương.",
                offending_value=number,
            )
        return pass_result("DOM-06", "Số đếm là số nguyên dương.")

    if quantity is QuantityType.NON_NEGATIVE_INT:
        if number < -1e-9 or abs(number - round(number)) > 1e-9:
            return fail_result(
                "DOM-06",
                "Đại lượng đếm phải là số nguyên không âm.",
                offending_value=number,
            )
        return pass_result("DOM-06", "Số đếm là số nguyên không âm.")

    if quantity is QuantityType.DIGIT:
        if abs(number - round(number)) > 1e-9 or number < -1e-9 or number > 9 + 1e-9:
            return fail_result(
                "DOM-09",
                "Chữ số phải là số nguyên nằm trong đoạn [0; 9].",
                offending_value=number,
            )
        return pass_result("DOM-09", "Giá trị là một chữ số hợp lệ.")

    if quantity is QuantityType.LEADING_DIGIT:
        if (
            abs(number - round(number)) > 1e-9
            or number < 1 - 1e-9
            or number > 9 + 1e-9
        ):
            return fail_result(
                "DOM-09",
                "Chữ số hàng đầu tiên phải là số nguyên nằm trong đoạn [1; 9].",
                offending_value=number,
            )
        return pass_result("DOM-09", "Chữ số hàng đầu tiên hợp lệ.")

    if quantity is QuantityType.INTEGER:
        if abs(number - round(number)) > 1e-9:
            return fail_result(
                "DOM-11",
                "Đại lượng được hỏi phải là số nguyên.",
                offending_value=number,
            )
        return pass_result("DOM-11", "Giá trị là số nguyên.")

    if quantity is QuantityType.PROBABILITY:
        if number < -1e-9 or number > 1 + 1e-9:
            return fail_result(
                "DOM-05",
                "Giá trị xác suất phải nằm trong đoạn [0; 1].",
                offending_value=number,
            )
        return pass_result("DOM-05", "Xác suất nằm trong [0; 1].")

    if quantity is QuantityType.PERCENTAGE:
        if number < -1e-9 or number > 100 + 1e-9:
            return fail_result(
                "DOM-05",
                "Giá trị phần trăm phải nằm trong đoạn [0; 100].",
                offending_value=number,
            )
        return pass_result("DOM-05", "Phần trăm nằm trong [0; 100].")

    if quantity is QuantityType.TRIG_RATIO:
        if abs(number) > 1 + 1e-9:
            return fail_result(
                "DOM-07",
                "Giá trị sin/cos phải nằm trong đoạn [-1; 1].",
                offending_value=number,
            )
        return pass_result("DOM-07", "Giá trị sin/cos nằm trong [-1; 1].")

    if quantity is QuantityType.TRIANGLE_ANGLE:
        if number <= 0 or number >= 180:
            return fail_result(
                "GEO-03",
                "Số đo góc của tam giác phải nằm trong khoảng (0°; 180°).",
                offending_value=number,
            )
        return pass_result("GEO-03", "Số đo góc tam giác hợp lệ.")

    return None


def _rule_for_quantity(quantity: QuantityType) -> str:
    if quantity in (QuantityType.PROBABILITY, QuantityType.PERCENTAGE):
        return "DOM-05"
    if quantity in (
        QuantityType.POSITIVE_LENGTH,
        QuantityType.POSITIVE_INT,
        QuantityType.NON_NEGATIVE_INT,
    ):
        return "DOM-06"
    if quantity in (QuantityType.DIGIT, QuantityType.LEADING_DIGIT):
        return "DOM-09"
    if quantity is QuantityType.INTEGER:
        return "DOM-11"
    if quantity is QuantityType.TRIG_RATIO:
        return "DOM-07"
    if quantity is QuantityType.TRIANGLE_ANGLE:
        return "GEO-03"
    return "DOM-00"


def check_answer(question: str, extracted_answer: str) -> ConstraintReport:
    """Kiểm tra đáp án cuối cùng theo ngữ cảnh đề bài."""

    started = time.perf_counter()
    context = extract_context(question)
    if context.skip_value_check:
        # Với câu hỏi tham số, thử kiểm tra điều kiện tham số trước.
        if context.parameter_var and context.condition_type:
            try:
                from .algebra_rules import check_parameter_condition_from_text
                param_results = check_parameter_condition_from_text(question, extracted_answer or "")
                if param_results:
                    # Nếu có FAIL -> trả FAIL ngay.
                    # Nếu chỉ PASS -> vẫn phải tiếp tục check giá trị nếu parse được.
                    failures = [r for r in param_results if r.status is Status.FAIL]
                    if failures:
                        return make_report(failures, latency_ms=(time.perf_counter() - started) * 1000)
                    # PASS: để pipeline tiếp tục kiểm tra giá trị bình thường (bỏ skip).
                    context.skip_value_check = False
            except Exception:  # noqa: BLE001
                pass
        if context.skip_value_check:
            return make_report(
                [unknown_result("CTX-00", "Câu hỏi dạng tham số/biện luận: bỏ qua kiểm tra giá trị.")],
                latency_ms=(time.perf_counter() - started) * 1000,
            )

    # Câu trả lời dạng kết luận bằng chữ (hệ phương trình / bậc hai) được
    # kiểm tra trước khi cố parse thành biểu thức số.
    claim_results: list[ConstraintResult] = []
    try:
        from .systems import check_system_answer

        system_result = check_system_answer(question, extracted_answer or "")
        if system_result is not None:
            claim_results.append(system_result)
    except Exception:  # noqa: BLE001
        pass
    try:
        from .algebra_rules import check_quadratic_claim_from_text

        quadratic_result = check_quadratic_claim_from_text(
            question, extracted_answer or ""
        )
        if quadratic_result is not None:
            claim_results.append(quadratic_result)
    except Exception:  # noqa: BLE001
        pass
    if claim_results:
        return make_report(
            claim_results, latency_ms=(time.perf_counter() - started) * 1000
        )

    # OPT-01: điểm đáp án bài tối ưu 2 biến phải nằm trong miền ràng buộc.
    # Chạy trước parse_answer_candidates vì đáp án dạng "(x, y)" có thể không
    # được parser số đơn lẻ nhận ra.
    opt_results: list[ConstraintResult] = []
    try:
        from .optimize import check_linear_constraints_from_text

        opt_results = check_linear_constraints_from_text(question, extracted_answer or "")
    except Exception:  # noqa: BLE001
        opt_results = []
    if any(item.status is Status.FAIL for item in opt_results):
        return make_report(opt_results, latency_ms=(time.perf_counter() - started) * 1000)

    candidates = parse_answer_candidates(extracted_answer or "")
    if not candidates:
        # Fallback: thử parse là tập/khoảng (interval) dùng intervals.parse_set.
        # Điều này giúp x ∈ (1; 2), x ∈ [1; 2] không bị UNKNOWN oan.
        try:
            from .intervals import parse_set as _parse_set

            parsed_set = _parse_set(extracted_answer or "")
            if parsed_set is not None:
                candidates = [parsed_set]
        except Exception:  # noqa: BLE001 - intervals lỗi thì giữ nguyên hành vi cũ
            pass

    if not candidates:
        # Nếu OPT-01 đã PASS thì vẫn trả kết quả đó.
        if opt_results:
            return make_report(opt_results, latency_ms=(time.perf_counter() - started) * 1000)
        return make_report(
            [unknown_result("ANS-00", "Không trích xuất được đáp án cuối cùng.")],
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    # Chỉ kiểm tra đáp án cuối cùng (ứng viên cuối), tránh quét biến phụ.
    value = candidates[-1]
    results: list[ConstraintResult] = [check_complex_value(context, value)]
    domain_result = check_domain_value(context, value)
    if domain_result is not None:
        results.append(domain_result)

    # DOM-10: vận tốc ca nô phải lớn hơn vận tốc dòng nước.
    if context.asks_boat_speed and context.water_speed is not None:
        number = to_float(value)
        if number is not None and number <= context.water_speed + 1e-9:
            results.append(
                fail_result(
                    "DOM-10",
                    "Vận tốc ca nô phải lớn hơn vận tốc dòng nước.",
                    offending_value={
                        "boat_speed": number,
                        "water_speed": context.water_speed,
                    },
                )
            )

    results.extend(opt_results)
    return make_report(results, latency_ms=(time.perf_counter() - started) * 1000)


def overall_status(results: list[ConstraintResult]) -> Status:
    statuses = {result.status for result in results}
    if Status.FAIL in statuses:
        return Status.FAIL
    if Status.PASS in statuses:
        return Status.PASS
    return Status.UNKNOWN
