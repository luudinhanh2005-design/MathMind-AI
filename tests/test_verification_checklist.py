# -*- coding: utf-8 -*-
"""Test checklist kiểm chứng 4 nhóm cho lời giải hiển thị trên giao diện."""

import json

import pytest

from math_constraints.checklist import (
    build_checklist,
    ensure_verification_checklist,
    extract_roots_from_answer,
    has_domain_restriction,
    parameter_boundary_items,
)


def _by_key(groups):
    return {group["key"]: group for group in groups}


def test_checklist_always_has_four_groups_in_order():
    groups = build_checklist("Giải phương trình x^2 - 5x + 6 = 0", "x = 2")
    assert [group["key"] for group in groups] == [
        "dieu_kien_xac_dinh",
        "nghiem_ngoai_lai",
        "bien_tham_so",
        "buoc_bien_doi",
    ]
    for group in groups:
        assert group["status"] in {"pass", "fail", "unknown", "na"}
        assert group["name"] and group["label"]
        assert isinstance(group["items"], list)


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("sqrt(5)/2 + 7/2", ["sqrt(5)/2 + 7/2"]),
        ("-2", ["-2"]),
        ("Vậy x = 2 hoặc x = 3.", ["2", "3"]),
        ("{1, 5}", ["1", "5"]),
        ("x = 2; x = 3", ["2", "3"]),
        ("S = {5}", ["5"]),
        (r"x = \frac{7 + \sqrt{5}}{2}", [r"\frac{7 + \sqrt{5}}{2}"]),
        ("vô nghiệm", []),
        ("m < 1", []),
    ],
)
def test_extract_roots_from_answer(answer, expected):
    assert extract_roots_from_answer(answer) == expected


def test_domain_restriction_detection():
    assert has_domain_restriction(r"Giải phương trình $\sqrt{x-2} = x-3$") is True
    assert has_domain_restriction(r"Giải phương trình $\dfrac{x^2-4}{x-2} = 0$") is True
    assert has_domain_restriction("Giải phương trình x^2 - 5x + 6 = 0") is False


def test_extraneous_root_group_fails_for_radical_equation():
    verification = {
        "status": "verified",
        "constraint_results": [],
    }
    ensure_verification_checklist(
        verification,
        question=r"Giải phương trình $\sqrt{2x-1} = x-2$",
        answer="x = 1 hoặc x = 5",
    )
    groups = _by_key(verification["checklist"])
    assert groups["dieu_kien_xac_dinh"]["status"] == "pass"
    assert groups["nghiem_ngoai_lai"]["status"] == "fail"
    assert "1" in groups["nghiem_ngoai_lai"]["detail"]
    assert any(
        item["rule_id"] == "EXO-01" and item["status"] == "fail"
        for item in groups["nghiem_ngoai_lai"]["items"]
    )


def test_domain_group_fails_for_zero_denominator():
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question=r"Giải phương trình $\dfrac{x^2-4}{x-2} = 0$",
        answer="x = 2",
    )
    groups = _by_key(verification["checklist"])
    assert groups["dieu_kien_xac_dinh"]["status"] == "fail"
    assert "mẫu thức" in groups["dieu_kien_xac_dinh"]["detail"].lower()


def test_correct_roots_pass_and_non_applicable_groups_are_na():
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question="Giải phương trình x^2 - 5x + 6 = 0",
        answer="Vậy x = 2 hoặc x = 3.",
    )
    groups = _by_key(verification["checklist"])
    assert groups["nghiem_ngoai_lai"]["status"] == "pass"
    # Không có căn/phân thức/log và không có tham số: không được hiện dấu đạt giả.
    assert groups["dieu_kien_xac_dinh"]["status"] == "na"
    assert groups["bien_tham_so"]["status"] == "na"


def test_verified_solution_keeps_checklist_when_no_solution_steps():
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question=r"Giải phương trình $\sqrt{x-2} = x-3$",
        answer="sqrt(5)/2 + 7/2",
    )
    groups = _by_key(verification["checklist"])
    assert groups["dieu_kien_xac_dinh"]["status"] == "pass"
    assert groups["nghiem_ngoai_lai"]["status"] == "pass"
    # Bằng chứng mới được ghi lại vào constraint_results để truy vết.
    assert any(item["rule_id"] == "EXO-01" for item in verification["constraint_results"])


def test_parameter_boundary_checks_a_equal_zero():
    items = parameter_boundary_items(
        "Tìm m để phương trình mx^2 - 2(m-1)x + m + 1 = 0 có hai nghiệm phân biệt"
    )
    assert items and items[0]["rule_id"] == "ALG-01"
    assert items[0]["status"] == "pass"
    assert "m = 0" in items[0]["message"]
    assert "bậc nhất" in items[0]["message"]


def test_verification_result_dict_includes_checklist(monkeypatch):
    from verifier import STATUS_FAILED, STATUS_UNVERIFIED, VerificationResult, _apply_constraint_checks

    monkeypatch.delenv("MATH_CONSTRAINTS_STEPS", raising=False)
    result = _apply_constraint_checks(
        r"Giải phương trình $\dfrac{x^2-4}{x-2} = 0$",
        "2",
        VerificationResult(STATUS_UNVERIFIED, "none", "chưa kiểm chứng"),
    )
    assert result.status == STATUS_FAILED
    payload = result.to_dict()
    assert len(payload.get("checklist") or []) == 4
    groups = _by_key(payload["checklist"])
    assert groups["dieu_kien_xac_dinh"]["status"] == "fail"
    # Kiểm tra JSON tuần tự hoá được cho API.
    json.dumps(payload, ensure_ascii=False)


def test_failed_verifier_still_gets_checklist(monkeypatch):
    from verifier import STATUS_FAILED, VerificationResult, _apply_constraint_checks

    monkeypatch.delenv("MATH_CONSTRAINTS_STEPS", raising=False)
    result = _apply_constraint_checks(
        r"Giải phương trình $\sqrt{2x-1} = x-2$",
        "1",
        VerificationResult(STATUS_FAILED, "sympy_equation", "Thay vào không thỏa mãn"),
    )
    # Đã FAIL sẵn thì vẫn FAIL, nhưng vẫn có bằng chứng + checklist.
    assert result.status == STATUS_FAILED
    groups = _by_key(result.checklist)
    assert groups["nghiem_ngoai_lai"]["status"] == "fail"


def test_boxed_answer_is_converted_to_latex():
    from ai_engine.orchestration.nodes import _boxed_answer_latex

    assert _boxed_answer_latex("sqrt(5)/2 + 7/2") == r"\frac{\sqrt{5}}{2} + \frac{7}{2}"
    assert _boxed_answer_latex("-2") == "-2"
    assert _boxed_answer_latex("x = 2; x = 3") == "x = 2; x = 3"


def test_checklist_detail_uses_latex_for_sympy_roots():
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question=r"Giải phương trình $\sqrt{x-2} = x-3$",
        answer="sqrt(5)/2 + 7/2",
    )
    groups = _by_key(verification["checklist"])
    assert r"$\frac{\sqrt{5}}{2} + \frac{7}{2}$" in groups["dieu_kien_xac_dinh"]["detail"]
    assert "sqrt(5)/2" not in groups["dieu_kien_xac_dinh"]["detail"]


def test_verification_checklist_flags_missing_a_zero_case():
    question = "Tìm m để phương trình (m-1)x² - 2x + m = 0 có 2 nghiệm phân biệt"
    solution = {
        "steps": [
            {
                "title": "Tính Δ",
                "body": "Δ = 4 - 4(m-1)m = -4m² + 4m + 4",
                "math": ["-4m^2 + 4m + 4 > 0"],
            }
        ],
        "conclusion": "-0.618 < m < 1.618",
    }
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question=question,
        answer=solution["conclusion"],
        solution=solution,
    )
    groups = _by_key(verification["checklist"])
    assert groups["bien_tham_so"]["status"] == "fail"
    assert "Chưa xét trường hợp a = 0" in groups["bien_tham_so"]["detail"]
    assert "m = 1" in groups["bien_tham_so"]["detail"]


def test_verification_checklist_does_not_flag_false_a_zero_when_a_is_constant():
    question = "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm phân biệt"
    solution = {
        "steps": [
            {
                "title": "Tính Δ",
                "body": "Δ = 4 - 4m > 0",
                "math": ["4 - 4m > 0"],
            }
        ],
        "conclusion": "m < 1",
    }
    verification = {"status": "verified", "constraint_results": []}
    ensure_verification_checklist(
        verification,
        question=question,
        answer=solution["conclusion"],
        solution=solution,
    )
    groups = _by_key(verification["checklist"])
    assert groups["bien_tham_so"]["status"] == "na"
    assert "a = 0" not in groups["bien_tham_so"]["detail"]


def test_derivative_check_does_not_mark_step_group_failed():
    from math_constraints.step_verifier import check_solution_steps

    math_lines = [
        r"f(x) = 3x^2 + \cos x",
        r"\int (3x^2+\cos x)\,dx = \int 3x^2\,dx + \int \cos x\,dx",
        r"= x^3 + \sin x + C",
        r"\frac{d}{dx}(x^3+\sin x+C) = 3x^2+\cos x",
    ]
    solution = {"steps": [{"math": [line]} for line in math_lines]}
    results = check_solution_steps("\n".join(math_lines))
    checklist = build_checklist(
        question=r"Họ nguyên hàm của hàm số $f(x)=3x^2+\cos x$ là:",
        answer=r"x^3+\sin x+C",
        solution=solution,
        constraint_results=results,
    )
    groups = _by_key(checklist)
    step_group = groups["buoc_bien_doi"]
    assert step_group["status"] != "fail"
    assert not any(
        item["rule_id"] == "STEP-03" and item["status"] == "fail"
        for item in step_group["items"]
    )
