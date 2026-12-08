"""Test bộ đánh giá câu trả lời (không gọi LLM)."""

from __future__ import annotations

from ai_engine.verification import answer_evaluator as evaluator


def _long_answer():
    return (
        "Bước 1: Áp dụng công thức.\n"
        "Bước 2: Thay số 8 * 5 = 40.\n"
        "Bước 3: Kết luận. \\boxed{40}"
    )


def test_pass_with_verified_answer():
    result = evaluator.evaluate(
        question="8*5?",
        answer=_long_answer(),
        final_answer="40",
        verification={"status": "verified"},
    )
    assert result.status == evaluator.PASS
    assert result.needs_cloud is False


def test_empty_answer_failed():
    result = evaluator.evaluate(question="q", answer="", final_answer="")
    assert result.status == evaluator.FAILED
    assert result.score == 0.0


def test_truncated_requests_retry_then_cloud():
    first = evaluator.evaluate(
        question="q",
        answer=_long_answer(),
        final_answer="40",
        truncated=True,
        retry_count=0,
        max_retries=1,
    )
    assert first.status == evaluator.NEED_RETRY
    second = evaluator.evaluate(
        question="q",
        answer=_long_answer(),
        final_answer="40",
        truncated=True,
        retry_count=1,
        max_retries=1,
    )
    assert second.status == evaluator.NEED_CLOUD_FALLBACK


def test_verification_failed_triggers_cloud():
    result = evaluator.evaluate(
        question="x+1=2",
        answer=_long_answer(),
        final_answer="3",
        verification={"status": "failed"},
        retry_count=5,
        max_retries=1,
    )
    assert result.status == evaluator.NEED_CLOUD_FALLBACK


def test_missing_final_answer_retries():
    result = evaluator.evaluate(
        question="q",
        answer="Một đoạn lời giải dài nhưng không có hộp đáp án.",
        final_answer="",
        retry_count=0,
        max_retries=1,
    )
    assert result.status == evaluator.NEED_RETRY


def test_answer_only_is_flagged():
    result = evaluator.evaluate(
        question="Tính 2+2",
        answer="4",
        final_answer="4",
        retry_count=1,
        max_retries=1,
    )
    assert result.status == evaluator.NEED_CLOUD_FALLBACK


def test_unverified_word_problem_long_answer_passes():
    result = evaluator.evaluate(
        question="Một hình chữ nhật dài 8 rộng 5, tính diện tích?",
        answer=(
            "Diện tích hình chữ nhật bằng tích chiều dài và chiều rộng. "
            "Ta có 8 nhân 5 bằng 40. Vậy diện tích là 40 xăng-ti-mét vuông."
            " \\boxed{40}"
        ),
        final_answer="40",
        verification={"status": "unverified"},
    )
    assert result.status == evaluator.PASS


def test_tool_verified_consistent_answer_passes():
    result = evaluator.evaluate(
        question="Tính đạo hàm của x^2",
        answer="Áp dụng quy tắc lũy thừa. \\boxed{2x}",
        final_answer="2*x",
        verification={"status": "unverified"},
        tool_result={"answer": "2*x", "certain": True},
        retry_count=5,
        max_retries=1,
    )
    assert result.status == evaluator.PASS
    assert result.tool_verified is True


def test_cloud_answer_rejected_when_sympy_fails():
    result = evaluator.evaluate_cloud(
        question="x+1=2",
        answer=_long_answer(),
        final_answer="5",
        verification={"status": "failed"},
    )
    assert result.status == evaluator.FAILED
    assert result.needs_cloud is False
