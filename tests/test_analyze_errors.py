"""Test phân tích câu sai."""

import pandas as pd

import analyze_errors


def test_failure_reason_truncated():
    row = pd.Series({"prediction": "", "reference": "1", "truncated": True})
    assert analyze_errors.failure_reason(row) == "output bị cắt token"


def test_failure_reason_empty_prediction():
    row = pd.Series({"prediction": "", "reference": "1", "truncated": False})
    assert analyze_errors.failure_reason(row) == "không trích được đáp án"


def test_failure_reason_word_problem():
    row = pd.Series({"prediction": "65", "reference": "65 vé", "truncated": False})
    assert "bài chữ" in analyze_errors.failure_reason(row)


def test_failure_reason_math_content():
    row = pd.Series({"prediction": "4", "reference": "5", "truncated": False})
    assert analyze_errors.failure_reason(row) == "sai nội dung toán"


def test_summarize_counts_wrong():
    frame = pd.DataFrame(
        [
            {"id": 1, "correct": True, "error": "", "truncated": False},
            {"id": 2, "correct": False, "error": "", "truncated": False},
            {"id": 3, "correct": "False", "error": "", "truncated": True},
            {"id": 4, "correct": False, "error": "timeout", "truncated": False},
        ]
    )
    summary = analyze_errors.summarize(frame)
    assert summary["evaluated"] == 3
    assert summary["wrong"] == 2
    assert set(summary["wrong_frame"]["id"]) == {2, 3}
