# -*- coding: utf-8 -*-
"""Test bộ chấm bài Exam Grader (Phần 2) — không gọi LLM thật."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.exam_grader import grade_exam, load_rubric, rubric_meta, split_steps  # noqa: E402


def _codes(result: dict) -> list[str]:
    return [item["code"] for item in result["deductions"]]


def _by_code(result: dict) -> dict[str, dict]:
    return {item["code"]: item for item in result["deductions"]}


def test_rubric_is_data_driven_and_uses_quarter_point():
    rubric = load_rubric()
    assert rubric["max_score"] == 10
    assert rubric["default_points"] == 0.25
    assert rubric["source"]["title"].startswith("QUY ĐỊNH TRỪ ĐIỂM")
    codes = {rule["code"] for rule in rubric["rules"]}
    assert {
        "thieu_dieu_kien_xac_dinh",
        "nghiem_ngoai_lai",
        "quen_truong_hop_a_bang_0",
        "ket_luan_thieu_nghiem",
        "ket_qua_sai",
        "buoc_bien_doi_sai",
        "ket_qua_khong_hop_le",
    } <= codes
    for rule in rubric["rules"]:
        assert rule["label"] and rule["fix"]
        assert float(rule["points"]) == 0.25
        assert rule["rule_ids"]
        assert rule["topic"] and rule["source_ref"]
        assert rule["auto"] is True
    manual = {rule["code"] for rule in rubric["manual_rules"]}
    assert {
        "sai_tren_duoi_bo",
        "chia_nho_thang_diem",
        "viet_tat_ky_hieu",
        "khai_phuong_thieu_gia_tri_tuyet_doi",
        "khu_mau_khong_dkxd",
        "thieu_ket_luan_bat_phuong_trinh",
        "vieta_thieu_dieu_kien_co_nghiem",
        "bang_gia_tri_parabol",
        "goi_an_thieu_dieu_kien",
        "xac_suat_thieu_khong_gian_mau",
        "ve_hinh_sai_de",
        "ngo_nhan_hinh_ve",
        "lam_tron_pi_som",
        "thieu_don_vi_hinh_khong_gian",
    } <= manual
    for rule in rubric["manual_rules"]:
        assert rule["label"] and rule["penalty"] and rule["source_ref"]
        assert rule["group"] and rule["topic"]
        assert rule["auto_mode"] in {"may_mot_phan", "giao_vien"}
    meta = rubric_meta()
    assert meta["grades"]["lop10"] and meta["grades"]["thpt"]
    assert meta["source"]["title"].startswith("QUY ĐỊNH TRỪ ĐIỂM")
    assert any(rule["code"] == "ve_hinh_sai_de" for rule in meta["manual_rules"])


def test_correct_solution_gets_full_score_without_deduction():
    result = grade_exam(
        "Giải phương trình x^2 - 5x + 6 = 0",
        "Bước 1: x^2 - 5x + 6 = 0\nDelta = (-5)^2 - 4.1.6 = 1\n"
        "Bước 2: x = (5 + 1)/2 = 3 hoặc x = (5 - 1)/2 = 2\nVậy x = 2 hoặc x = 3.",
        allow_ai=False,
    )
    assert result["score"] == 10.0
    assert result["max_score"] == 10.0
    assert result["deductions"] == []
    assert result["summary"].startswith("Không phát hiện lỗi")
    assert result["confidence"] == "high"


def test_missing_domain_condition_for_radical_equation():
    result = grade_exam(
        r"Giải phương trình $\sqrt{2x-1} = x-2$",
        "Bước 1: Bình phương hai vế: x^2 - 6x + 5 = 0 <=> x = 1 hoặc x = 5\n"
        "Vậy x = 1 hoặc x = 5.",
        allow_ai=False,
    )
    assert "thieu_dieu_kien_xac_dinh" in _codes(result)
    deduction = _by_code(result)["thieu_dieu_kien_xac_dinh"]
    assert deduction["points"] == 0.25
    assert deduction["rule_id"] == "DOM-02"
    assert "điều kiện" in deduction["evidence"]
    assert deduction["fix"]


def test_correct_radical_solution_with_rejection_gets_full_score():
    result = grade_exam(
        r"Giải phương trình $\sqrt{2x-1} = x-2$",
        "Điều kiện: x ≥ 2.\nBước 1: Bình phương hai vế: x^2 - 6x + 5 = 0 <=> x = 1 hoặc x = 5\n"
        "Bước 2: Thử lại, x = 1 không thỏa x ≥ 2 nên loại.\nVậy x = 5.",
        allow_ai=False,
    )
    assert result["deductions"] == []
    assert result["score"] == 10.0


def test_extraneous_and_missing_domain_for_rational_equation():
    result = grade_exam(
        r"Giải phương trình $\dfrac{x^2-4}{x-2} = 0$",
        "Bước 1: x^2 - 4 = 0 <=> x = 2 hoặc x = -2\nVậy x = 2 hoặc x = -2.",
        allow_ai=False,
    )
    codes = _codes(result)
    assert "thieu_dieu_kien_xac_dinh" in codes
    assert "nghiem_ngoai_lai" in codes
    # FAIL phụ DOM-08 của cùng nghiệm không bị trừ thêm (tránh trừ oan 2 lần).
    assert "ket_qua_khong_hop_le" not in codes
    extraneous = _by_code(result)["nghiem_ngoai_lai"]
    assert extraneous["rule_id"] == "DOM-01"
    assert "2" in extraneous["evidence"]
    assert result["score"] == 9.5


def test_forgot_parameter_boundary_a_equals_zero():
    result = grade_exam(
        "Tìm m để phương trình mx^2 - 2mx + m + 1 = 0 có nghiệm",
        "Bước 1: Xét m ≠ 0, Delta' = m^2 - m(m + 1) = -m.\n"
        "Bước 2: Phương trình có nghiệm khi Delta' >= 0 <=> m <= 0. Vậy m <= 0.",
        allow_ai=False,
    )
    assert _codes(result) == ["quen_truong_hop_a_bang_0"]
    deduction = _by_code(result)["quen_truong_hop_a_bang_0"]
    assert deduction["rule_id"] == "ALG-01"
    assert "a = 0" in deduction["evidence"]
    assert result["score"] == 9.75


def test_parameter_solution_with_a_zero_case_is_not_deducted():
    result = grade_exam(
        "Tìm m để phương trình mx^2 - 2mx + m + 1 = 0 có nghiệm",
        "Bước 1: Xét a = m = 0: phương trình trở thành 1 = 0 (vô nghiệm).\n"
        "Bước 2: Xét m ≠ 0, Delta' = -m. Phương trình có nghiệm khi m < 0.\nVậy m < 0.",
        allow_ai=False,
    )
    assert "quen_truong_hop_a_bang_0" not in _codes(result)


def test_missing_root_is_detected_by_sympy():
    result = grade_exam(
        "Giải phương trình x^2 - 4 = 0",
        "Bước 1: x^2 = 4\nVậy x = 2.",
        allow_ai=False,
    )
    assert _codes(result) == ["ket_luan_thieu_nghiem"]
    deduction = _by_code(result)["ket_luan_thieu_nghiem"]
    assert "-2" in deduction["evidence"]
    assert deduction["rule_id"] == "CMP-01"
    assert result["score"] == 9.75


def test_wrong_final_answer_is_detected():
    result = grade_exam(
        "Giải phương trình 2x + 3 = 7",
        "Bước 1: 2x = 10\nVậy x = 5.",
        allow_ai=False,
    )
    assert "ket_qua_sai" in _codes(result)
    deduction = _by_code(result)["ket_qua_sai"]
    assert "5" in deduction["evidence"]
    assert "2" in deduction["evidence"]


def test_wrong_sign_answer_deducts_wrong_result_and_missing_roots():
    result = grade_exam(
        "Giải phương trình x^2 - 5x + 6 = 0",
        "Bước 1: Delta = 1\nBước 2: x = (-5 ± 1)/2\nVậy x = -2 hoặc x = -3.",
        allow_ai=False,
    )
    codes = _codes(result)
    assert "ket_qua_sai" in codes
    assert "ket_luan_thieu_nghiem" in codes
    assert result["score"] == 9.5


def test_confirmed_step_error_is_deducted():
    result = grade_exam(
        "Giải phương trình 2x + 3 = 7",
        "Bước 1: 2x + 3 = 7\n2x = 4\nBước 2: 2x = 10\nx = 5",
        allow_ai=False,
    )
    assert "buoc_bien_doi_sai" in _codes(result)
    deduction = _by_code(result)["buoc_bien_doi_sai"]
    assert deduction["rule_id"].startswith("STEP-")
    assert deduction["points"] == 0.25
    # Quy tắc "sai trên, dưới bỏ": không trừ thêm lỗi kết luận/kết quả phía dưới.
    assert _codes(result) == ["buoc_bien_doi_sai"]
    assert result["score"] == 9.75


def test_ai_layer_off_by_default_and_explained(monkeypatch):
    monkeypatch.delenv("EXAM_GRADER_AI_ENABLED", raising=False)
    result = grade_exam(
        "Giải phương trình x^2 - 4 = 0",
        "Bước 1: x^2 = 4\nVậy x = 2 hoặc x = -2.",
    )
    assert result["ai_used"] is False
    assert "EXAM_GRADER_AI_ENABLED" in result["ai_note"]
    assert result["score"] == 10.0


def test_ai_issue_requires_verbatim_quote(monkeypatch):
    monkeypatch.setenv("EXAM_GRADER_AI_ENABLED", "1")
    fake = {
        "text": (
            '{"issues": ['
            '{"code": "buoc_bien_doi_sai", "quote": "Delta = 1", "explanation": "Trình bày thiếu bước tính."},'
            '{"code": "ket_qua_sai", "quote": "câu này không có trong bài", "explanation": "Bịa."}'
            '], "steps": [{"index": 1, "verdict": "ok", "note": "ổn"}]}'
        ),
        "provider": "fake",
        "model": "fake-llm",
        "error": "",
    }
    monkeypatch.setattr("app.core.engine.quick_text", lambda *a, **k: fake)
    result = grade_exam(
        "Giải phương trình x^2 - 5x + 6 = 0",
        "Bước 1: Delta = 1\nBước 2: x = 2 hoặc x = 3\nVậy x = 2 hoặc x = 3.",
    )
    assert result["ai_used"] is True
    assert _codes(result) == ["buoc_bien_doi_sai"]
    deduction = _by_code(result)["buoc_bien_doi_sai"]
    assert deduction["source"] == "ai"
    assert "Delta = 1" in deduction["evidence"]
    assert "bỏ 1 góp ý" in result["ai_note"]


def test_split_steps_and_empty_input():
    steps = split_steps("Bước 1: a = 1\nBước 2: a = 2")
    assert [step["index"] for step in steps] == [1, 2]
    assert len(split_steps("dòng 1\ndòng 2\n")) == 2
    with pytest.raises(ValueError):
        grade_exam("", "x = 1", allow_ai=False)
    with pytest.raises(ValueError):
        grade_exam("Giải phương trình x = 1", "   ", allow_ai=False)


def test_conclusion_without_diacritics_still_finds_all_roots():
    # Dạng chữ viết tay / OCR không dấu: "Vay x = 1, x = 5".
    result = grade_exam(
        r"Giải phương trình $\sqrt{2x-1} = x-2$",
        "sqrt(2x-1) = x-2\nBinh phuong 2 ve: 2x - 1 = x^2 - 4x + 4\n"
        "x^2 - 6x + 5 = 0\nx = 1, x = 5\nVay x = 1, x = 5",
        allow_ai=False,
    )
    codes = _codes(result)
    assert "thieu_dieu_kien_xac_dinh" in codes
    assert "nghiem_ngoai_lai" in codes
    assert result["score"] == 9.5


def test_parameter_boundary_ignores_constant_a():
    result = grade_exam(
        "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm phân biệt",
        "Bước 1: Δ = 4 - 4m > 0 ⇔ m < 1.\nVậy m < 1.",
        allow_ai=False,
    )
    assert "quen_truong_hop_a_bang_0" not in _codes(result)


def test_parameter_boundary_uses_correct_a_zero_value():
    question = "Tìm m để phương trình (m-1)x² - 2x + m = 0 có 2 nghiệm phân biệt"
    omitted = grade_exam(
        question,
        "Bước 1: Δ = 4 - 4(m-1)m = -4m² + 4m + 4 > 0.\n"
        "Vậy -0.618 < m < 1.618.",
        allow_ai=False,
    )
    assert "quen_truong_hop_a_bang_0" in _codes(omitted)
    evidence = _by_code(omitted)["quen_truong_hop_a_bang_0"]["evidence"]
    assert "m = 1 thì a = 0" in evidence
    assert "m = 0 thì a = 0" not in evidence

    checked = grade_exam(
        question,
        "Bước 1: Xét m = 1, phương trình trở thành -2x + 1 = 0 (không thỏa).\n"
        "Bước 2: Với m ≠ 1, Δ = -4m² + 4m + 4 > 0.\n"
        "Vậy -0.618 < m < 1 hoặc 1 < m < 1.618.",
        allow_ai=False,
    )
    assert "quen_truong_hop_a_bang_0" not in _codes(checked)
