"""Test ngân hàng câu hỏi, token và chấm điểm luyện tập (không gọi LLM)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.practice_grading import (  # noqa: E402
    deterministic_grade,
    extract_final_answer,
    normalize_boolean,
    normalize_choice,
)
from app.services.question_bank import (  # noqa: E402
    bank_size,
    make_options,
    make_true_false,
    normalize_topic,
    sample_question,
    topic_names,
)
from app.services.question_token import (  # noqa: E402
    QuestionTokenError,
    decode_question,
    encode_question,
)


# ---------------------------------------------------------------------------
# Token
# ---------------------------------------------------------------------------
def test_token_roundtrip():
    payload = {"q": "x^2 = 4", "a": "2", "y": "tu_luan", "h": "abc"}
    token = encode_question(payload)
    decoded = decode_question(token)
    assert decoded["q"] == "x^2 = 4"
    assert decoded["a"] == "2"


def test_token_rejects_tampering():
    token = encode_question({"q": "1+1", "a": "2"})
    body, signature = token.rsplit(".", 1)
    tampered = f"{body[:-2]}xx.{signature}"
    with pytest.raises(QuestionTokenError):
        decode_question(tampered)


def test_token_rejects_expired():
    token = encode_question({"q": "1+1", "a": "2"}, ttl_seconds=-1)
    with pytest.raises(QuestionTokenError):
        decode_question(token)


def test_token_rejects_garbage():
    with pytest.raises(QuestionTokenError):
        decode_question("not-a-token")


# ---------------------------------------------------------------------------
# Chấm điểm
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("2", True),
        (" 2 ", True),
        ("$2$", True),
        ("x = 2", True),
        ("Vậy x = 2", True),
        ("Vậy nghiệm là x = 2.", True),
        ("3", False),
    ],
)
def test_grade_essay_numeric(answer, expected):
    assert deterministic_grade("tu_luan", answer, "2") is expected


def test_grade_essay_fraction_and_equivalent_forms():
    assert deterministic_grade("tu_luan", "0.5", "\\frac{1}{2}") is True
    assert deterministic_grade("tu_luan", "1/2", "\\frac{1}{2}") is True
    assert deterministic_grade("tu_luan", "\\frac{2}{4}", "\\frac{1}{2}") is True


def test_grade_essay_boxed():
    text = "Ta có $x^2=4$ nên $x=2$.\n\n\\boxed{2}"
    assert extract_final_answer(text) == "2"
    assert deterministic_grade("tu_luan", text, "2") is True


def test_grade_essay_unclear_returns_none():
    # Lời giải dài, không trích được đáp án cuối -> để LLM quyết định.
    text = "Giả sử phương trình có nghiệm, ta xét delta và biện luận theo m tham số."
    assert deterministic_grade("tu_luan", text, "2") is None


def test_grade_multiple_choice():
    options = [{"id": "A", "text": "1"}, {"id": "B", "text": "2"}]
    assert deterministic_grade("trac_nghiem", "B", "B", options) is True
    assert deterministic_grade("trac_nghiem", "b", "B", options) is True
    assert deterministic_grade("trac_nghiem", "A", "B", options) is False
    assert normalize_choice("B. $x=2$") == "B"
    assert normalize_choice("không rõ", options) is None


def test_grade_true_false():
    assert deterministic_grade("dung_sai", "Đúng", "true") is True
    assert deterministic_grade("dung_sai", "sai", "true") is False
    assert normalize_boolean("Đúng.") is True
    assert normalize_boolean("không đúng") is False
    assert normalize_boolean("???") is None


# ---------------------------------------------------------------------------
# Ngân hàng câu hỏi
# ---------------------------------------------------------------------------
def test_bank_loaded():
    assert bank_size() > 5000, "ngân hàng phải có hàng nghìn câu"
    topics = topic_names()
    assert "Đại số" in topics
    assert "Hình học" in topics


def test_topic_aliases():
    assert normalize_topic("Xác suất") == "Tổ hợp & Xác suất"
    assert normalize_topic("Tổ hợp") == "Tổ hợp & Xác suất"
    assert normalize_topic("Lượng giác") == "Lượng giác & Giải tích"
    assert normalize_topic("Đại số") == "Đại số"


def test_sample_respects_exclusion():
    first = sample_question("Đại số", "Trung bình")
    assert first is not None
    second = sample_question("Đại số", "Trung bình", exclude={first.hash})
    assert second is not None
    assert second.hash != first.hash


def test_make_options_four_unique():
    question = sample_question("Đại số", "Trung bình")
    assert question is not None
    result = make_options(question)
    assert result is not None
    options, correct_id = result
    assert len(options) == 4
    assert {option["id"] for option in options} == {"A", "B", "C", "D"}
    texts = [option["text"] for option in options]
    assert len(set(texts)) == 4
    chosen = next(option for option in options if option["id"] == correct_id)
    assert chosen["text"] == question.answer


def test_make_true_false_has_boolean_answer():
    question = sample_question("Hình học", "Dễ")
    assert question is not None
    statement, answer = make_true_false(question)
    assert answer in {"true", "false"}
    assert question.question in statement
