"""Test Pha 2.3: quy đổi đơn vị và tích hợp tập nghiệm vào compare_answers."""

from __future__ import annotations

import answer_equivalence as ae


def test_unit_conversion_cm_to_m():
    result = ae.compare_answers("40 cm", "0.4 m")
    assert result["verdict"] == ae.VERDICT_PASS
    assert result["method"] == "unit_conversion"


def test_unit_conversion_km_to_m():
    result = ae.compare_answers("1 km", "1000 m")
    assert result["verdict"] == ae.VERDICT_PASS
    assert result["method"] == "unit_conversion"


def test_unit_same_class_different_value_fails():
    result = ae.compare_answers("40 cm", "40 m")
    assert result["verdict"] == ae.VERDICT_FAIL


def test_unit_area_vs_length_fails():
    result = ae.compare_answers(r"40 \text{ cm}", r"40 \text{ cm}^2")
    assert result["verdict"] == ae.VERDICT_FAIL


def test_unit_angle_vs_length_fails():
    result = ae.compare_answers(r"80^\circ", "80 cm")
    assert result["verdict"] == ae.VERDICT_FAIL


def test_unitless_still_allowed():
    result = ae.compare_answers("40", "40 cm")
    assert result["verdict"] == ae.VERDICT_PASS


def test_set_interval_disabled_by_default():
    result = ae.compare_answers("(1; 2)", "1 < x < 2")
    assert result["verdict"] == ae.VERDICT_UNPARSEABLE


def test_set_interval_enabled_pass(monkeypatch):
    monkeypatch.setattr(ae, "ANSWER_SETS_ENABLED", True)
    result = ae.compare_answers("(1; 2)", "1 < x < 2")
    assert result["verdict"] == ae.VERDICT_PASS
    assert result["method"] == "set_interval"


def test_set_interval_enabled_fail(monkeypatch):
    monkeypatch.setattr(ae, "ANSWER_SETS_ENABLED", True)
    result = ae.compare_answers("[1; 2]", "(1; 2)")
    assert result["verdict"] == ae.VERDICT_FAIL
    assert result["method"] == "set_interval"


def test_set_interval_enabled_union(monkeypatch):
    monkeypatch.setattr(ae, "ANSWER_SETS_ENABLED", True)
    result = ae.compare_answers(
        "(-∞; 1] ∪ (3; +∞)", "x ≤ 1 hoặc x > 3"
    )
    assert result["verdict"] == ae.VERDICT_PASS
