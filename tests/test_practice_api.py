"""Test API luyện tập (TestClient + SQLite tạm, không gọi LLM)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import get_current_user, get_current_user_optional, get_db  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.question_token import decode_question  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)

session = TestingSession()
Base.metadata.create_all(bind=engine)

user = User(
    id=1,
    email="practice-test@example.com",
    username="practice-test",
    hashed_password="x",
    is_active=True,
    is_superuser=False,
)
session.add(user)
session.commit()


def _get_db_override():
    yield session


def _current_user_override():
    return session.get(User, 1)


app.dependency_overrides[get_db] = _get_db_override
app.dependency_overrides[get_current_user] = _current_user_override
app.dependency_overrides[get_current_user_optional] = _current_user_override

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_attempts():
    from app.models.practice import PracticeAttempt

    session.query(PracticeAttempt).delete()
    session.commit()
    yield


def _generate(question_type: str, topic: str = "Đại số", difficulty: str = "Trung bình") -> dict:
    response = client.post(
        "/api/practice/generate",
        params={
            "topic": topic,
            "difficulty": difficulty,
            "question_type": question_type,
            "session_id": "test-session",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _answer_of(question_id: str) -> dict:
    return decode_question(question_id)


def test_topics_endpoint():
    response = client.get("/api/practice/topics")
    assert response.status_code == 200
    data = response.json()
    assert "Đại số" in data["topics"]
    assert data["bank_size"] > 5000
    assert {item["id"] for item in data["types"]} == {"tu_luan", "trac_nghiem", "dung_sai"}


def test_generate_does_not_leak_answer():
    data = _generate("tu_luan")
    assert data["source"] == "bank"
    assert data["verified"] is True
    assert data["question"]
    assert data["question_id"]
    answer = _answer_of(data["question_id"])["a"]
    # Đáp án thật không được xuất hiện dưới dạng trường rõ ràng trong response.
    assert "answer" not in data
    assert answer


def test_grade_correct_and_xp_once():
    data = _generate("tu_luan")
    answer = _answer_of(data["question_id"])["a"]

    first = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": answer, "time_spent_ms": 5000},
    )
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["is_correct"] is True
    assert first_body["xp_awarded"] == 30
    assert first_body["score"] == 10
    assert first_body["source"] == "deterministic"

    # Nộp lại cùng câu: vẫn chấm đúng nhưng không cộng XP lần nữa.
    second = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": answer},
    )
    assert second.status_code == 200
    assert second.json()["xp_awarded"] == 0


def test_grade_wrong_essay():
    data = _generate("tu_luan")
    correct = _answer_of(data["question_id"])["a"]
    wrong = "999999" if correct != "999999" else "888888"
    response = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": wrong},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["is_correct"] is False
    assert body["correct_answer"] == correct
    assert body["solution"]


def test_multiple_choice_flow():
    data = _generate("trac_nghiem")
    assert len(data["options"]) == 4
    correct_id = _answer_of(data["question_id"])["a"]
    assert correct_id in {"A", "B", "C", "D"}

    wrong_id = next(option["id"] for option in data["options"] if option["id"] != correct_id)
    wrong = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": wrong_id},
    )
    assert wrong.json()["is_correct"] is False

    right = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": correct_id},
    )
    assert right.json()["is_correct"] is True


def test_true_false_flow():
    data = _generate("dung_sai")
    assert data["options"] == []
    correct = _answer_of(data["question_id"])["a"]
    assert correct in {"true", "false"}
    given = "Đúng" if correct == "true" else "Sai"
    response = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": given},
    )
    assert response.json()["is_correct"] is True


def test_invalid_token_returns_400():
    response = client.post(
        "/api/practice/grade",
        json={"question_id": "abc.def", "answer": "1"},
    )
    assert response.status_code == 400


def test_stats_and_history():
    for _ in range(3):
        data = _generate("tu_luan")
        correct = _answer_of(data["question_id"])["a"]
        client.post(
            "/api/practice/grade",
            json={"question_id": data["question_id"], "answer": correct},
        )

    stats = client.get("/api/practice/stats")
    assert stats.status_code == 200
    body = stats.json()
    assert body["total_attempts"] == 3
    assert body["correct_attempts"] == 3
    assert body["accuracy_percent"] == 100.0
    assert body["by_topic"][0]["label"] == "Đại số"
    assert len(body["last7"]) == 7

    history = client.get("/api/practice/history", params={"limit": 10})
    assert history.status_code == 200
    assert len(history.json()) == 3


def test_today_suggestions_pick_weakest_topic():
    from app.models.practice import PracticeAttempt

    session.add_all(
        [
            PracticeAttempt(
                user_id=1,
                topic="Đại số",
                difficulty="Trung bình",
                question="1+1",
                user_answer="2",
                correct_answer="2",
                is_correct=True,
            ),
            PracticeAttempt(
                user_id=1,
                topic="Hình học",
                difficulty="Trung bình",
                question="2+2",
                user_answer="5",
                correct_answer="4",
                is_correct=False,
            ),
        ]
    )
    session.commit()

    response = client.get("/api/practice/today")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["weakest_topic"]["label"] == "Hình học"
    assert body["weakest_topic"]["accuracy"] == 0.0
    assert body["focus_topic"] == "Hình học"
    assert body["suggested_difficulty"] == "Dễ"
    assert len(body["questions"]) == 3
    assert len({item["question_id"] for item in body["questions"]}) == 3
    for item in body["questions"]:
        assert item["question"]
        assert "answer" not in item
    assert body["reason"]


def test_no_duplicate_question_in_a_row():
    seen = set()
    for _ in range(5):
        data = _generate("tu_luan")
        payload = _answer_of(data["question_id"])
        seen.add(payload["h"])
    assert len(seen) == 5


def test_legacy_attempt_endpoint_still_accepts_payload():
    response = client.post(
        "/api/practice/attempts",
        json={
            "topic": "Đại số",
            "difficulty": "Trung bình",
            "question": "2 + 2 = ?",
            "user_answer": "4",
            "correct_answer": "4",
            "is_correct": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["source"] == "legacy"


def test_generate_with_prompt_uses_llm_and_passes_request(monkeypatch):
    from app.api import practice as practice_module

    captured: dict = {}

    def fake_generate(topic, difficulty, qtype, extra_request=None):
        captured["topic"] = topic
        captured["request"] = extra_request
        return {
            "question": "Giải phương trình $x^2 - 3x + 2 = 0$",
            "answer": "x = 1; x = 2",
            "solution": "Phân tích thành nhân tử.",
            "options": [],
        }

    monkeypatch.setattr(practice_module, "_generate_with_llm", fake_generate)

    response = client.post(
        "/api/practice/generate",
        params={
            "topic": "Đại số",
            "difficulty": "Trung bình",
            "question_type": "tu_luan",
            "prompt": "có hai nghiệm nguyên",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "llm"
    assert body["verified"] is False
    assert "x^2 - 3x + 2 = 0" in body["question"]
    assert captured["request"] == "có hai nghiệm nguyên"


def test_generate_rejects_too_long_prompt():
    response = client.post(
        "/api/practice/generate",
        params={
            "topic": "Đại số",
            "question_type": "tu_luan",
            "prompt": "x" * 301,
        },
    )
    assert response.status_code == 400


def test_generate_prompt_falls_back_to_bank_when_llm_fails(monkeypatch):
    from fastapi import HTTPException

    from app.api import practice as practice_module

    def broken_llm(*args, **kwargs):
        raise HTTPException(status_code=502, detail="LLM không phản hồi")

    monkeypatch.setattr(practice_module, "_generate_with_llm", broken_llm)

    response = client.post(
        "/api/practice/generate",
        params={
            "topic": "Đại số",
            "difficulty": "Trung bình",
            "question_type": "tu_luan",
            "prompt": "có hai nghiệm nguyên",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "bank"
    assert body["verified"] is True
    assert body["question"]


def test_grade_returns_visualization_only_after_answering():
    from app.services.question_token import encode_question

    token = encode_question(
        {
            "q": "Cho hàm số y = x^2 - 3x + 2. Tìm giá trị nhỏ nhất của hàm số.",
            "a": "-1/4",
            "s": "Đỉnh parabol có tung độ -1/4.",
            "t": "Đại số",
            "d": "Trung bình",
            "y": "tu_luan",
            "v": True,
            "h": "practice-viz-question",
        }
    )
    response = client.post(
        "/api/practice/grade",
        json={"question_id": token, "answer": "-1/4"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_correct"] is True
    assert len(body["visualizations"]) == 1
    spec = body["visualizations"][0]
    assert spec["kind"] == "graph2d"
    assert "x^2 - 3x + 2" in spec["expressions"][0]["expression"]
    # Marker nghiệm/đỉnh đi kèm response sau khi đã chấm (không lộ trước khi trả lời).
    assert any(marker["kind"] == "vertex" for marker in spec["markers"])

    # Đề không có biểu thức hàm số -> không trả hình.
    plain = encode_question(
        {
            "q": "Tính 2 + 3",
            "a": "5",
            "s": "2 + 3 = 5",
            "t": "Số học",
            "d": "Dễ",
            "y": "tu_luan",
            "v": True,
            "h": "practice-no-viz",
        }
    )
    plain_res = client.post(
        "/api/practice/grade",
        json={"question_id": plain, "answer": "5"},
    )
    assert plain_res.status_code == 200
    assert plain_res.json()["visualizations"] == []
