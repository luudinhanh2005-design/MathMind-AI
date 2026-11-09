"""Test các hàm định dạng của compare_reports."""

import compare_reports


def test_format_percent():
    assert compare_reports._format(0.72, "%") == "72.00%"
    assert compare_reports._format(None, "%") == "-"


def test_delta_percent_and_number():
    assert compare_reports._delta(0.7, 0.8, "%") == "+10.00%"
    assert compare_reports._delta(10, 8, "") == "-2"


def test_arrow_respects_direction():
    assert compare_reports._arrow(0.7, 0.8, True) == "tốt hơn"
    assert compare_reports._arrow(0.7, 0.8, False) == "tệ hơn"
    assert compare_reports._arrow(0.7, 0.7, True) == "="


def test_config_diff_reports_changed_keys():
    old = {"config": {"top_k": 4, "min_score": 0.25}}
    new = {"config": {"top_k": 8, "min_score": 0.25}}
    lines = compare_reports._config_diff(old, new)
    joined = "\n".join(lines)
    assert "top_k" in joined
    assert "min_score" not in joined


def test_config_diff_identical():
    same = {"config": {"top_k": 8}}
    assert "giống nhau" in "\n".join(compare_reports._config_diff(same, dict(same)))
