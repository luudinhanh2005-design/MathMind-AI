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
    points_by_code = {rule["code"]: float(rule["points"]) for rule in rubric["rules"]}
    # Trọng số trừ điểm theo từng ý, không còn trừ đều 0,25.
    assert points_by_code["ket_qua_sai"] == 1.0
    assert points_by_code["buoc_bien_doi_sai"] == 0.5
    assert points_by_code["ket_luan_thieu_nghiem"] == 0.5
    assert points_by_code["thieu_dieu_kien_xac_dinh"] == 0.25
    for rule in rubric["rules"]:
        assert rule["label"] and rule["fix"]
        assert float(rule["points"]) >= 0.25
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
    assert extraneous["points"] == 0.5
    assert result["score"] == 9.25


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
    assert result["score"] == 9.5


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
    assert result["score"] == 9.5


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
    assert result["score"] == 8.5


def test_confirmed_step_error_is_deducted():
    result = grade_exam(
        "Giải phương trình 2x + 3 = 7",
        "Bước 1: 2x + 3 = 7\n2x = 4\nBước 2: 2x = 10\nx = 5",
        allow_ai=False,
    )
    assert "buoc_bien_doi_sai" in _codes(result)
    deduction = _by_code(result)["buoc_bien_doi_sai"]
    assert deduction["rule_id"].startswith("STEP-")
    assert deduction["points"] == 0.5
    # Quy tắc "sai trên, dưới bỏ": không trừ thêm lỗi kết luận/kết quả phía dưới.
    assert _codes(result) == ["buoc_bien_doi_sai"]
    assert result["score"] == 9.5


def test_ai_layer_off_by_default_and_explained(monkeypatch):
    monkeypatch.delenv("EXAM_GRADER_AI_ENABLED", raising=False)
    result = grade_exam(
        "Giải phương trình x^2 - 4 = 0",
        "Bước 1: x^2 = 4\nVậy x = 2 hoặc x = -2.",
    )
    assert result["ai_used"] is False
    assert "AI" in result["ai_note"]
    assert "EXAM_GRADER_AI_ENABLED" not in result["ai_note"]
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
    assert result["score"] == 9.25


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


SOLID_QUESTION = (
    r"Cho hình chóp $S.ABC$ có đáy $ABC$ là tam giác đều cạnh $a$. "
    r"Cạnh bên $SA$ vuông góc với mặt phẳng đáy $(ABC)$ và góc giữa đường thẳng $SB$ "
    r"với mặt phẳng đáy $(ABC)$ bằng $60^\circ$. "
    r"Tính thể tích $V$ của khối chóp $S.ABC$ theo $a$."
)

SOLID_WRONG_SOLUTION = r"""Bước 1: Xác định đường cao
SA vuông góc với (ABC), góc giữa SB và (ABC) là 60 độ.
Bước 2: Tính độ dài đường cao SA
Trong tam giác vuông SAB: $SA = AB \cdot \tan 60^\circ = a\sqrt{3}$.
Viết nhầm thành $SA = 3a$.
Bước 3: Tính diện tích đáy
$S_{ABC} = \frac{a^2\sqrt{3}}{4}$.
Bước 4: Tính thể tích
$V_{S.ABC} = \frac{1}{3} \cdot \frac{a^2\sqrt{3}}{4} \cdot 3a = \frac{a^3\sqrt{3}}{4}$."""

SOLID_CORRECT_SOLUTION = r"""Bước 1: Xác định đường cao
SA vuông góc với (ABC), góc giữa SB và (ABC) là 60 độ.
Bước 2: Tính độ dài đường cao SA
$SA = AB \cdot \tan 60^\circ = a\sqrt{3}$.
Bước 3: Tính diện tích đáy
$S_{ABC} = \frac{a^2\sqrt{3}}{4}$.
Bước 4: Tính thể tích
$V_{S.ABC} = \frac{1}{3} \cdot \frac{a^2\sqrt{3}}{4} \cdot a\sqrt{3} = \frac{a^3}{4}$."""


def test_solid_wrong_height_is_detected():
    result = grade_exam(SOLID_QUESTION, SOLID_WRONG_SOLUTION, allow_ai=False)
    codes = _codes(result)
    assert codes == ["buoc_bien_doi_sai"]
    deduction = _by_code(result)["buoc_bien_doi_sai"]
    assert deduction["rule_id"] == "STEP-10"
    assert "SA = 3a" in deduction["evidence"]
    assert "√3·a" in deduction["evidence"]
    assert deduction["step_index"] == 2
    assert result["score"] == 9.5


def test_solid_correct_solution_gets_full_score():
    result = grade_exam(SOLID_QUESTION, SOLID_CORRECT_SOLUTION, allow_ai=False)
    assert result["deductions"] == []
    assert result["score"] == 10.0
    assert result["machine_checks"] >= 2


def test_solid_wrong_height_detected_with_ocr_latex_angle():
    # Đề lấy từ OCR có thể ghi $60^{\circ}$, $60^o$ hoặc 60 độ.
    for suffix in (r"$60^{\circ}$", r"$60^o$", "60 độ", "$60°$"):
        question = (
            r"Cho hình chóp $S.ABC$ có đáy $ABC$ là tam giác đều cạnh $a$. "
            r"Cạnh bên $SA$ vuông góc với mặt phẳng đáy $(ABC)$ và góc giữa đường thẳng $SB$ "
            r"với mặt phẳng đáy $(ABC)$ bằng " + suffix + r". "
            r"Tính thể tích $V$ của khối chóp $S.ABC$ theo $a$."
        )
        result = grade_exam(question, SOLID_WRONG_SOLUTION, allow_ai=False)
        assert _codes(result) == ["buoc_bien_doi_sai"], suffix
        assert _by_code(result)["buoc_bien_doi_sai"]["rule_id"] == "STEP-10", suffix
        assert result["score"] == 9.5, suffix


# Lời giải đúng SA, đúng V nhưng nhảy cóc (không tính S_ABC, không thay vào
# công thức V); văn bản bị dán dính chữ nên mất xuống dòng giữa các bước.
SOLID_NO_STEPS_SOLUTION = (
    "ách giải từng bướcBước 1: Xác định đường cao của hình chóp"
    r"Theo đề bài, $SA \perp (ABC)$ nên $SA$ chính là chiều cao $h$ của hình chóp $S.ABC$."
    r"Vì $SA \perp (ABC)$ nên hình chiếu vuông góc của $SB$ lên mặt phẳng $(ABC)$ là $AB$."
    r"Do đó, góc giữa $SB$ và $(ABC)$ là góc $\widehat{SBA} = 60^\circ$."
    r"Bước 2: Tính độ dài đường cao $SA$"
    r"Xét tam giác $SAB$ vuông tại $A$ (vì $SA \perp AB$), ta có:"
    r"$$\tan(\widehat{SBA}) = \frac{SA}{AB}$$"
    r"Suy ra:"
    r"$$SA = AB \cdot \tan 60^\circ = a \cdot \sqrt{3} = a\sqrt{3}$$. "
    r"Kết luận: Thể tích của khối chóp $S.ABC$ là $V = \frac{a^3}{4}$."
)


def test_solid_missing_volume_steps_is_detected():
    result = grade_exam(SOLID_QUESTION, SOLID_NO_STEPS_SOLUTION, allow_ai=False)
    assert _codes(result) == ["thieu_buoc_trung_gian"]
    deduction = _by_code(result)["thieu_buoc_trung_gian"]
    assert deduction["rule_id"] == "STEP-11"
    assert "Thiếu bước tính thể tích" in deduction["evidence"]
    assert result["score"] == 9.75


def test_split_steps_handles_glued_text():
    steps = split_steps(SOLID_NO_STEPS_SOLUTION)
    assert len(steps) == 2
    assert steps[0]["text"].startswith("Bước 1:")
    assert steps[1]["text"].startswith("Bước 2:")


# Đề ghi ký hiệu vuông góc (⊥ / \perp) thay vì chữ "vuông góc".
SOLID_SYMBOL_QUESTION = (
    r"Cho hình chóp $S.ABC$ có đáy $ABC$ là tam giác đều cạnh $a$. "
    r"Biết $SA \perp (ABC)$ và góc giữa $SB$ với mặt phẳng đáy $(ABC)$ bằng $60^\circ$. "
    r"Tính thể tích khối chóp $S.ABC$."
)

SOLID_CHAIN_SOLUTION = (
    r"Bước 1: Do $SA \perp (ABC)$ nên $\widehat{SBA} = 60^\circ$. "
    r"Xét tam giác $SAB$ vuông tại $A$: $SA = AB \cdot \tan 60^\circ = a\sqrt{3}$. "
    r"Bước 2: $S_{ABC} = \frac{a^2\sqrt{3}}{4}$. "
    r"$V = \frac{1}{3} \cdot S_{ABC} \cdot SA = \frac{a^3}{4}$. "
    r"Kết luận: $V = \frac{a^3}{4}$."
)


def test_solid_result_is_checked_with_perpendicular_symbol():
    correct = grade_exam(SOLID_SYMBOL_QUESTION, SOLID_CHAIN_SOLUTION, allow_ai=False)
    assert correct["deductions"] == []
    assert correct["score"] == 10.0
    assert correct["machine_checks"] >= 1

    wrong = grade_exam(
        SOLID_SYMBOL_QUESTION,
        SOLID_CHAIN_SOLUTION.replace(r"\frac{a^3}{4}", r"\frac{a^3}{2}"),
        allow_ai=False,
    )
    assert _codes(wrong) == ["ket_qua_sai"]
    deduction = _by_code(wrong)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-10"
    assert "Bước tính thể tích sai" in deduction["evidence"]
    assert wrong["score"] == 9.0


SOLID_WRONG_VOLUME_SOLUTION = (
    r"Bước 1: $SA = AB \cdot \tan 60^\circ = a\sqrt{3}$. "
    r"Bước 2: $S_{ABC} = \frac{a^2\sqrt{3}}{4}$. "
    r"$V = \frac{1}{3} \cdot S_{ABC} \cdot SA = \frac{a^3}{2}$. "
    r"Kết luận: $V = \frac{a^3}{2}$."
)


def test_solid_wrong_volume_is_detected_as_wrong_result():
    result = grade_exam(
        SOLID_SYMBOL_QUESTION, SOLID_WRONG_VOLUME_SOLUTION, allow_ai=False
    )
    assert _codes(result) == ["ket_qua_sai"]
    deduction = _by_code(result)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-10"
    assert "Bước tính thể tích sai" in deduction["evidence"]
    assert "SA sai" not in deduction["evidence"]
    assert result["score"] == 9.0
    assert result["confidence"] != "low"


CONE_QUESTION = (
    r"Cho hình nón có bán kính đáy $r = 3\,\text{cm}$ và góc ở đỉnh bằng $60^\circ$. "
    r"Tính diện tích xung quanh của hình nón."
)

CONE_WRONG_SOLUTION = (
    r"Bước 1: Góc ở đỉnh bằng $60^\circ$ nên nửa góc ở đỉnh là "
    r"$\widehat{OSA} = 60^\circ$. "
    r"Bước 2: $\sin(\widehat{OSA}) = \frac{SA}{OA} \implies "
    r"SA = OA \cdot \sin 60^\circ = 3 \cdot \frac{\sqrt{3}}{2} = \frac{3\sqrt{3}}{2}$. "
    r"Bước 3: $S_{xq} = 2\pi \cdot 3 \cdot \frac{3\sqrt{3}}{2} = 9\pi\sqrt{3}$ "
    r"\text{ (cm}^2\text{)}."
)

CONE_CORRECT_SOLUTION = (
    r"Bước 1: Nửa góc ở đỉnh $\widehat{OSA} = 30^\circ$. "
    r"Bước 2: $l = \frac{r}{\sin 30^\circ} = \frac{3}{1/2} = 6$. "
    r"Bước 3: $S_{xq} = \pi r l = \pi \cdot 3 \cdot 6 = 18\pi$ (cm$^2$)."
)


def test_cone_wrong_lateral_area_is_detected():
    result = grade_exam(CONE_QUESTION, CONE_WRONG_SOLUTION, allow_ai=False)
    assert _codes(result) == ["ket_qua_sai"]
    deduction = _by_code(result)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-12"
    assert "diện tích xung quanh sai" in deduction["evidence"]
    assert "18π" in deduction["evidence"]
    assert result["score"] == 9.0
    assert result["confidence"] != "low"


def test_cone_correct_solution_gets_full_score():
    result = grade_exam(CONE_QUESTION, CONE_CORRECT_SOLUTION, allow_ai=False)
    assert result["deductions"] == []
    assert result["score"] == 10.0


# Lời giải đúng có dòng tỉ số lượng giác "\sin 30^\circ = OA/SA" — không được
# báo nhầm thành "chia hai vế cho biểu thức chứa ẩn SA".
def test_geometry_ratio_line_is_not_flagged_as_dividing_by_variable():
    solution = (
        r"Bước 1: Nửa góc ở đỉnh $\widehat{OSA} = 30^\circ$. "
        r"Bước 2: $\sin 30^\circ = \frac{OA}{SA} \implies "
        r"SA = \frac{OA}{\sin 30^\circ} = \frac{3}{1/2} = 6$. "
        r"Bước 3: $S_{xq} = \pi r l = \pi \cdot 3 \cdot 6 = 18\pi$ (cm$^2$)."
    )
    result = grade_exam(CONE_QUESTION, solution, allow_ai=False)
    assert "buoc_bien_doi_sai" not in _codes(result)
    assert result["deductions"] == []
    assert result["score"] == 10.0
    assert result["graded"] is True


CYLINDER_QUESTION = (
    r"Cho hình trụ có bán kính đáy $r = 3\,\text{cm}$ và chiều cao $h = 4\,\text{cm}$. "
    r"Tính diện tích xung quanh của hình trụ."
)


def test_cylinder_wrong_lateral_area_is_detected():
    wrong = grade_exam(
        CYLINDER_QUESTION,
        r"Bước 1: $S_{xq} = 2\pi r h = 2\pi \cdot 3 \cdot 4 = 12\pi$ (cm$^2$).",
        allow_ai=False,
    )
    assert _codes(wrong) == ["ket_qua_sai"]
    deduction = _by_code(wrong)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-13"
    assert "24π" in deduction["evidence"]
    assert wrong["score"] == 9.0
    assert wrong["graded"] is True

    correct = grade_exam(
        CYLINDER_QUESTION,
        r"Bước 1: $S_{xq} = 2\pi r h = 2\pi \cdot 3 \cdot 4 = 24\pi$ (cm$^2$).",
        allow_ai=False,
    )
    assert correct["deductions"] == []
    assert correct["score"] == 10.0


SPHERE_QUESTION = (
    r"Cho hình cầu có bán kính $r = 2\,\text{cm}$. Tính diện tích mặt cầu."
)


def test_sphere_wrong_surface_area_is_detected():
    wrong = grade_exam(
        SPHERE_QUESTION,
        r"Bước 1: $S = 4\pi r^2 = 4\pi \cdot 2^2 = 8\pi$ (cm$^2$).",
        allow_ai=False,
    )
    assert _codes(wrong) == ["ket_qua_sai"]
    deduction = _by_code(wrong)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-14"
    assert "16π" in deduction["evidence"]
    assert wrong["score"] == 9.0

    correct = grade_exam(
        SPHERE_QUESTION,
        r"Bước 1: $S = 4\pi r^2 = 4\pi \cdot 2^2 = 16\pi$ (cm$^2$).",
        allow_ai=False,
    )
    assert correct["deductions"] == []
    assert correct["score"] == 10.0


FUNCTION_QUESTION = r"Cho hàm số $y = x^2 - 3x + 2$. Tính $f(2)$."


def test_function_value_is_detected_when_wrong():
    wrong = grade_exam(
        FUNCTION_QUESTION,
        r"Bước 1: $f(2) = 2^2 - 3 \cdot 2 + 2 = 2$.",
        allow_ai=False,
    )
    assert _codes(wrong) == ["ket_qua_sai"]
    deduction = _by_code(wrong)["ket_qua_sai"]
    assert deduction["rule_id"] == "STEP-15"
    assert wrong["score"] == 9.0

    correct = grade_exam(
        FUNCTION_QUESTION,
        r"Bước 1: $f(2) = 2^2 - 3 \cdot 2 + 2 = 0$.",
        allow_ai=False,
    )
    assert correct["deductions"] == []
    assert correct["score"] == 10.0


def test_function_minimum_value_is_checked():
    question = r"Tìm giá trị nhỏ nhất của hàm số $y = x^2 - 4x + 3$."
    wrong = grade_exam(question, r"Bước 1: $GTNN = 0$.", allow_ai=False)
    assert _codes(wrong) == ["ket_qua_sai"]
    assert _by_code(wrong)["ket_qua_sai"]["rule_id"] == "STEP-15"
    correct = grade_exam(question, r"Bước 1: $GTNN = -1$.", allow_ai=False)
    assert correct["deductions"] == []
    assert correct["graded"] is True


def test_unsupported_topic_is_marked_not_graded():
    result = grade_exam(
        "Cho hình lập phương ABCD.A'B'C'D' cạnh a. Tính thể tích khối lập phương.",
        r"Bước 1: $V = a^3$.",
        allow_ai=False,
    )
    assert result["graded"] is False
    assert result["score"] == 0.0
    assert result["confidence"] == "low"
    assert "Chưa chấm được" in result["summary"]
    assert any("Chưa chấm được" in item for item in result["needs_review"])
