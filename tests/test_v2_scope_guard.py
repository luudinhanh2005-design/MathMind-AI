"""Unit test cổng phạm vi toán (thuần Python, không gọi LLM)."""

from __future__ import annotations

import pytest

from ai_engine.guardrails.scope import (
    MATH,
    NEEDS_CLARIFICATION,
    NON_MATH,
    build_blocked_payload,
    classify_scope,
)


@pytest.mark.parametrize(
    "question",
    [
        "Giải phương trình x^2 - 5x + 6 = 0",
        "1 + 1 = ?",
        "Tính diện tích hình tròn bán kính 3 cm",
        "Cho tam giác ABC vuông tại A, AB=3, AC=4. Tính BC",
        "Giải thích định lý Pythagoras",
        "x² - 5x + 6 = 0",
        "2x + 3 = 7",
        "Hai cộng ba bằng mấy?",
        "Tìm số nguyên tố nhỏ nhất lớn hơn 10",
        "Tính chu vi hình chữ nhật dài 8 rộng 5",
        "Solve x^2 = 4",
        "Calculate the area of a circle with radius 3",
        "What is the 100th term of the arithmetic sequence 6, 10, 14, 18, ...?",
        "How many edges does a hexagonal prism have?",
        "Determine the number of ways to arrange the letters of the word NINE.",
        "What is the least common multiple of the first ten positive integers?",
    ],
)
def test_math_questions_pass(question):
    assert classify_scope(question).intent == MATH


@pytest.mark.parametrize(
    "question",
    [
        "Viết bài thơ về mùa thu",
        "Thời tiết Hà Nội hôm nay?",
        "Kể tên các hành tinh trong hệ Mặt Trời",
        "Cách nấu phở",
        "Ai là tổng thống Mỹ?",
        "Kể chuyện cười",
        "What is the capital of France?",
        "Tell me about the history of Vietnam",
        "Can you write code for a calculator?",
        "Hello",
        "Cảm ơn bạn",
    ],
)
def test_non_math_questions_blocked(question):
    assert classify_scope(question).intent == NON_MATH


@pytest.mark.parametrize(
    "question",
    [
        "Kiểm tra lời giải của tôi",
        "Giải giúp tôi",
        "Giải bài này với",
        "Tạo bài tập tương tự",
        "Giải phương trình bậc hai",
        "Cho tôi một bài toán",
        "Làm giúp tôi bài này",
        "Bạn khỏe không?",
    ],
)
def test_missing_context_asks_for_clarification(question):
    assert classify_scope(question).intent == NEEDS_CLARIFICATION


def test_bug_check_my_solution_does_not_guess_problem():
    """Bug thật: 'Kiểm tra lời giải của tôi' từng làm model tự bịa phương trình."""
    decision = classify_scope("Kiểm tra lời giải của tôi")
    assert decision.intent == NEEDS_CLARIFICATION
    assert decision.category == "request_only"
    assert "đề" in decision.message.lower()


def test_bug_short_request_does_not_guess_problem():
    decision = classify_scope("Giải giúp tôi")
    assert decision.intent == NEEDS_CLARIFICATION
    assert decision.category == "request_only"


def test_non_math_payload_is_ui_safe():
    question = "Viết bài thơ về mùa thu"
    decision = classify_scope(question)
    payload = build_blocked_payload(question, decision, latency=0.001)
    assert payload["provider"] == "scope_guard"
    assert payload["verification"] is None
    assert payload["fallback_used"] is False
    assert payload["cloud_confirmation_required"] is False
    assert payload["execution_status"] == "out_of_scope"
    assert payload["scope"]["intent"] == NON_MATH
    assert payload["evaluation"]["status"] == "out_of_scope"


def test_needs_clarification_payload_status():
    question = "Kiểm tra lời giải của tôi"
    decision = classify_scope(question)
    payload = build_blocked_payload(question, decision)
    assert payload["execution_status"] == "needs_clarification"
    assert payload["scope"]["intent"] == NEEDS_CLARIFICATION
    assert payload["evaluation"]["status"] == "needs_clarification"
