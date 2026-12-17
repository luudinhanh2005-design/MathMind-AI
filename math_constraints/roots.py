"""Kiểm tra nghiệm ngoại lai và điều kiện xác định cho từng nghiệm.

Nhóm rule: DOM-01..DOM-04 (mẫu/căn/log/tan-cot) và EXO-01..EXO-03
(thế nghiệm, số phức, khoảng cho trước).

Nguyên tắc: chỉ kết luận ``FAIL`` khi tính toán chắc chắn; còn lại ``UNKNOWN``.
"""

from __future__ import annotations

import time

import sympy as sp

from .context import QuestionContext, extract_context
from .parser import (
    TimeBudget,
    extract_equations,
    extract_variable,
    parse_root,
    safe_simplify,
    to_float,
)
from .precision import is_approximate_root, root_tolerance
from .status import (
    ConstraintResult,
    Status,
    fail_result,
    pass_result,
    unknown_result,
)

_TOL = 1e-9
_EQ_TOL = 1e-7


def _merge_result(
    bucket: dict[str, ConstraintResult],
    result: ConstraintResult | None,
) -> None:
    if result is None:
        return
    existing = bucket.get(result.rule_id)
    if existing is None or (
        existing.status is not Status.FAIL and result.status is Status.FAIL
    ):
        bucket[result.rule_id] = result


def _denominator_results(
    expr: sp.Expr,
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    results: list[ConstraintResult] = []
    try:
        denominator = sp.denom(sp.together(expr))
    except Exception:  # noqa: BLE001
        return results
    if denominator == 1 or not denominator.has(var):
        return results
    try:
        value = denominator.subs(var, root)
    except Exception:  # noqa: BLE001
        return [unknown_result("DOM-01", f"Không thay được {label} vào mẫu thức.")]
    number = to_float(value)
    if number is None:
        results.append(
            unknown_result("DOM-01", f"Không xác định được mẫu thức tại {label}.")
        )
    elif abs(number) <= _TOL:
        results.append(
            fail_result(
                "DOM-01",
                f"Giá trị {label} làm mẫu thức bằng 0 (không xác định).",
                offending_value=label,
            )
        )
    else:
        results.append(pass_result("DOM-01", f"Mẫu thức khác 0 tại {label}."))
    return results


def _radical_results(
    expr: sp.Expr,
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    results: list[ConstraintResult] = []
    radians = [
        atom
        for atom in expr.atoms(sp.Pow)
        if atom.exp in (sp.Rational(1, 2),) or (
            getattr(atom.exp, "q", None) == 2
        )
    ]
    for atom in radians:
        argument = atom.base
        if not argument.has(var):
            continue
        try:
            value = argument.subs(var, root)
        except Exception:  # noqa: BLE001
            results.append(
                unknown_result("DOM-02", f"Không thay được {label} vào biểu thức căn.")
            )
            continue
        number = to_float(value)
        if number is None:
            results.append(
                unknown_result("DOM-02", f"Không xác định được căn thức tại {label}.")
            )
        elif number < -_TOL:
            results.append(
                fail_result(
                    "DOM-02",
                    f"Giá trị {label} làm biểu thức dưới dấu căn bậc chẵn bị âm.",
                    offending_value=label,
                )
            )
        else:
            results.append(pass_result("DOM-02", f"Căn thức xác định tại {label}."))
    return results


def _power_results(
    expr: sp.Expr,
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    """DOM-08: miền xác định của lũy thừa mũ không nguyên / mũ nguyên âm."""

    results: list[ConstraintResult] = []
    for atom in expr.atoms(sp.Pow):
        exponent = atom.exp
        base = atom.base
        if not base.has(var):
            continue
        # Chỉ xử lý số mũ hữu tỷ xác định chắc chắn; số mũ thực (float/pi…)
        # để UNKNOWN ngầm (bỏ qua) nhằm tránh chấm oan.
        if not isinstance(exponent, sp.Rational):
            continue
        negative = exponent.is_negative
        if exponent.is_Integer:
            if not negative:
                continue
            requirement = "nonzero"
        else:
            if exponent.q % 2 == 0:
                # Căn bậc chẵn đã do DOM-02 xử lý.
                continue
            # Mẫu lẻ: cơ số âm vẫn xác định; chỉ cần cơ số >= 0 khi mũ dương
            # và cơ số khác 0 khi mũ âm.
            requirement = "nonzero" if negative else "nonnegative"
        try:
            value = base.subs(var, root)
        except Exception:  # noqa: BLE001
            results.append(
                unknown_result("DOM-08", f"Không thay được {label} vào cơ số lũy thừa.")
            )
            continue
        number = to_float(value)
        if number is None:
            results.append(
                unknown_result("DOM-08", f"Không xác định được cơ số lũy thừa tại {label}.")
            )
        elif requirement == "nonzero" and abs(number) <= _TOL:
            results.append(
                fail_result(
                    "DOM-08",
                    f"Giá trị {label} làm cơ số lũy thừa mũ âm bằng 0.",
                    offending_value=label,
                )
            )
        elif requirement == "nonnegative" and number < -_TOL:
            results.append(
                fail_result(
                    "DOM-08",
                    f"Giá trị {label} làm cơ số lũy thừa mũ không nguyên bị âm.",
                    offending_value=label,
                )
            )
        else:
            results.append(pass_result("DOM-08", f"Lũy thừa xác định tại {label}."))
    return results


def _log_results(
    expr: sp.Expr,
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    results: list[ConstraintResult] = []
    for atom in expr.atoms(sp.log):
        args = atom.args
        argument = args[0]
        if not argument.has(var):
            continue
        try:
            value = argument.subs(var, root)
        except Exception:  # noqa: BLE001
            results.append(
                unknown_result("DOM-03", f"Không thay được {label} vào logarit.")
            )
            continue
        number = to_float(value)
        if number is None:
            results.append(
                unknown_result("DOM-03", f"Không xác định được logarit tại {label}.")
            )
            continue
        if number <= _TOL:
            results.append(
                fail_result(
                    "DOM-03",
                    f"Giá trị {label} làm biểu thức logarit không dương.",
                    offending_value=label,
                )
            )
            continue
        if len(args) >= 2:
            base = args[1]
            base_number = to_float(base.subs(var, root)) if base.has(var) else to_float(base)
            if base_number is None:
                results.append(
                    unknown_result("DOM-03", f"Không xác định được cơ số logarit tại {label}.")
                )
            elif base_number <= _TOL or abs(base_number - 1) <= _TOL:
                results.append(
                    fail_result(
                        "DOM-03",
                        "Cơ số logarit phải dương và khác 1.",
                        offending_value=base_number,
                    )
                )
            else:
                results.append(pass_result("DOM-03", "Logarit xác định."))
        else:
            results.append(pass_result("DOM-03", f"Logarit xác định tại {label}."))
    return results


def _trig_results(
    expr: sp.Expr,
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    results: list[ConstraintResult] = []
    for atom in expr.atoms(sp.tan):
        angle = atom.args[0]
        if not angle.has(var):
            continue
        cosine = sp.cos(angle.subs(var, root))
        number = to_float(cosine)
        if number is None:
            results.append(
                unknown_result("DOM-04", f"Không xác định được tan tại {label}.")
            )
        elif abs(number) <= _TOL:
            results.append(
                fail_result(
                    "DOM-04",
                    f"Giá trị {label} làm tan không xác định.",
                    offending_value=label,
                )
            )
        else:
            results.append(pass_result("DOM-04", f"tan xác định tại {label}."))
    for atom in expr.atoms(sp.cot):
        angle = atom.args[0]
        if not angle.has(var):
            continue
        sine = sp.sin(angle.subs(var, root))
        number = to_float(sine)
        if number is None:
            results.append(
                unknown_result("DOM-04", f"Không xác định được cot tại {label}.")
            )
        elif abs(number) <= _TOL:
            results.append(
                fail_result(
                    "DOM-04",
                    f"Giá trị {label} làm cot không xác định.",
                    offending_value=label,
                )
            )
        else:
            results.append(pass_result("DOM-04", f"cot xác định tại {label}."))
    return results


def _exo01_result(
    equations: list[tuple[sp.Expr, sp.Expr]],
    var: sp.Symbol,
    root: sp.Expr,
    label: str,
    budget: TimeBudget,
) -> ConstraintResult:
    if not equations:
        return unknown_result("EXO-01", "Không trích được phương trình gốc để thế nghiệm.")
    statuses: list[str] = []
    for left, right in equations:
        try:
            difference = left - right
            if not difference.has(var):
                continue
            substituted = difference.subs(var, root)
        except Exception:  # noqa: BLE001
            statuses.append("UNKNOWN")
            continue

        # Đường nhanh: thay nghiệm số vào rồi lượng giá bằng số. Nếu ra một
        # số thực khác 0 rõ ràng thì chắc chắn không thỏa — tránh gọi
        # ``simplify`` (có thể tốn hàng chục ms với log/căn).
        if not substituted.free_symbols:
            try:
                numeric_value = complex(sp.N(substituted, 15))
                if (
                    abs(numeric_value.imag) <= 1e-12
                    and abs(numeric_value.real) > _EQ_TOL
                ):
                    statuses.append("FAIL")
                    continue
            except Exception:  # noqa: BLE001 - oo/nan/zoo không lượng giá được
                pass

        try:
            simplified = safe_simplify(substituted, budget)
        except Exception:  # noqa: BLE001
            statuses.append("UNKNOWN")
            continue
        if simplified == 0:
            statuses.append("PASS")
            continue
        number = to_float(simplified)
        if number is not None:
            statuses.append("PASS" if abs(number) <= _EQ_TOL else "FAIL")
            continue
        # Trường hợp hiệu không đánh giá được trên số thực (thường do căn):
        # so bình phương để phát hiện chắc chắn sai, rồi kiểm tra dấu.
        try:
            left_value = left.subs(var, root)
            right_value = right.subs(var, root)
            squared_difference = safe_simplify(
                left_value**2 - right_value**2, budget
            )
            squared_number = to_float(squared_difference)
        except Exception:  # noqa: BLE001
            statuses.append("UNKNOWN")
            continue
        if squared_number is None:
            statuses.append("UNKNOWN")
            continue
        if abs(squared_number) > _EQ_TOL:
            statuses.append("FAIL")
            continue
        left_number = to_float(left_value)
        right_number = to_float(right_value)
        if left_number is None or right_number is None:
            statuses.append("UNKNOWN")
        elif left_number * right_number < -_TOL:
            # Bình phương bằng nhau nhưng hai vế trái dấu → nghiệm ngoại lai.
            statuses.append("FAIL")
        else:
            statuses.append("PASS")
    if not statuses:
        return unknown_result("EXO-01", "Không có phương trình chứa ẩn để kiểm tra.")
    if "FAIL" in statuses:
        return fail_result(
            "EXO-01",
            f"Nghiệm {label} không thỏa mãn phương trình ban đầu (nghiệm ngoại lai).",
            offending_value=label,
        )
    if "UNKNOWN" in statuses:
        return unknown_result("EXO-01", f"Chưa xác định được nghiệm {label} có thỏa mãn hay không.")
    return pass_result("EXO-01", f"Nghiệm {label} thỏa mãn phương trình gốc.")


def _exo03_results(
    bounds,
    var_name: str,
    root: sp.Expr,
    label: str,
) -> list[ConstraintResult]:
    applicable = [bound for bound in bounds if bound.var == var_name]
    if not applicable:
        return []
    number = to_float(root)
    if number is None:
        return [unknown_result("EXO-03", f"Không so sánh được {label} với khoảng cho trước.")]
    results: list[ConstraintResult] = []
    for bound in applicable:
        if bound.contains(number):
            results.append(pass_result("EXO-03", f"Nghiệm {label} nằm trong khoảng cho trước."))
        else:
            results.append(
                fail_result(
                    "EXO-03",
                    f"Nghiệm {label} nằm ngoài khoảng điều kiện đề bài.",
                    offending_value=label,
                )
            )
    return results



def _looks_like_system_or_inequality(question: str) -> bool:
    text = (question or "").lower()
    if any(
        token in text
        for token in (
            "hệ phương trình",
            "he phuong trinh",
            "hệ bất phương trình",
            "he bat phuong trinh",
            "bất phương trình",
            "bat phuong trinh",
        )
    ):
        return True
    # Hệ có nhiều phương trình (dấu = xuất hiện >= 2 lần như hệ 2 ẩn).
    if text.count("=") >= 2 and any(
        token in text for token in ("hệ", "he ", "system", "và", "va ")
    ):
        return True
    # Bất phương trình là bài toán chính (có dấu bất đẳng thức nhưng không có
    # phương trình = để giải nghiệm).
    has_ineq = any(token in text for token in ("<=", ">=", "<", ">", "≤", "≥"))
    has_eq = "=" in text
    if has_ineq and not has_eq:
        return True
    return False


def check_roots(question: str, roots: list) -> list[ConstraintResult]:
    """Kiểm tra từng nghiệm với điều kiện xác định và phương trình gốc."""

    context: QuestionContext = extract_context(question)
    if context.skip_value_check:
        return [
            unknown_result(
                "CTX-00",
                "Câu hỏi dạng tham số/biện luận: bỏ qua kiểm tra nghiệm đơn lẻ.",
            )
        ]

    if _looks_like_system_or_inequality(question):
        return [
            unknown_result(
                "SYS-00",
                "Hệ/bất phương trình: bỏ qua kiểm tra nghiệm ngoại lai tự động (chưa hỗ trợ chắc chắn).",
            )
        ]

    equations = extract_equations(question)
    expressions = [left - right for left, right in equations]
    var = extract_variable(expressions)
    budget = TimeBudget(15.0)

    results: list[ConstraintResult] = []

    # ALG-03: sin x = m / cos x = m với |m| > 1 chắc chắn vô nghiệm.
    try:
        from .algebra_rules import check_sin_cos_value_from_text

        value_check = check_sin_cos_value_from_text(question)
        if value_check is not None:
            results.append(value_check)
    except Exception:  # noqa: BLE001
        pass

    for raw_root in roots or []:
        root = parse_root(raw_root)
        if root is None:
            results.append(unknown_result("ROOT-00", f"Không parse được nghiệm {raw_root!r}."))
            continue
        label = sp.sstr(root)

        # EXO-02: nghiệm phức trên bài số thực.
        if root.has(sp.I) and not context.mentions_complex:
            results.append(
                fail_result(
                    "EXO-02",
                    "Bài toán trên tập số thực nhưng trả về nghiệm phức.",
                    offending_value=label,
                )
            )
            continue
        if var is None:
            results.append(
                unknown_result("VAR-00", "Không xác định được ẩn chính của phương trình.")
            )
            continue

        bucket: dict[str, ConstraintResult] = {}
        for expression in expressions:
            for result in _denominator_results(expression, var, root, label):
                _merge_result(bucket, result)
            for result in _radical_results(expression, var, root, label):
                _merge_result(bucket, result)
            for result in _power_results(expression, var, root, label):
                _merge_result(bucket, result)
            for result in _log_results(expression, var, root, label):
                _merge_result(bucket, result)
            for result in _trig_results(expression, var, root, label):
                _merge_result(bucket, result)

        # Chỉ thay nghiệm vào phương trình gốc khi chưa có vi phạm miền xác
        # định: một FAIL miền đã đủ kết luận, bỏ qua bước ``simplify`` nặng.
        if not any(item.status is Status.FAIL for item in bucket.values()):
            _merge_result(bucket, _exo01_result(equations, var, root, label, budget))

        for result in _exo03_results(context.bounds, var.name, root, label):
            _merge_result(bucket, result)

        # Nghiệm làm tròn (ví dụ 1.4142 thay cho √2): không bao giờ kết luận
        # sai, chỉ hạ xuống UNKNOWN để tránh chấm oan.
        if is_approximate_root(raw_root):
            for rule_id, item in list(bucket.items()):
                if item.status is Status.FAIL:
                    bucket[rule_id] = unknown_result(
                        item.rule_id,
                        f"{item.message} (nghiệm là số làm tròn nên không kết luận sai.)",
                    )

        results.extend(bucket.values())

    # P2 (mặc định tắt): ALG-01 cho phương trình bậc hai khi có đúng 2 nghiệm thực.
    try:
        from . import is_p2_enabled

        if is_p2_enabled():
            real_roots = []
            tolerances = []
            for raw in roots or []:
                parsed_root = parse_root(raw)
                if parsed_root is None or parsed_root.has(sp.I):
                    continue
                number = to_float(parsed_root)
                if number is not None:
                    real_roots.append(number)
                    tolerances.append(root_tolerance(raw))
            if len(real_roots) == 2:
                from .algebra_rules import check_quadratic_from_expressions

                existing = {(item.rule_id, item.status, item.message) for item in results}
                for item in check_quadratic_from_expressions(
                    expressions, var, real_roots, tolerances
                ):
                    key = (item.rule_id, item.status, item.message)
                    if key not in existing:
                        results.append(item)
                        existing.add(key)
    except Exception:  # noqa: BLE001
        pass

    return results


def check_roots_report(question: str, roots: list):
    """Phiên bản trả ``ConstraintReport`` để tiện tích hợp pipeline."""

    from .status import make_report

    started = time.perf_counter()
    results = check_roots(question, roots)
    return make_report(results, latency_ms=(time.perf_counter() - started) * 1000)
