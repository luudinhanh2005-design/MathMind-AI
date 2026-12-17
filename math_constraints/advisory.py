"""Làn B — kiểm tra tư vấn (advisory), KHÔNG bao giờ trả ``FAIL``.

Các điều kiện như bất đẳng thức cổ điển, đơn điệu/cực trị, KKT... là điều
kiện *chứng minh*, không phải điều kiện để một đáp án số bị coi là sai. Vì vậy
module này chỉ trả:

- ``PASS`` khi phát hiện khớp với điều kiện;
- ``UNKNOWN`` khi thiếu dữ kiện **hoặc** khi phát hiện dấu hiệu bất thường
  (message bắt đầu bằng ``"Cảnh báo:"``).

Nhờ đó ``certain``/verifier không bao giờ bị đổi bởi làn B. Bật/tắt bằng
``MATH_CONSTRAINTS_ADVISORY=1`` khi muốn pipeline ghi log.
"""

from __future__ import annotations

import math
import os
import re
import time
from typing import Iterable, Sequence

from .context import normalize_text
from .parser import parse_answer_candidates, to_float
from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    make_report,
    unknown_result,
)

_TOL = 1e-6
ADVISORY_ENABLED = os.environ.get("MATH_CONSTRAINTS_ADVISORY", "0") == "1"


def _num(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _warn(rule_id: str, message: str, offending_value=None) -> ConstraintResult:
    return ConstraintResult(
        rule_id=rule_id,
        status=Status.UNKNOWN,
        message=f"Cảnh báo: {message}",
        offending_value=offending_value,
        source="advisory",
    )


def _ok(rule_id: str, message: str) -> ConstraintResult:
    return ConstraintResult(
        rule_id=rule_id,
        status=Status.PASS,
        message=message,
        source="advisory",
    )


def _sum_of_two_symbols(text: str) -> bool:
    """Có biểu thức dạng ``a + b`` với hai ký hiệu khác nhau?"""

    for match in re.finditer(r"\b([a-z])\s*\+\s*([a-z])\b", text):
        if match.group(1) != match.group(2):
            return True
    return False


# ---------------------------------------------------------------------------
# INEQ-01..04
# ---------------------------------------------------------------------------


def check_square_minimum(answer: float) -> ConstraintResult:
    """INEQ-01: bình phương luôn không âm."""

    value = _num(answer)
    if value is None:
        return unknown_result("INEQ-01", "Không đọc được giá trị nhỏ nhất.")
    if value < -_TOL:
        return _warn(
            "INEQ-01",
            "bình phương không thể nhận giá trị nhỏ nhất âm.",
            offending_value=value,
        )
    return _ok("INEQ-01", "Giá trị nhỏ nhất của bình phương không âm.")


def check_absolute_minimum(answer: float) -> ConstraintResult:
    """INEQ-04: giá trị tuyệt đối luôn không âm."""

    value = _num(answer)
    if value is None:
        return unknown_result("INEQ-04", "Không đọc được giá trị nhỏ nhất.")
    if value < -_TOL:
        return _warn(
            "INEQ-04",
            "giá trị tuyệt đối không thể nhận giá trị nhỏ nhất âm.",
            offending_value=value,
        )
    return _ok("INEQ-04", "Giá trị nhỏ nhất của trị tuyệt đối không âm.")


def check_am_gm_bound(
    values: Iterable[float], claimed_min: float
) -> ConstraintResult:
    """INEQ-02: với số không âm, ``Σx ≥ n·(Πx)^(1/n)`` (AM-GM)."""

    numbers = [_num(value) for value in values]
    claimed = _num(claimed_min)
    if not numbers or claimed is None or any(
        value is None or value < 0 for value in numbers
    ):
        return unknown_result("INEQ-02", "Cần các số không âm và giá trị cần kiểm tra.")
    product = 1.0
    for value in numbers:  # type: ignore[union-attr]
        product *= value
    bound = len(numbers) * (product ** (1.0 / len(numbers)))
    if claimed < bound - _TOL * max(1.0, abs(bound)):
        return _warn(
            "INEQ-02",
            f"giá trị nhỏ nhất {claimed:g} nhỏ hơn cận AM-GM {bound:g}.",
            offending_value={"claimed": claimed, "bound": bound},
        )
    return _ok("INEQ-02", "Giá trị nhỏ nhất không thấp hơn cận AM-GM.")


def check_cauchy_schwarz(
    left: Sequence[float], right: Sequence[float]
) -> ConstraintResult:
    """INEQ-03: ``(a·b)² ≤ |a|²·|b|²`` (Cauchy–Schwarz)."""

    if len(left) != len(right) or not left:
        return unknown_result("INEQ-03", "Hai vectơ phải cùng số chiều khác rỗng.")
    values_left = [_num(value) for value in left]
    values_right = [_num(value) for value in right]
    if any(value is None for value in values_left + values_right):
        return unknown_result("INEQ-03", "Không đọc được thành phần vectơ.")
    dot = sum(a * b for a, b in zip(values_left, values_right))  # type: ignore[operator]
    norm_left = sum(a * a for a in values_left)  # type: ignore[operator]
    norm_right = sum(b * b for b in values_right)  # type: ignore[operator]
    if dot * dot > norm_left * norm_right + _TOL * max(1.0, norm_left * norm_right):
        return _warn(
            "INEQ-03",
            "bất đẳng thức Cauchy–Schwarz bị vi phạm.",
            offending_value={"dot²": dot * dot, "norms": norm_left * norm_right},
        )
    return _ok("INEQ-03", "Bất đẳng thức Cauchy–Schwarz thỏa.")


# ---------------------------------------------------------------------------
# CALC-01..04
# ---------------------------------------------------------------------------


def check_monotonic_claim(
    derivative_values: Iterable[float], claim: str
) -> ConstraintResult:
    """CALC-01: dấu ``f'`` trên khoảng quyết định đơn điệu."""

    values = [_num(value) for value in derivative_values]
    if not values or any(value is None for value in values):
        return unknown_result("CALC-01", "Không đọc được giá trị đạo hàm trên khoảng.")
    key = str(claim or "").strip().lower()
    if key in {"increasing", "dong_bien", "dong bien", "đồng biến"}:
        if any(value < -_TOL for value in values):  # type: ignore[operator]
            return _warn("CALC-01", "f' có giá trị âm nên hàm không đồng biến.")
        return _ok("CALC-01", "f' không âm trên khoảng: hàm đồng biến.")
    if key in {"decreasing", "nghich_bien", "nghich bien", "nghịch biến"}:
        if any(value > _TOL for value in values):  # type: ignore[operator]
            return _warn("CALC-01", "f' có giá trị dương nên hàm không nghịch biến.")
        return _ok("CALC-01", "f' không dương trên khoảng: hàm nghịch biến.")
    return unknown_result("CALC-01", "Chưa xác định được kết luận đơn điệu.")


def check_extremum_condition(
    f_prime: float,
    f_double_prime: float | None = None,
) -> ConstraintResult:
    """CALC-02: điểm cực trị khả vi phải có ``f'(x0) = 0``."""

    first = _num(f_prime)
    if first is None:
        return unknown_result("CALC-02", "Không đọc được f'(x0).")
    if abs(first) > 1e-5:
        return _warn(
            "CALC-02",
            "tại điểm cực trị khả vi phải có f'(x0) = 0.",
            offending_value={"f'": first},
        )
    second = _num(f_double_prime) if f_double_prime is not None else None
    if second is not None and abs(second) <= 1e-5:
        return _warn(
            "CALC-02",
            "f''(x0) = 0 nên chưa kết luận được cực trị (cần xét dấu f').",
            offending_value={"f''": second},
        )
    kind = ""
    if second is not None:
        kind = " cực tiểu" if second > 0 else " cực đại"
    return _ok("CALC-02", f"Điều kiện cực trị{kind} thỏa.")


def check_continuity_at_point(denominator_value: float | None) -> ConstraintResult:
    """CALC-03: hàm phân thức liên tục tại điểm khi mẫu khác 0."""

    value = _num(denominator_value)
    if value is None:
        return unknown_result("CALC-03", "Không đọc được giá trị mẫu tại điểm.")
    if abs(value) <= 1e-12:
        return _warn(
            "CALC-03",
            "mẫu bằng 0 tại điểm đang xét nên hàm không xác định/không liên tục.",
            offending_value=value,
        )
    return _ok("CALC-03", "Mẫu khác 0: hàm xác định tại điểm.")


def check_geometric_series_convergence(q: float) -> ConstraintResult:
    """CALC-04: cấp số nhân lùi vô hạn hội tụ khi ``|q| < 1``."""

    ratio = _num(q)
    if ratio is None:
        return unknown_result("CALC-04", "Không đọc được công bội q.")
    if abs(ratio) >= 1 - 1e-12:
        return _warn(
            "CALC-04",
            "|q| ≥ 1 nên tổng cấp số nhân vô hạn không hội tụ.",
            offending_value=ratio,
        )
    return _ok("CALC-04", "|q| < 1: cấp số nhân lùi vô hạn hội tụ.")


# ---------------------------------------------------------------------------
# OPT-02..04
# ---------------------------------------------------------------------------


def check_box_constraint(
    value: float, low: float | None = None, high: float | None = None
) -> ConstraintResult:
    """OPT-02: nghiệm phải nằm trong hộp ``[low, high]``."""

    number = _num(value)
    if number is None:
        return unknown_result("OPT-02", "Không đọc được giá trị nghiệm.")
    if low is not None and number < float(low) - _TOL:
        return _warn("OPT-02", f"nghiệm nhỏ hơn cận dưới {low}.", offending_value=number)
    if high is not None and number > float(high) + _TOL:
        return _warn("OPT-02", f"nghiệm lớn hơn cận trên {high}.", offending_value=number)
    return _ok("OPT-02", "Nghiệm nằm trong miền ràng buộc.")


def check_integer_solution(value: float) -> ConstraintResult:
    """OPT-03: nghiệm nguyên."""

    number = _num(value)
    if number is None:
        return unknown_result("OPT-03", "Không đọc được giá trị nghiệm.")
    if abs(number - round(number)) > 1e-9:
        return _warn("OPT-03", "nghiệm không nguyên.", offending_value=number)
    return _ok("OPT-03", "Nghiệm là số nguyên.")


def check_binary_solution(value: float) -> ConstraintResult:
    """OPT-03: nghiệm nhị phân ``0/1``."""

    number = _num(value)
    if number is None:
        return unknown_result("OPT-03", "Không đọc được giá trị nghiệm.")
    if not (
        abs(number) <= 1e-9 or abs(number - 1) <= 1e-9
    ):
        return _warn("OPT-03", "nghiệm không thuộc {0; 1}.", offending_value=number)
    return _ok("OPT-03", "Nghiệm nhị phân hợp lệ.")


def check_kkt_stationarity(
    gradient: Sequence[float],
    constraint_gradients: Sequence[Sequence[float]],
    multipliers: Sequence[float],
    constraint_values: Sequence[float] | None = None,
    *,
    tol: float = 1e-5,
) -> ConstraintResult:
    """OPT-04: điều kiện KKT (stationarity + bù chặt) cho bài toán tối ưu."""

    grad = [_num(value) for value in gradient]
    if not grad or any(value is None for value in grad):
        return unknown_result("OPT-04", "Không đọc được gradient hàm mục tiêu.")
    lambdas = [_num(value) for value in multipliers]
    if len(lambdas) != len(constraint_gradients) or any(
        value is None for value in lambdas
    ):
        return unknown_result("OPT-04", "Số nhân tử không khớp số ràng buộc.")
    if any(value < -tol for value in lambdas):  # type: ignore[operator]
        return _warn("OPT-04", "nhân tử KKT âm.", offending_value=lambdas)

    combined = [0.0] * len(grad)
    for multiplier, constraint_gradient in zip(lambdas, constraint_gradients):
        values = [_num(value) for value in constraint_gradient]
        if len(values) != len(grad) or any(value is None for value in values):
            return unknown_result("OPT-04", "Gradient ràng buộc không khớp chiều.")
        for index, value in enumerate(values):
            combined[index] += multiplier * value  # type: ignore[operator]
    for target, actual in zip(grad, combined):
        if abs(target - actual) > tol:  # type: ignore[operator]
            return _warn(
                "OPT-04",
                "điều kiện stationarity của KKT không thỏa.",
                offending_value={"gradient": grad, "weighted": combined},
            )

    if constraint_values is not None:
        g_values = [_num(value) for value in constraint_values]
        if any(value is None for value in g_values):
            return unknown_result("OPT-04", "Không đọc được giá trị ràng buộc.")
        for multiplier, value in zip(lambdas, g_values):
            if abs(multiplier * value) > tol:  # type: ignore[operator]
                return _warn(
                    "OPT-04",
                    "điều kiện bù chặt (complementary slackness) không thỏa.",
                    offending_value={"lambda": multiplier, "g": value},
                )
    return _ok("OPT-04", "Điều kiện KKT thỏa.")


# ---------------------------------------------------------------------------
# Dispatcher cho làn B
# ---------------------------------------------------------------------------


def check_advisory(
    question: str,
    answer: str,
    steps: str = "",
) -> ConstraintReport:
    """Chạy các rule tư vấn phù hợp với nội dung đề/đáp án.

    Chỉ trả ``PASS`` hoặc ``UNKNOWN`` (message ``"Cảnh báo: ..."`` khi có dấu
    hiệu bất thường). Không bao giờ ảnh hưởng tới ``certain``.
    """

    started = time.perf_counter()
    text = normalize_text(question)
    results: list[ConstraintResult] = []

    candidates = parse_answer_candidates(answer or "")
    value = to_float(candidates[-1]) if candidates else None

    if value is not None:
        if "gia tri nho nhat" in text and (
            "binh phuong" in text or "^2" in text or "²" in question
        ):
            results.append(check_square_minimum(value))
        if "gia tri nho nhat" in text and (
            "tri tuyet doi" in text or "|" in question
        ):
            results.append(check_absolute_minimum(value))

        # INEQ-02: hai số dương có tích cho trước → a + b ≥ 2·√(ab).
        if (
            "gia tri nho nhat" in text
            and ("hai so duong" in text or "cac so duong" in text)
            and "tich" in text
            and _sum_of_two_symbols(text)
        ):
            match = re.search(
                r"tich\s*(?:cua\s*(?:hai\s*so\s*)?(?:do\s*)?)?(?:bang|la|=)\s*"
                r"(-?\d+(?:[.,]\d+)?)",
                text,
            )
            if match:
                product = _num(match.group(1).replace(",", "."))
                if product is not None and product > 0:
                    root = math.sqrt(product)
                    results.append(check_am_gm_bound([root, root], value))

    if "cap so nhan" in text and "vo han" in text:
        match = re.search(r"q\s*(?:=|bang)\s*(-?\d+(?:[.,]\d+)?)", text)
        if match:
            ratio = _num(match.group(1).replace(",", "."))
            if ratio is not None:
                results.append(check_geometric_series_convergence(ratio))

    if not results:
        results.append(
            unknown_result(
                "ADV-00",
                "Không có rule tư vấn phù hợp (chỉ là làn B, không chặn đáp án).",
                source="advisory",
            )
        )

    return make_report(results, latency_ms=(time.perf_counter() - started) * 1000)
