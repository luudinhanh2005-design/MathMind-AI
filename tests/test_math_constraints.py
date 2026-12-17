"""Khung kiểm thử cho package ``math_constraints``.

Mỗi rule cốt lõi có tối thiểu ba trạng thái PASS / FAIL / UNKNOWN, dùng câu
tiếng Việt tự nhiên. Bộ test này là "khung" để bổ sung dần khi thêm rule mới.
"""

from __future__ import annotations

import pytest

import math_constraints as mc
from math_constraints.context import QuantityType, extract_context
from math_constraints.parser import (
    extract_boxed_answers,
    extract_equations,
    parse_answer_candidates,
    parse_expression,
)
from math_constraints.status import (
    ConstraintReport,
    Status,
    fail_result,
    make_report,
    merge_reports,
    pass_result,
    unknown_result,
)


def _statuses(results):
    return {(result.rule_id, result.status) for result in results}


# ---------------------------------------------------------------------------
# status.py
# ---------------------------------------------------------------------------


def test_report_overall_fail_wins():
    report = make_report(
        [pass_result("T-01"), fail_result("T-02", "lỗi"), unknown_result("T-03")]
    )
    assert report.overall_status is Status.FAIL
    assert not report.is_valid
    assert report.get_failure_reasons() == ["[T-02] lỗi"]


def test_report_overall_pass_and_unknown():
    assert make_report([pass_result("T-01")]).overall_status is Status.PASS
    assert make_report([unknown_result("T-01")]).overall_status is Status.UNKNOWN
    assert make_report([]).overall_status is Status.UNKNOWN


def test_merge_reports_sums_latency():
    merged = merge_reports(
        [make_report([pass_result("T-01")], latency_ms=1.5), make_report([], latency_ms=2.0)]
    )
    assert merged.latency_ms == pytest.approx(3.5)
    assert merged.overall_status is Status.PASS


# ---------------------------------------------------------------------------
# context.py
# ---------------------------------------------------------------------------


def test_context_detects_positive_length():
    context = extract_context("Một hình chữ nhật có chiều dài 5 cm, tính diện tích.")
    assert context.quantity is QuantityType.POSITIVE_LENGTH


def test_context_coordinates_override_to_real():
    context = extract_context("Cho điểm M có tọa độ (x; y), tính hoành độ của M.")
    assert context.quantity is QuantityType.REAL_NUMBER


def test_context_parameter_question_skips_value_check():
    context = extract_context("Tìm m để phương trình có hai nghiệm phân biệt.")
    assert context.asks_parameter is True
    assert context.skip_value_check is True


def test_context_extracts_bounds():
    context = extract_context("Cho x > 2 và x < 5, tìm nghiệm.")
    assert any(bound.low == 2 for bound in context.bounds)
    assert any(bound.high == 5 for bound in context.bounds)


def test_context_unknown_quantity():
    context = extract_context("Rút gọn biểu thức P.")
    assert context.quantity is QuantityType.UNKNOWN


def test_context_line_angle_is_not_triangle_angle():
    context = extract_context("Tính góc giữa hai đường thẳng d và d'.")
    assert context.quantity is not QuantityType.TRIANGLE_ANGLE


# ---------------------------------------------------------------------------
# parser.py
# ---------------------------------------------------------------------------


def test_parse_expression_latex():
    expr = parse_expression(r"\frac{1}{2}x^2 - 3x + 2")
    assert expr is not None
    assert str(expr) != ""


def test_extract_boxed_answers_nested_braces():
    assert extract_boxed_answers(r"Vậy \boxed{\frac{3}{2}}") == [r"\frac{3}{2}"]


def test_parse_answer_candidates_prefers_boxed():
    candidates = parse_answer_candidates(r"Ta có \boxed{-3}")
    assert candidates
    assert float(candidates[-1]) == -3.0


def test_extract_equations_ignores_inequalities():
    equations = extract_equations("x > 2 và x^2 - 3x + 2 = 0")
    assert len(equations) == 1
    left, right = equations[0]
    assert right == 0
    assert "x" in {symbol.name for symbol in left.free_symbols}


# ---------------------------------------------------------------------------
# domain.py — DOM-05..07, EXO-02
# ---------------------------------------------------------------------------


def test_domain_rejects_negative_length():
    report = mc.check_answer("Tính diện tích hình vuông cạnh 5 cm.", "-3")
    assert report.overall_status is Status.FAIL
    assert "DOM-06" in {item.rule_id for item in report.results}


def test_domain_rejects_probability_out_of_range():
    report = mc.check_answer("Tính xác suất để chọn được bi đỏ.", "1.5")
    assert report.overall_status is Status.FAIL
    assert "DOM-05" in {item.rule_id for item in report.results}


def test_domain_rejects_trig_ratio_out_of_range():
    report = mc.check_answer(r"Tính \sin A khi biết tam giác ABC.", "1.5")
    assert report.overall_status is Status.FAIL
    assert "DOM-07" in {item.rule_id for item in report.results}


def test_domain_skips_parameter_question():
    report = mc.check_answer("Tìm m để phương trình có nghiệm.", "-5")
    assert report.overall_status is Status.UNKNOWN


def test_domain_unknown_when_answer_unparseable():
    report = mc.check_answer("Tính chiều dài đoạn thẳng AB.", "không rõ")
    assert report.overall_status is Status.UNKNOWN


# ---------------------------------------------------------------------------
# roots.py — DOM-01, DOM-02, EXO-01, EXO-02, EXO-03
# ---------------------------------------------------------------------------


def test_roots_reject_denominator_zero():
    results = mc.check_roots("1/(x - 1) = 2", [1])
    assert _statuses(results) >= {("DOM-01", Status.FAIL)}


def test_roots_reject_extraneous_radical_solution():
    results = mc.check_roots(r"\sqrt{x} = x - 2", [1])
    assert _statuses(results) >= {("EXO-01", Status.FAIL)}


def test_roots_accept_valid_solution():
    results = mc.check_roots("x^2 - 3x + 2 = 0", [1])
    assert _statuses(results) >= {("EXO-01", Status.PASS)}
    assert all(result.status is not Status.FAIL for result in results)


def test_roots_reject_complex_root_in_real_problem():
    results = mc.check_roots("x^2 + 1 = 0", ["i"])
    assert _statuses(results) >= {("EXO-02", Status.FAIL)}


def test_roots_reject_out_of_bounds_solution():
    results = mc.check_roots("Cho x > 2 và x^2 - 3x + 2 = 0", [1, 2])
    assert any(
        result.rule_id == "EXO-03" and result.status is Status.FAIL
        for result in results
    )


def test_roots_unknown_when_no_equation():
    results = mc.check_roots("Tính giá trị biểu thức P.", [1])
    assert results
    assert all(result.status is not Status.FAIL for result in results)


# ---------------------------------------------------------------------------
# pre_solve.py — GEO-01
# ---------------------------------------------------------------------------


def test_pre_solve_rejects_invalid_triangle():
    report = mc.check_pre_solve("Cho tam giác có ba cạnh 2, 3, 10.")
    assert report.overall_status is Status.FAIL
    assert report.get_failure_reasons()[0].startswith("[GEO-01]")


def test_pre_solve_accepts_valid_triangle():
    report = mc.check_pre_solve("Cho tam giác có ba cạnh 3, 4, 5.")
    assert report.overall_status is Status.PASS


def test_pre_solve_unknown_without_three_sides():
    report = mc.check_pre_solve("Cho tam giác ABC vuông tại A.")
    assert report.overall_status is Status.UNKNOWN


# ---------------------------------------------------------------------------
# __init__.py — GEO-08
# ---------------------------------------------------------------------------


def test_geometry_spec_rejects_missing_point():
    report = mc.validate_geometry_spec(
        {
            "points": {"A": [0, 0], "B": [1, 0]},
            "segments": ["AB", "BC"],
        }
    )
    assert report.overall_status is Status.FAIL
    assert "C" in report.results[0].offending_value


def test_geometry_spec_accepts_complete_spec():
    report = mc.validate_geometry_spec(
        {
            "points": {"A": [0, 0], "B": [1, 0], "C": [0, 1]},
            "segments": ["AB", "BC", "CA"],
        }
    )
    assert report.overall_status is Status.PASS


def test_geometry_spec_unknown_for_unexpected_structure():
    report = mc.validate_geometry_spec({"nodes": []})
    assert report.overall_status is Status.UNKNOWN


# ---------------------------------------------------------------------------
# P1 hình học — pure rules
# ---------------------------------------------------------------------------


def test_geo01_triangle_inequality_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_triangle_inequality(3, 4, 5).status is Status.PASS
    assert geo.check_triangle_inequality(2, 3, 10).status is Status.FAIL
    assert geo.check_triangle_inequality(1, 2, 3).status is Status.FAIL


def test_geo02_polygon_angle_sum_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_polygon_angle_sum([50, 60, 70], 3).status is Status.PASS
    assert geo.check_polygon_angle_sum([50, 60, 80], 3).status is Status.FAIL
    assert geo.check_polygon_angle_sum([50, 60], 3).status is Status.UNKNOWN


def test_geo03_chord_and_angle_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_chord_length(8, 5).status is Status.PASS
    assert geo.check_chord_length(12, 5).status is Status.FAIL
    assert geo.check_chord_length(0, 5).status is Status.FAIL
    assert geo.check_triangle_angle_range(60).status is Status.PASS
    assert geo.check_triangle_angle_range(180).status is Status.FAIL
    assert geo.check_line_angle_range(90).status is Status.PASS
    assert geo.check_line_angle_range(120).status is Status.FAIL


def test_geo04_two_circles_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_circles_position(5, 3, 8, "tangent_external").status is Status.PASS
    assert geo.check_circles_position(5, 3, 9, "tangent_external").status is Status.FAIL
    assert geo.check_circles_position(5, 3, 4, "intersect").status is Status.PASS
    assert geo.check_circles_position(5, 3, 8, "intersect").status is Status.FAIL


def test_geo05_line_circle_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_line_circle_position(3, 5, "intersect").status is Status.PASS
    assert geo.check_line_circle_position(5, 5, "intersect").status is Status.FAIL
    assert geo.check_line_circle_position(5, 5, "tangent").status is Status.PASS
    assert geo.check_line_circle_position(7, 5, "no_intersect").status is Status.PASS


def test_geo06_cyclic_quadrilateral_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_cyclic_quadrilateral([(80, 100)]).status is Status.PASS
    assert geo.check_cyclic_quadrilateral([(80, 90)]).status is Status.FAIL
    assert geo.check_cyclic_quadrilateral([]).status is Status.UNKNOWN


def test_geo07_tangential_quadrilateral_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_tangential_quadrilateral(3, 4, 5, 4).status is Status.PASS
    assert geo.check_tangential_quadrilateral(3, 4, 6, 4).status is Status.FAIL
    assert geo.check_tangential_quadrilateral(3, 4, 5, 0).status is Status.FAIL


def test_geo09_right_triangle_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_right_triangle_sides([3, 4], 5).status is Status.PASS
    assert geo.check_right_triangle_sides([5, 4], 5).status is Status.FAIL
    assert geo.check_right_triangle_sides([3, 4], 0).status is Status.FAIL


# ---------------------------------------------------------------------------
# P1 hình học — nhận dạng từ đề
# ---------------------------------------------------------------------------


def test_geometry_text_right_triangle_violation():
    from math_constraints import geometry_rules as geo

    results = geo.check_geometry_givens(
        "Cho tam giác ABC vuông tại A, AB=5, AC=12, BC=5."
    )
    assert any(
        result.rule_id == "GEO-09" and result.status is Status.FAIL
        for result in results
    )


def test_geometry_text_right_triangle_valid():
    from math_constraints import geometry_rules as geo

    results = geo.check_geometry_givens(
        "Cho tam giác ABC vuông tại A, AB=3, AC=4, BC=5."
    )
    assert any(
        result.rule_id == "GEO-09" and result.status is Status.PASS
        for result in results
    )


def test_geometry_text_angle_sum():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens(
        "Cho tam giác ABC có góc A=50 độ, góc B=60 độ, góc C=80 độ."
    )
    good = geo.check_geometry_givens(
        "Cho tam giác ABC có góc A=50 độ, góc B=60 độ, góc C=70 độ."
    )
    assert any(result.rule_id == "GEO-02" and result.status is Status.FAIL for result in bad)
    assert any(result.rule_id == "GEO-02" and result.status is Status.PASS for result in good)


def test_geometry_text_angle_sum_skips_when_not_enough_angles():
    from math_constraints import geometry_rules as geo

    results = geo.check_geometry_givens(
        "Cho tam giác ABC có góc A=50 độ, góc B=60 độ. Tính góc C."
    )
    assert not any(result.rule_id == "GEO-02" for result in results)


def test_geometry_text_chord():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens("Cho đường tròn (O; 5) và dây AB=12.")
    good = geo.check_geometry_givens("Cho đường tròn (O; 5) và dây AB=8.")
    assert any(result.rule_id == "GEO-03" and result.status is Status.FAIL for result in bad)
    assert any(result.rule_id == "GEO-03" and result.status is Status.PASS for result in good)


def test_geometry_text_cyclic_and_tangential_quadrilateral():
    from math_constraints import geometry_rules as geo

    cyclic_bad = geo.check_geometry_givens(
        "Cho tứ giác ABCD nội tiếp đường tròn, góc A=80 độ, góc C=90 độ."
    )
    cyclic_good = geo.check_geometry_givens(
        "Cho tứ giác ABCD nội tiếp đường tròn, góc A=80 độ, góc C=100 độ."
    )
    tangential_bad = geo.check_geometry_givens(
        "Cho tứ giác ABCD ngoại tiếp đường tròn, AB=3, BC=4, CD=5, DA=6."
    )
    tangential_good = geo.check_geometry_givens(
        "Cho tứ giác ABCD ngoại tiếp đường tròn, AB=3, BC=4, CD=5, DA=4."
    )
    assert any(result.rule_id == "GEO-06" and result.status is Status.FAIL for result in cyclic_bad)
    assert any(result.rule_id == "GEO-06" and result.status is Status.PASS for result in cyclic_good)
    assert any(result.rule_id == "GEO-07" and result.status is Status.FAIL for result in tangential_bad)
    assert any(result.rule_id == "GEO-07" and result.status is Status.PASS for result in tangential_good)


def test_geometry_text_two_circles_and_line():
    from math_constraints import geometry_rules as geo

    circles_bad = geo.check_geometry_givens(
        "Cho hai đường tròn (O; 5) và (O'; 3), OO'=9. Chứng minh tiếp xúc ngoài."
    )
    circles_good = geo.check_geometry_givens(
        "Cho hai đường tròn (O; 5) và (O'; 3), OO'=8. Chứng minh tiếp xúc ngoài."
    )
    line_bad = geo.check_geometry_givens(
        "Cho đường tròn (O; 5), đường thẳng d cách O một khoảng 5. Chứng minh d cắt đường tròn."
    )
    line_good = geo.check_geometry_givens(
        "Cho đường tròn (O; 5), đường thẳng d cách O một khoảng 3. Chứng minh d cắt đường tròn."
    )
    assert any(result.rule_id == "GEO-04" and result.status is Status.FAIL for result in circles_bad)
    assert any(result.rule_id == "GEO-04" and result.status is Status.PASS for result in circles_good)
    assert any(result.rule_id == "GEO-05" and result.status is Status.FAIL for result in line_bad)
    assert any(result.rule_id == "GEO-05" and result.status is Status.PASS for result in line_good)


def test_geometry_text_no_false_positive_on_plain_questions():
    from math_constraints import geometry_rules as geo

    for question in (
        "Cho tam giác ABC vuông tại A. Tính góc B.",
        "Cho hình chữ nhật ABCD có AB=3, BC=4. Tính diện tích.",
        "Cho tứ giác ABCD có góc A=80 độ, góc B=90 độ. Tính góc C.",
    ):
        results = geo.check_geometry_givens(question)
        assert not any(result.status is Status.FAIL for result in results), question


def test_geometry_text_angle_range_rejects_outside_triangle():
    from math_constraints import geometry_rules as geo

    bad_200 = geo.check_geometry_givens("Cho tam giác có góc A=200 độ.")
    bad_zero = geo.check_geometry_givens("Cho tam giác ABC có góc A=0 độ.")
    assert any(result.rule_id == "GEO-03" and result.status is Status.FAIL for result in bad_200)
    assert any(result.rule_id == "GEO-03" and result.status is Status.FAIL for result in bad_zero)


def test_geometry_text_angle_range_accepts_obtuse_triangle():
    from math_constraints import geometry_rules as geo

    results = geo.check_geometry_givens("Cho tam giác ABC có góc A=150 độ, góc B=15 độ.")
    assert not any(
        result.rule_id == "GEO-03" and result.status is Status.FAIL for result in results
    )


def test_geometry_text_two_angles_sum_overflow():
    from math_constraints import geometry_rules as geo

    results = geo.check_geometry_givens(
        "Cho tam giác ABC có góc A=90 độ, góc B=100 độ."
    )
    assert any(result.rule_id == "GEO-02" and result.status is Status.FAIL for result in results)


def test_geometry_text_leg_ge_hypotenuse():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens("Cho tam giác vuông có cạnh góc vuông 6, cạnh huyền 5.")
    good = geo.check_geometry_givens("Cho tam giác vuông có cạnh góc vuông 3, cạnh huyền 5.")
    assert any(result.rule_id == "GEO-09" and result.status is Status.FAIL for result in bad)
    assert not any(
        result.rule_id == "GEO-09" and result.status is Status.FAIL for result in good
    )


def test_roots_log_subscript_base_rejects_negative_argument():
    results = mc.check_roots("log₂(x - 3) = 2", [-1])
    assert any(result.rule_id == "DOM-03" and result.status is Status.FAIL for result in results)



def test_engine_guard_marks_invalid_length_uncertain():
    from ai_engine.math_tools.engine import MathToolResult, _apply_constraint_guards

    result = _apply_constraint_guards(
        "Tính diện tích hình vuông cạnh 5 cm.",
        MathToolResult(kind="equation", answer="-3", method="test"),
    )
    assert result.certain is False
    assert any("DOM-06" in item for item in result.constraint_violations)


def test_rag_verifier_fails_on_constraint_violation():
    from verifier import (
        STATUS_FAILED,
        STATUS_UNVERIFIED,
        VerificationResult,
        _apply_constraint_checks,
    )

    result = _apply_constraint_checks(
        "Tính diện tích hình vuông cạnh 5 cm.",
        "-3",
        VerificationResult(STATUS_UNVERIFIED, "none", "chưa kiểm chứng"),
    )
    assert result.status == STATUS_FAILED
    assert any(item["rule_id"] == "DOM-06" for item in result.constraint_results)


# ---------------------------------------------------------------------------
# P2 đại số (mặc định tắt, kiểm tra hàm thuần túy)
# ---------------------------------------------------------------------------


def test_algebra_quadratic_discriminant_three_states():
    from math_constraints import algebra_rules as alg

    assert alg.check_quadratic_discriminant(1, 0, 1).status is Status.FAIL   # Δ = -4
    assert alg.check_quadratic_discriminant(1, -3, 2).status is Status.PASS   # Δ = 1
    assert alg.check_quadratic_discriminant(0, 1, 1).status is Status.UNKNOWN  # a = 0


def test_algebra_vieta_three_states():
    from math_constraints import algebra_rules as alg

    assert alg.check_vieta(1, -3, 2, [1, 2]).status is Status.PASS
    assert alg.check_vieta(1, -3, 2, [1, 3]).status is Status.FAIL
    assert alg.check_vieta(1, -3, 2, [1]).status is Status.UNKNOWN


def test_algebra_sin_cos_three_states():
    from math_constraints import algebra_rules as alg

    assert alg.check_sin_cos_equation(1, 1, 3).status is Status.FAIL   # √2 < 3
    assert alg.check_sin_cos_equation(3, 4, 5).status is Status.PASS   # 5 = 5
    assert alg.check_sin_cos_equation(None, 1, 1).status is Status.UNKNOWN


def test_algebra_quadratic_from_text_real_and_impossible():
    from math_constraints import algebra_rules as alg

    possible = alg.check_quadratic_from_text("x² - 3x + 2 = 0", [1, 2])
    assert any(r.rule_id == "ALG-01" and r.status is Status.PASS for r in possible)
    impossible = alg.check_quadratic_from_text("x² + x + 1 = 0", [1, 2])
    assert any(r.rule_id == "ALG-01" and r.status is Status.FAIL for r in impossible)


def test_algebra_sin_cos_from_text():
    from math_constraints import algebra_rules as alg

    result = alg.check_sin_cos_from_text("3 sin x + 4 cos x = 5")
    assert result is not None and result.status is Status.PASS
    result = alg.check_sin_cos_from_text("1 sin x + 1 cos x = 3")
    assert result is not None and result.status is Status.FAIL
    assert alg.check_sin_cos_from_text("tính x²") is None


# ---------------------------------------------------------------------------
# Precision / số làm tròn (phòng chấm oan)
# ---------------------------------------------------------------------------


def test_decimal_places():
    from math_constraints import precision as pr

    assert pr.decimal_places("1.4142") == 4
    assert pr.decimal_places("1,4142") == 4
    assert pr.decimal_places("0.3333") == 4
    assert pr.decimal_places("2") == 0
    assert pr.decimal_places("√2") == 0
    assert pr.decimal_places("1/3") == 0
    assert pr.decimal_places("x") == 0


def test_is_approximate_root():
    from math_constraints import precision as pr

    assert pr.is_approximate_root("1.4142") is True
    assert pr.is_approximate_root("1,4142") is True
    assert pr.is_approximate_root("2.0") is True
    assert pr.is_approximate_root("2") is False
    assert pr.is_approximate_root("√2") is False
    assert pr.is_approximate_root("1/3") is False
    assert pr.is_approximate_root(2) is False
    assert pr.is_approximate_root(2.0) is True


def test_root_tolerance():
    from math_constraints import precision as pr

    assert pr.root_tolerance("2") == pr.root_tolerance("√2") == pr.root_tolerance("1/3") == 1e-9
    assert pr.root_tolerance("1.4142") == 0.00005
    assert pr.root_tolerance("0.33") == 0.005


def test_split_root_text():
    from math_constraints import precision as pr

    assert pr.split_root_text("1; 2") == ["1", "2"]
    assert pr.split_root_text("1,4142; -1,4142") == ["1.4142", "-1.4142"]
    assert pr.split_root_text("1, 2") == ["1", "2"]
    assert pr.split_root_text("x = 1, x = 2") == ["x = 1", "x = 2"]
    assert pr.split_root_text("") == []


def test_check_vieta_with_approximate_tolerance():
    from math_constraints import algebra_rules as alg

    # Nghiệm chính xác, sai thật -> FAIL.
    assert alg.check_vieta(1, -3, 2, [1, 3], [1e-9, 1e-9]).status is Status.FAIL
    # Nghiệm chính xác, đúng -> PASS.
    assert alg.check_vieta(1, -3, 2, [1, 2], [1e-9, 1e-9]).status is Status.PASS
    # Nghiệm làm tròn, sai chút -> UNKNOWN (không chấm oan).
    assert (
        alg.check_vieta(1, -3, 2, [1.4142, 0.5858], [5e-5, 5e-5]).status
        is Status.UNKNOWN
    )


def test_roots_approximate_not_fail():
    # Nghiệm làm tròn đúng (1.4142 thay cho √2) không được FAIL.
    results = mc.check_roots("x² - 2 = 0", ["1.4142", "-1.4142"])
    assert not any(item.status is Status.FAIL for item in results)

    # Nghiệm chính xác sai thật vẫn FAIL.
    bad = mc.check_roots("x² - 3x + 2 = 0", ["1", "3"])
    assert any(item.status is Status.FAIL for item in bad)

    # Dấu phẩy thập phân không bị tách thành hai nghiệm.
    results = mc.check_roots("x² - 2 = 0", ["1.4142"])
    assert len([item for item in results if item.status is Status.FAIL]) == 0


# ---------------------------------------------------------------------------
# P2 tối ưu (OPT-01)
# ---------------------------------------------------------------------------


def test_optimize_linprog_feasible():
    from math_constraints import optimize as opt

    result = opt.check_linear_program_feasible(
        c=[-1, -1],
        A_ub=[[1, 2], [2, 1]],
        b_ub=[6, 6],
        bounds=[(0, None), (0, None)],
    )
    assert result.status is Status.PASS


def test_optimize_linprog_infeasible():
    from math_constraints import optimize as opt

    result = opt.check_linear_program_feasible(
        c=[1, 1],
        A_ub=[[-1, -1]],
        b_ub=[-5],
        A_eq=[[1, 1]],
        b_eq=[2],
        bounds=[(0, None), (0, None)],
    )
    assert result.status is Status.FAIL


# ---------------------------------------------------------------------------
# P0 — DOM-08 (lũy thừa mũ không nguyên / mũ nguyên âm)
# ---------------------------------------------------------------------------


def test_roots_power_domain_three_states():
    fail = mc.check_roots("(x - 1)^(1/3) = 2", [0])
    assert _statuses(fail) >= {("DOM-08", Status.FAIL)}

    passed = mc.check_roots("(x - 1)^(1/3) = 2", [9])
    assert _statuses(passed) >= {("DOM-08", Status.PASS)}

    unknown = mc.check_roots("(x - 1)^(1/3) = 2", ["y"])
    assert _statuses(unknown) >= {("DOM-08", Status.UNKNOWN)}


def test_roots_negative_integer_power_rejected_at_zero():
    results = mc.check_roots("x^(-2) = 4", [0])
    assert _statuses(results) >= {("DOM-08", Status.FAIL)}


def test_roots_power_domain_allows_zero_base_for_positive_odd_root():
    # 0^(1/3) = 0 vẫn xác định: DOM-08 không được chấm FAIL.
    results = mc.check_roots("(x - 1)^(1/3) = 0", [1])
    assert _statuses(results) >= {("DOM-08", Status.PASS)}
    assert all(result.rule_id != "DOM-08" or result.status is not Status.FAIL for result in results)


# ---------------------------------------------------------------------------
# P0 — ALG-03 (sin x = m / cos x = m)
# ---------------------------------------------------------------------------


def test_algebra_sin_cos_value_three_states():
    from math_constraints import algebra_rules as alg

    assert alg.check_sin_cos_value("sin", 1, 2).status is Status.FAIL
    assert alg.check_sin_cos_value("cos", 1, 0.5).status is Status.PASS
    assert alg.check_sin_cos_value("sin", 1, 0.5).status is Status.PASS
    assert alg.check_sin_cos_value("sin", 0, 1).status is Status.UNKNOWN
    assert alg.check_sin_cos_value("sin", None, 1).status is Status.UNKNOWN


def test_algebra_sin_cos_value_from_text():
    from math_constraints import algebra_rules as alg

    impossible = alg.check_sin_cos_value_from_text("sin x = 2")
    assert impossible is not None and impossible.status is Status.FAIL

    possible = alg.check_sin_cos_value_from_text("2 sin x = 1/2")
    assert possible is not None and possible.status is Status.PASS

    assert alg.check_sin_cos_value_from_text("sin x = m") is None
    assert alg.check_sin_cos_value_from_text("sin^2 x = 2") is None
    assert alg.check_sin_cos_value_from_text("sin x + 1 = 2") is None


def test_roots_alg03_flags_impossible_trig_equation():
    results = mc.check_roots("sin x = 2", [1.5708])
    assert _statuses(results) >= {("ALG-03", Status.FAIL)}


# ---------------------------------------------------------------------------
# Phase A — DOM-09 (chữ số), DOM-10 (ngược dòng), DOM-11 (số nguyên)
# ---------------------------------------------------------------------------


def test_domain_digit_rejects_multidigit_answer():
    report = mc.check_answer("Tìm chữ số hàng đơn vị của số 27.", "12")
    assert ("DOM-09", Status.FAIL) in _statuses(report.results)

    ok = mc.check_answer("Tìm chữ số hàng đơn vị của số 27.", "7")
    assert ("DOM-09", Status.PASS) in _statuses(ok.results)


def test_domain_leading_digit_rejects_zero():
    report = mc.check_answer("Tìm chữ số đầu tiên của số 27.", "0")
    assert ("DOM-09", Status.FAIL) in _statuses(report.results)


def test_domain_integer_rejects_non_integer():
    report = mc.check_answer("Tìm số nguyên n thỏa mãn n > 1.", "2.5")
    assert ("DOM-11", Status.FAIL) in _statuses(report.results)

    ok = mc.check_answer("Tìm số nguyên n thỏa mãn n > 1.", "3")
    assert ("DOM-11", Status.PASS) in _statuses(ok.results)


def test_domain_boat_speed_must_exceed_water_speed():
    question = "Ca nô đi ngược dòng, vận tốc dòng nước là 3 km/h. Tính vận tốc ca nô."
    bad = mc.check_answer(question, "2")
    assert ("DOM-10", Status.FAIL) in _statuses(bad.results)

    good = mc.check_answer(question, "12")
    assert not any(
        result.rule_id == "DOM-10" and result.status is Status.FAIL
        for result in good.results
    )


def test_domain_concentration_is_positive():
    report = mc.check_answer("Tính nồng độ dung dịch thu được.", "-0.5")
    assert any(
        result.rule_id == "DOM-06" and result.status is Status.FAIL
        for result in report.results
    )


# ---------------------------------------------------------------------------
# Phase A — GEO-18 (điểm–đường tròn), GEO-20 (góc vectơ), GEO-13 (Pythagoras)
# ---------------------------------------------------------------------------


def test_geo18_point_circle_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_point_circle_position(3, 5, "inside").status is Status.PASS
    assert geo.check_point_circle_position(6, 5, "inside").status is Status.FAIL
    assert geo.check_point_circle_position(5, 5, "on").status is Status.PASS
    assert geo.check_point_circle_position(3, 5, "unknown").status is Status.UNKNOWN


def test_geo18_text_point_circle():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens(
        "Cho đường tròn (O; 5), điểm A nằm trong đường tròn và OA = 6."
    )
    assert any(result.rule_id == "GEO-18" and result.status is Status.FAIL for result in bad)

    good = geo.check_geometry_givens(
        "Cho đường tròn (O; 5), điểm A nằm trong đường tròn và OA = 3."
    )
    assert any(result.rule_id == "GEO-18" and result.status is Status.PASS for result in good)


def test_geo20_vector_angle_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_vector_angle_range(120).status is Status.PASS
    assert geo.check_vector_angle_range(200).status is Status.FAIL
    assert geo.check_vector_angle_range(None).status is Status.UNKNOWN


def test_geo20_text_vector_angle():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens("Góc giữa hai vectơ AB và AC bằng 200 độ.")
    assert any(result.rule_id == "GEO-20" and result.status is Status.FAIL for result in bad)

    good = geo.check_geometry_givens("Góc giữa hai vectơ AB và AC bằng 120 độ.")
    assert any(result.rule_id == "GEO-20" and result.status is Status.PASS for result in good)


def test_geo13_pythagoras_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_pythagoras(3, 4, 5).status is Status.PASS
    assert geo.check_pythagoras(3, 4, 6).status is Status.FAIL
    assert geo.check_pythagoras(3, 4, None).status is Status.UNKNOWN


def test_geo13_text_pythagoras():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens(
        "Cho tam giác ABC vuông tại A, AB=3, AC=4, BC=6."
    )
    assert any(result.rule_id == "GEO-13" and result.status is Status.FAIL for result in bad)

    good = geo.check_geometry_givens(
        "Cho tam giác ABC vuông tại A, AB=3, AC=4, BC=5."
    )
    assert any(result.rule_id == "GEO-13" and result.status is Status.PASS for result in good)


# ---------------------------------------------------------------------------
# Phase A0 — validate_geometry_solution (structured)
# ---------------------------------------------------------------------------


def _structured_problem(bc_value: float) -> dict:
    return {
        "original_text": "",
        "objects": [{"id": "ABC", "type": "triangle"}],
        "givens": [
            {"relation": "length", "objects": ["A", "B"], "value": 3},
            {"relation": "length", "objects": ["A", "C"], "value": 4},
            {"relation": "length", "objects": ["B", "C"], "value": bc_value},
            {"relation": "right_angle", "points": ["B", "A", "C"]},
        ],
        "relations": [],
    }


def test_structured_geometry_valid_triangle():
    report = mc.validate_geometry_solution(_structured_problem(5))
    assert report.overall_status is Status.PASS
    rules = {item.rule_id for item in report.results}
    assert "GEO-01" in rules and "GEO-13" in rules
    assert all(
        item.source == "structured"
        for item in report.results
        if item.rule_id in {"GEO-01", "GEO-13"}
    )


def test_structured_geometry_invalid_pythagoras():
    report = mc.validate_geometry_solution(_structured_problem(6))
    assert report.overall_status is Status.FAIL
    assert any(
        item.rule_id == "GEO-13" and item.status is Status.FAIL
        for item in report.results
    )


def test_structured_geometry_unknown_without_problem():
    report = mc.validate_geometry_solution(None)
    assert report.overall_status is Status.UNKNOWN



# ---------------------------------------------------------------------------
# Phase B — ALG-04 (hệ phương trình), ALG-05 (kết luận bậc hai)
# ---------------------------------------------------------------------------


def test_systems_classify_three_cases():
    from math_constraints import systems

    assert systems.classify_linear_system(1, 1, 3, 2, -1, 0) == "unique"
    assert systems.classify_linear_system(1, 1, 3, 2, 2, 5) == "none"
    assert systems.classify_linear_system(1, 1, 3, 2, 2, 6) == "infinite"


def test_alg04_system_claim_fail_and_pass():
    from math_constraints import systems

    unique_claim = systems.check_system_classification(1, 1, 3, 2, 2, 6, "unique")
    assert unique_claim.rule_id == "ALG-04"
    assert unique_claim.status is Status.FAIL

    ok = systems.check_system_classification(1, 1, 3, 2, 2, 6, "infinite")
    assert ok.status is Status.PASS

    unknown = systems.check_system_classification(1, 1, 3, 2, 2, 6, "???")
    assert unknown.status is Status.UNKNOWN


def test_alg04_from_text_vietnamese():
    bad = mc.check_answer(
        "Cho hệ phương trình x + y = 3; 2x + 2y = 6. Kết luận?",
        "Hệ có nghiệm duy nhất",
    )
    assert ("ALG-04", Status.FAIL) in _statuses(bad.results)

    good = mc.check_answer(
        "Cho hệ phương trình x + y = 3; 2x + 2y = 6. Kết luận?",
        "Hệ có vô số nghiệm",
    )
    assert ("ALG-04", Status.PASS) in _statuses(good.results)


def test_alg05_quadratic_claim_three_states():
    from math_constraints import algebra_rules as alg

    assert alg.check_quadratic_sign_case(1, -3, 2, "both_positive").status is Status.PASS
    assert alg.check_quadratic_sign_case(1, -3, 2, "both_negative").status is Status.FAIL
    assert alg.check_quadratic_sign_case(1, 0, 2, "no_real").status is Status.PASS
    assert alg.check_quadratic_sign_case(1, 2, 1, "double_root").status is Status.PASS
    assert alg.check_quadratic_sign_case(1, -3, 2, "???").status is Status.UNKNOWN


def test_alg05_from_text_vietnamese():
    bad = mc.check_answer(
        "Cho phương trình x² - 3x + 2 = 0. Kết luận về nghiệm?",
        "Hai nghiệm âm",
    )
    assert ("ALG-05", Status.FAIL) in _statuses(bad.results)

    good = mc.check_answer(
        "Cho phương trình x² - 3x + 2 = 0. Kết luận về nghiệm?",
        "Hai nghiệm dương",
    )
    assert ("ALG-05", Status.PASS) in _statuses(good.results)


def test_extract_equations_ignores_vietnamese_words():
    from math_constraints.parser import extract_equations

    equations = extract_equations(
        "Cho hệ phương trình x + y = 3; 2x + 2y = 6. Kết luận?"
    )
    assert len(equations) == 2
    assert all(
        not any(
            isinstance(symbol, __import__("sympy").Symbol) and len(symbol.name) > 2
            for symbol in (left.free_symbols | right.free_symbols)
        )
        for left, right in equations
    )


# ---------------------------------------------------------------------------
# Phase C — hệ thức & bất đẳng thức hình học (GEO-10..GEO-19)
# ---------------------------------------------------------------------------


def test_geo10_angle_side_order_three_states():
    from math_constraints import geometry_rules as geo

    assert geo.check_angle_side_order(80, 5, 60, 4).status is Status.PASS
    assert geo.check_angle_side_order(40, 5, 60, 3).status is Status.FAIL
    assert geo.check_angle_side_order(60, 5, 60, 6).status is Status.FAIL
    assert geo.check_angle_side_order(60, 5, 60, 5).status is Status.PASS
    assert geo.check_angle_side_order(None, 5, 60, 4).status is Status.UNKNOWN


def test_geo11_perpendicular_shortest():
    from math_constraints import geometry_rules as geo

    assert geo.check_perpendicular_shortest(3, 5).status is Status.PASS
    assert geo.check_perpendicular_shortest(5, 5).status is Status.PASS
    assert geo.check_perpendicular_shortest(6, 5).status is Status.FAIL
    assert geo.check_perpendicular_shortest(None, 5).status is Status.UNKNOWN


def test_geo14_altitude_relations():
    from math_constraints import geometry_rules as geo

    assert geo.check_altitude_projection(6, 4, 9).status is Status.PASS
    assert geo.check_altitude_projection(6, 2, 3).status is Status.FAIL
    assert geo.check_altitude_legs(2.4, 5, 3, 4).status is Status.PASS
    assert geo.check_altitude_legs(3, 5, 3, 4).status is Status.FAIL
    assert geo.check_altitude_projection(None, 4, 9).status is Status.UNKNOWN


def test_geo15_law_of_cosines():
    from math_constraints import geometry_rules as geo

    assert geo.check_law_of_cosines(5, 3, 4, 90).status is Status.PASS
    assert geo.check_law_of_cosines(5, 3, 4, 60).status is Status.FAIL
    assert geo.check_law_of_cosines(None, 3, 4, 60).status is Status.UNKNOWN


def test_geo16_power_of_point():
    from math_constraints import geometry_rules as geo

    # R=3, MO=5 -> MO^2 - R^2 = 16 = 2*8
    assert geo.check_power_of_point(2, 8, 5, 3).status is Status.PASS
    assert geo.check_power_of_point(3, 3, 5, 3).status is Status.FAIL
    assert geo.check_power_of_point(2, 8, None, 3).status is Status.UNKNOWN


def test_geo17_ceva_menelaus():
    from math_constraints import geometry_rules as geo

    assert geo.check_ceva([2, 3, 1 / 6]).status is Status.PASS
    assert geo.check_ceva([2, 3, 1 / 2]).status is Status.FAIL
    assert geo.check_menelaus([2, 3, 1 / 6]).status is Status.PASS
    assert geo.check_menelaus([2, 3, 1 / 2]).status is Status.FAIL
    assert geo.check_ceva([2, 3]).status is Status.UNKNOWN


def test_geo19_quadrilateral_classification():
    from math_constraints import geometry_rules as geo

    assert (
        geo.check_quadrilateral_classification(
            {"two_pairs_parallel", "right_angle"}, "rectangle"
        ).status
        is Status.PASS
    )
    assert (
        geo.check_quadrilateral_classification(
            {"two_pairs_parallel", "all_sides_equal", "right_angle"}, "square"
        ).status
        is Status.PASS
    )
    assert (
        geo.check_quadrilateral_classification(
            {"one_pair_parallel_only"}, "parallelogram"
        ).status
        is Status.FAIL
    )
    assert (
        geo.check_quadrilateral_classification({"right_angle"}, "rectangle").status
        is Status.UNKNOWN
    )


def test_phase_c_text_rules():
    from math_constraints import geometry_rules as geo

    def failed(question, rule):
        return any(
            item.rule_id == rule and item.status is Status.FAIL
            for item in geo.check_geometry_givens(question)
        )

    assert failed("Cho tam giác ABC có góc A = 40 độ, góc B = 60 độ, BC = 5, AC = 3.", "GEO-10")
    assert failed(
        "Cho tam giác ABC vuông tại A, đường cao AH, AH = 6, HB = 2, HC = 3.",
        "GEO-14",
    )
    assert failed("Cho tam giác ABC có AB = 3, AC = 4, góc A = 60 độ, BC = 5.", "GEO-15")
    assert failed(
        "Cho đường tròn (O; 3), từ M kẻ cát tuyến MAB, MA = 3, MB = 3, MO = 5.",
        "GEO-16",
    )


def test_structured_geometry_angle_side_and_cosine():
    def problem(bc_value: float) -> dict:
        return {
            "original_text": "",
            "objects": [{"id": "ABC", "type": "triangle"}],
            "givens": [
                {"relation": "length", "objects": ["A", "B"], "value": 3},
                {"relation": "length", "objects": ["A", "C"], "value": 4},
                {"relation": "length", "objects": ["B", "C"], "value": bc_value},
                {"relation": "angle", "points": ["B", "A", "C"], "value": 90},
            ],
            "relations": [],
        }

    good = mc.validate_geometry_solution(problem(5))
    assert good.overall_status is Status.PASS
    rules = {item.rule_id for item in good.results}
    assert "GEO-15" in rules
    assert all(
        item.source == "structured"
        for item in good.results
        if item.rule_id == "GEO-15"
    )

    bad = mc.validate_geometry_solution(problem(6))
    assert bad.overall_status is Status.FAIL
    assert any(
        item.rule_id == "GEO-15" and item.status is Status.FAIL
        for item in bad.results
    )


# ---------------------------------------------------------------------------
# Phase F — làn B advisory (không bao giờ FAIL)
# ---------------------------------------------------------------------------


def test_advisory_never_fails():
    from math_constraints import advisory

    checks = [
        advisory.check_square_minimum(-1),
        advisory.check_absolute_minimum(-2),
        advisory.check_am_gm_bound([1, 4], -1),
        advisory.check_monotonic_claim([1, -1], "increasing"),
        advisory.check_extremum_condition(2, None),
        advisory.check_continuity_at_point(0),
        advisory.check_geometric_series_convergence(1.5),
        advisory.check_box_constraint(10, 0, 5),
        advisory.check_integer_solution(2.5),
        advisory.check_binary_solution(0.5),
        advisory.check_kkt_stationarity([1, 1], [[1, 0]], [-1]),
    ]
    assert all(item.status is not Status.FAIL for item in checks)
    assert all(item.source == "advisory" for item in checks)


def test_advisory_pass_cases():
    from math_constraints import advisory

    assert advisory.check_square_minimum(0).status is Status.PASS
    assert advisory.check_absolute_minimum(3).status is Status.PASS
    assert advisory.check_am_gm_bound([2, 8], 8).status is Status.PASS
    assert advisory.check_cauchy_schwarz([1, 2], [2, 1]).status is Status.PASS
    assert advisory.check_monotonic_claim([1, 2], "increasing").status is Status.PASS
    assert advisory.check_extremum_condition(0, 2).status is Status.PASS
    assert advisory.check_continuity_at_point(3).status is Status.PASS
    assert advisory.check_geometric_series_convergence(0.5).status is Status.PASS
    assert advisory.check_box_constraint(3, 0, 5).status is Status.PASS
    assert advisory.check_integer_solution(3).status is Status.PASS
    assert advisory.check_binary_solution(1).status is Status.PASS
    assert (
        advisory.check_kkt_stationarity([2, 2], [[1, 0], [0, 1]], [2, 2]).status
        is Status.PASS
    )


def test_advisory_dispatcher_narrow_cases():
    bad = mc.check_advisory(
        "Tìm giá trị nhỏ nhất của biểu thức bình phương.", "-3"
    )
    assert bad.overall_status is Status.UNKNOWN
    assert any(item.rule_id == "INEQ-01" for item in bad.results)

    good = mc.check_advisory(
        "Tìm giá trị nhỏ nhất của biểu thức bình phương.", "4"
    )
    assert good.overall_status is Status.PASS

    unknown = mc.check_advisory("Tính diện tích hình chữ nhật.", "12")
    assert unknown.overall_status is Status.UNKNOWN


# ---------------------------------------------------------------------------
# Phase D — Oxy/Oxyz (structured toạ độ)
# ---------------------------------------------------------------------------


def test_oxy01_point_on_line():
    assert mc.check_point_on_line(1, 2, 1, -1, 1).status is Status.PASS
    assert mc.check_point_on_line(1, 3, 1, -1, 1).status is Status.FAIL
    assert mc.check_point_on_line(1, 2, 0, 0, 1).status is Status.UNKNOWN
    assert mc.check_point_on_line_slope(1, 3, 2, 1).status is Status.PASS
    assert mc.check_point_on_line_slope(1, 4, 2, 1).status is Status.FAIL


def test_oxy02_point_circle_coordinates():
    assert mc.check_point_on_circle_coordinates(3, 0, 0, 0, 3).status is Status.PASS
    assert mc.check_point_on_circle_coordinates(0, 0, 0, 0, 3).status is Status.FAIL
    assert mc.check_point_circle_coordinates(0, 0, 0, 0, 3).status is Status.PASS
    assert mc.check_point_circle_coordinates(5, 0, 0, 0, 3).status is Status.FAIL


def test_oxy03_vectors_2d():
    assert mc.check_vectors_parallel_2d(1, 2, 2, 4).status is Status.PASS
    assert mc.check_vectors_parallel_2d(1, 2, 2, 5).status is Status.FAIL
    assert mc.check_vectors_perpendicular_2d(1, 2, 2, -1).status is Status.PASS
    assert mc.check_vectors_perpendicular_2d(1, 2, 2, 1).status is Status.FAIL


def test_oxyz_rules():
    assert mc.check_point_on_plane(1, 2, 3, 1, 1, 1, -6).status is Status.PASS
    assert mc.check_point_on_plane(1, 2, 3, 1, 1, 1, -5).status is Status.FAIL
    assert mc.check_point_on_sphere(0, 0, 3, 0, 0, 0, 3).status is Status.PASS
    assert mc.check_point_on_sphere(0, 0, 2, 0, 0, 0, 3).status is Status.FAIL
    assert mc.check_vectors_perpendicular_3d(1, 0, 0, 0, 1, 0).status is Status.PASS
    assert mc.check_vectors_perpendicular_3d(1, 0, 0, 1, 1, 1).status is Status.FAIL
    assert (
        mc.check_vectors_coplanar_3d([1, 0, 0], [0, 1, 0], [1, 1, 0]).status
        is Status.PASS
    )
    assert (
        mc.check_vectors_coplanar_3d([1, 0, 0], [0, 1, 0], [0, 0, 1]).status
        is Status.FAIL
    )


# ---------------------------------------------------------------------------
# Phase E — hình không gian (structured)
# ---------------------------------------------------------------------------


def test_solid01_line_plane_relation():
    assert (
        mc.check_line_plane_relation([1, 0, 0], [0, 1, 0], "parallel").status
        is Status.PASS
    )
    assert (
        mc.check_line_plane_relation([1, 0, 0], [1, 0, 0], "perpendicular").status
        is Status.PASS
    )
    assert (
        mc.check_line_plane_relation([1, 0, 0], [1, 0, 0], "parallel").status
        is Status.FAIL
    )
    assert (
        mc.check_line_plane_relation([1, 0], [0, 1, 0], "parallel").status
        is Status.UNKNOWN
    )


def test_solid02_section_points_in_plane():
    plane = [0, 0, 1, 0]
    assert (
        mc.check_section_points_in_plane([[1, 2, 0], [3, 4, 0]], plane).status
        is Status.PASS
    )
    assert (
        mc.check_section_points_in_plane([[1, 2, 0], [3, 4, 1]], plane).status
        is Status.FAIL
    )


def test_solid03_sphere_cylinder():
    assert mc.check_sphere_inscribed_cylinder(3, 3, 6).status is Status.PASS
    assert mc.check_sphere_inscribed_cylinder(3, 3, 5).status is Status.FAIL
    assert mc.check_sphere_circumscribed_cylinder(5, 3, 8).status is Status.PASS
    assert mc.check_sphere_circumscribed_cylinder(5, 3, 6).status is Status.FAIL


# ---------------------------------------------------------------------------
# Bổ sung — GEO-12/GEO-21, GEO-19 text, OXY/OXYZ text, SOLID text
# ---------------------------------------------------------------------------


def test_geo12_geo21_triangle_area():
    from math_constraints import geometry_rules as geo

    assert geo.check_triangle_area_bound(3, 4, 5, 6).status is Status.PASS
    assert geo.check_triangle_area_bound(3, 4, 5, 10).status is Status.FAIL
    assert geo.check_heron_area(3, 4, 5, 6).status is Status.PASS
    assert geo.check_heron_area(3, 4, 5, 5).status is Status.FAIL
    assert geo.check_heron_area(3, 4, 20, 5).status is Status.FAIL
    assert geo.check_triangle_area_bound(3, 4, None, 6).status is Status.UNKNOWN


def test_geo12_text_and_area_valid():
    from math_constraints import geometry_rules as geo

    bad = geo.check_geometry_givens(
        "Cho tam giác ABC có AB = 3, AC = 4, BC = 5 và diện tích bằng 10."
    )
    assert any(item.rule_id == "GEO-12" and item.status is Status.FAIL for item in bad)
    assert any(item.rule_id == "GEO-21" and item.status is Status.FAIL for item in bad)

    good = geo.check_geometry_givens(
        "Cho tam giác ABC có AB = 3, AC = 4, BC = 5 và diện tích bằng 6."
    )
    assert not any(item.status is Status.FAIL for item in good)


def test_geo19_text_classification():
    from math_constraints import geometry_rules as geo

    square = geo.check_geometry_givens(
        "Cho hình chữ nhật ABCD có AB = BC. Chứng minh ABCD là hình vuông."
    )
    assert any(item.rule_id == "GEO-19" and item.status is Status.PASS for item in square)

    failed = geo.check_geometry_givens(
        "Cho tứ giác ABCD chỉ có một cặp cạnh song song. "
        "Chứng minh ABCD là hình bình hành."
    )
    assert any(item.rule_id == "GEO-19" and item.status is Status.FAIL for item in failed)

    unknown = geo.check_geometry_givens(
        "Cho hình chữ nhật ABCD. Chứng minh ABCD là hình vuông."
    )
    assert any(item.rule_id == "GEO-19" and item.status is Status.UNKNOWN for item in unknown)


def test_oxy_text_membership():
    from math_constraints import coordinate_rules as cr

    slope = cr.check_coordinate_givens(
        "Trong mặt phẳng Oxy, cho điểm A(1; 3) và đường thẳng d: y = 2x + 1. "
        "Chứng minh A thuộc d."
    )
    assert any(item.rule_id == "OXY-01" and item.status is Status.PASS for item in slope)

    general = cr.check_coordinate_givens(
        "Trong mặt phẳng Oxy, cho điểm A(2; 5) và đường thẳng d: 2x - y = 0. "
        "Chứng minh A thuộc d."
    )
    assert any(item.rule_id == "OXY-01" and item.status is Status.FAIL for item in general)

    unknown = cr.check_coordinate_givens(
        "Trong mặt phẳng Oxy, cho điểm A(1; 2) và đường thẳng d: y = x."
    )
    assert unknown == []


def test_oxyz_text_membership():
    from math_constraints import coordinate_rules as cr

    good = cr.check_coordinate_givens(
        "Trong không gian Oxyz, cho điểm A(1; 2; 3) và mặt phẳng (P): "
        "x + y + z - 6 = 0. Chứng minh A thuộc (P)."
    )
    assert any(item.rule_id == "OXYZ-01" and item.status is Status.PASS for item in good)

    bad = cr.check_coordinate_givens(
        "Trong không gian Oxyz, cho điểm A(1; 2; 3) và mặt phẳng (P): "
        "x + y + z - 5 = 0. Chứng minh A thuộc (P)."
    )
    assert any(item.rule_id == "OXYZ-01" and item.status is Status.FAIL for item in bad)


def test_solid_text_sphere_cylinder():
    from math_constraints import solid

    good = solid.check_solid_text(
        "Cho hình trụ có bán kính đáy r = 3, chiều cao h = 8. "
        "Mặt cầu ngoại tiếp hình trụ có bán kính R = 5."
    )
    assert any(item.rule_id == "SOLID-03" and item.status is Status.PASS for item in good)

    bad = solid.check_solid_text(
        "Cho hình trụ có bán kính đáy r = 3, chiều cao h = 8. "
        "Mặt cầu ngoại tiếp hình trụ có bán kính R = 4."
    )
    assert any(item.rule_id == "SOLID-03" and item.status is Status.FAIL for item in bad)

    inscribed = solid.check_solid_text(
        "Cho hình trụ có bán kính đáy r = 3, chiều cao h = 6. "
        "Mặt cầu nội tiếp hình trụ có bán kính R = 3."
    )
    assert any(item.rule_id == "SOLID-03" and item.status is Status.PASS for item in inscribed)



# ---------------------------------------------------------------------------
# Bổ sung — OXY-03 từ dữ liệu cấu trúc + phủ định "không thuộc"
# ---------------------------------------------------------------------------


def _point(object_id, *coordinates):
    return {
        "id": object_id,
        "type": "point",
        "properties": {"coordinates": list(coordinates)},
    }


def test_structured_oxy03_parallel_perpendicular():
    from math_constraints import validate_geometry_solution

    perpendicular_ok = {
        "objects": [
            _point("A", 0, 0),
            _point("B", 1, 0),
            _point("C", 0, 1),
        ],
        "givens": [{"relation": "perpendicular", "objects": ["AB", "AC"]}],
    }
    report = validate_geometry_solution(perpendicular_ok)
    assert any(
        item.rule_id == "OXY-03"
        and item.status is Status.PASS
        and item.source == "structured"
        for item in report.results
    )

    perpendicular_bad = {
        "objects": [
            _point("A", 0, 0),
            _point("B", 1, 0),
            _point("C", 1, 1),
        ],
        "givens": [{"relation": "perpendicular", "objects": ["AB", "AC"]}],
    }
    report = validate_geometry_solution(perpendicular_bad)
    assert any(
        item.rule_id == "OXY-03" and item.status is Status.FAIL
        for item in report.results
    )

    parallel_ok = {
        "objects": [
            _point("A", 0, 0),
            _point("B", 1, 0),
            _point("C", 0, 1),
            _point("D", 1, 1),
        ],
        "givens": [{"relation": "parallel", "objects": ["AB", "CD"]}],
    }
    report = validate_geometry_solution(parallel_ok)
    assert any(
        item.rule_id == "OXY-03" and item.status is Status.PASS
        for item in report.results
    )


def test_structured_oxy03_line_direction():
    from math_constraints import validate_geometry_solution

    problem = {
        "objects": [_point("A", 0, 0), _point("B", 1, 2)],
        "givens": [
            {"relation": "line_slope_intercept", "objects": ["d"], "value": [2, 1]},
            {"relation": "parallel", "objects": ["AB", "d"]},
        ],
    }
    report = validate_geometry_solution(problem)
    assert any(
        item.rule_id == "OXY-03" and item.status is Status.PASS
        for item in report.results
    )


def test_coordinate_negation_is_ignored():
    from math_constraints import coordinate_rules as cr

    results = cr.check_coordinate_givens(
        "Trong mặt phẳng Oxy, cho điểm A(2; 5) và đường thẳng d: 2x - y = 0. "
        "Chứng minh A không thuộc d."
    )
    assert results == []


def test_advisory_am_gm_dispatch():
    question = (
        "Cho hai số dương a, b có tích bằng 4. "
        "Tìm giá trị nhỏ nhất của a + b."
    )
    too_small = mc.check_advisory(question, "3")
    assert too_small.overall_status is Status.UNKNOWN
    assert any(item.rule_id == "INEQ-02" for item in too_small.results)

    valid = mc.check_advisory(question, "4")
    assert valid.overall_status is Status.PASS


def test_structured_point_on_line_and_plane():
    from math_constraints.geometry_structured import validate_geometry_solution

    problem = {
        "objects": [
            {"id": "A", "type": "point", "properties": {"coordinates": [1, 2]}},
            {"id": "B", "type": "point", "properties": {"coordinates": [1, 3]}},
            {"id": "d", "type": "line", "properties": {"equation": [1, -1, 1]}},
        ],
        "relations": [
            {"relation": "point_on_line", "objects": ["A", "d"]},
            {"relation": "point_on_line", "objects": ["B", "d"]},
        ],
    }
    report = validate_geometry_solution(problem)
    statuses = {(item.rule_id, item.status) for item in report.results}
    assert ("OXY-01", Status.PASS) in statuses
    assert ("OXY-01", Status.FAIL) in statuses

    problem_plane = {
        "objects": [
            {"id": "A", "type": "point", "properties": {"coordinates": [1, 2, 3]}},
            {"id": "B", "type": "point", "properties": {"coordinates": [0, 0, 0]}},
            {"id": "P", "type": "plane", "properties": {"equation": [1, 1, 1, -6]}},
        ],
        "relations": [
            {"relation": "point_on_plane", "objects": ["A", "P"]},
            {"relation": "point_on_plane", "objects": ["B", "P"]},
        ],
    }
    report = validate_geometry_solution(problem_plane)
    statuses = {(item.rule_id, item.status) for item in report.results}
    assert ("OXYZ-01", Status.PASS) in statuses
    assert ("OXYZ-01", Status.FAIL) in statuses


def test_opt01_linear_constraints_from_text():
    from math_constraints.optimize import check_linear_constraints_from_text

    question = (
        "Cho x, y thoa man x >= 0, y >= 0, x + y <= 2. "
        "Tim gia tri lon nhat cua F = x + y."
    )
    ok = check_linear_constraints_from_text(question, "(1, 1)")
    assert any(item.rule_id == "OPT-01" and item.status is Status.PASS for item in ok)

    bad = check_linear_constraints_from_text(question, "(2, 2)")
    assert any(item.rule_id == "OPT-01" and item.status is Status.FAIL for item in bad)

    # Khong co diem dap an ro rang -> khong ket luan
    unknown = check_linear_constraints_from_text(question, "Fmax = 2")
    assert unknown == []


def test_opt01_wired_in_check_answer():
    question = (
        "Cho x, y thoa man x >= 0, y >= 0, x + y <= 2. "
        "Tim gia tri lon nhat cua F = x + y."
    )
    report = mc.check_answer(question, "(2, 2)")
    assert ("OPT-01", Status.FAIL) in _statuses(report.results)
