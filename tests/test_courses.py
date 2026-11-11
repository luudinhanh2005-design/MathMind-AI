"""Test API khóa học (TestClient + SQLite tạm, không gọi LLM)."""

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

from app.core.security import (  # noqa: E402
    get_current_user,
    get_current_user_optional,
    get_db,
)
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.course import Formula, Lesson, LessonProgress  # noqa: E402
from app.models.gamification import UserBadge, UserStats  # noqa: E402
from app.models.practice import PracticeAttempt  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.course_content import upsert_courses  # noqa: E402
from app.services.formula_content import upsert_formulas  # noqa: E402
from app.services.question_token import decode_question  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)

session = TestingSession()
Base.metadata.create_all(bind=engine)

# Nạp đúng nội dung JSON như lúc startup.
upsert_courses(session)

user = User(
    id=1,
    email="courses-test@example.com",
    username="courses-test",
    hashed_password="x",
    is_active=True,
    is_superuser=False,
)
session.add(user)
session.add(
    Formula(
        name="Định lý Pythagoras",
        latex=r"a^2 + b^2 = c^2",
        category="Hình học",
        description="Tam giác vuông",
    )
)
session.commit()
upsert_formulas(session)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_state():
    """Ghi đè dependency theo từng test rồi khôi phục đúng trạng thái cũ.

    ``app.dependency_overrides`` là biến toàn cục dùng chung với các file test
    khác, nên không được ``clear()`` vĩnh viễn.
    """
    overrides = app.dependency_overrides
    saved = dict(overrides)

    def _session_override():
        yield session

    def _user_override():
        return session.get(User, 1)

    overrides.clear()
    overrides[get_db] = _session_override
    overrides[get_current_user] = _user_override
    overrides[get_current_user_optional] = _user_override

    session.query(PracticeAttempt).delete()
    session.query(LessonProgress).delete()
    session.query(UserBadge).delete()
    session.query(UserStats).delete()
    session.commit()
    session.expire_all()

    yield

    session.query(PracticeAttempt).delete()
    session.query(LessonProgress).delete()
    session.query(UserBadge).delete()
    session.query(UserStats).delete()
    session.commit()
    session.expire_all()

    overrides.clear()
    overrides.update(saved)


def _lesson(slug: str) -> Lesson:
    return session.query(Lesson).filter(Lesson.slug == slug).one()


def _generate(lesson: Lesson, question_type: str = "tu_luan") -> dict:
    response = client.post(
        "/api/practice/generate",
        params={
            "lesson_id": lesson.id,
            "question_type": question_type,
            "session_id": "courses-test-session",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_list_courses_returns_full_curriculum():
    response = client.get("/api/courses")
    assert response.status_code == 200, response.text
    courses = response.json()

    assert len(courses) == 13
    assert [course["slug"] for course in courses] == [
        "mam-non",
        "toan-1",
        "toan-2",
        "toan-3",
        "toan-4",
        "toan-5",
        "toan-6",
        "toan-7",
        "toan-8",
        "toan-9",
        "toan-10",
        "toan-11",
        "toan-12",
    ]
    assert all(course["lessons_count"] == 4 for course in courses)
    assert all(course["chapters_count"] == 2 for course in courses)
    assert {course["stage"] for course in courses} == {
        "mam_non",
        "tieu_hoc",
        "thcs",
        "thpt",
    }
    assert [course["grade"] for course in courses] == list(range(13))
    # Chưa đăng nhập học bài nào.
    assert all(course["completed_lessons"] == 0 for course in courses)
    assert all(course["progress_percent"] == 0.0 for course in courses)


def test_course_detail_by_slug_and_id():
    response = client.get("/api/courses/toan-1")
    assert response.status_code == 200, response.text
    detail = response.json()

    assert detail["slug"] == "toan-1"
    assert detail["title"] == "Toán 1"
    assert detail["grade"] == 1
    assert detail["stage"] == "tieu_hoc"
    assert detail["chapters_count"] == 2
    assert detail["lessons_count"] == 4
    assert len(detail["chapters"]) == 2
    assert sum(len(chapter["lessons"]) for chapter in detail["chapters"]) == 4
    assert detail["next_lesson_slug"] == "toan-1-doc-viet-so"
    assert detail["progress_percent"] == 0.0

    by_id = client.get(f"/api/courses/{detail['id']}")
    assert by_id.status_code == 200
    assert by_id.json()["slug"] == "toan-1"


def test_lesson_detail_content_and_neighbors():
    response = client.get("/api/courses/lessons/toan-1-cong-tru-20")
    assert response.status_code == 200, response.text
    lesson = response.json()

    assert lesson["slug"] == "toan-1-cong-tru-20"
    assert lesson["course_slug"] == "toan-1"
    assert lesson["grade"] == 1
    assert lesson["content"].strip()
    assert lesson["summary"]
    assert len(lesson["objectives"]) >= 2
    assert len(lesson["formulas"]) >= 2
    assert len(lesson["examples"]) >= 2
    assert lesson["practice"]["mode"] == "generator"
    assert 3 <= lesson["practice"]["count"] <= 4
    assert lesson["prev_lesson"]["slug"] == "toan-1-doc-viet-so"
    assert lesson["next_lesson"]["slug"] == "toan-1-hinh-co-ban"
    assert lesson["is_completed"] is False

    by_id = client.get(f"/api/courses/lessons/{lesson['id']}")
    assert by_id.status_code == 200
    assert by_id.json()["slug"] == lesson["slug"]

    first = client.get("/api/courses/lessons/toan-1-doc-viet-so").json()
    assert first["prev_lesson"] is None

    last = client.get("/api/courses/lessons/toan-1-do-do-dai").json()
    assert last["next_lesson"] is None

    upper = client.get("/api/courses/lessons/toan-6-so-nguyen").json()
    assert upper["grade"] == 6
    assert upper["practice"]["mode"] == "bank"


def test_complete_lesson_lower_grade_awards_xp_once():
    lesson = _lesson("toan-1-doc-viet-so")

    first = client.post(f"/api/courses/lessons/{lesson.id}/complete")
    assert first.status_code == 200, first.text
    first_body = first.json()
    assert first_body["is_completed"] is True
    assert first_body["xp_awarded"] == 10
    assert first_body["total_xp"] == 10

    second = client.post(f"/api/courses/lessons/{lesson.id}/complete")
    assert second.status_code == 200
    second_body = second.json()
    assert second_body["xp_awarded"] == 0
    assert second_body["total_xp"] == 10

    detail = client.get("/api/courses/toan-1").json()
    assert detail["completed_lessons"] == 1
    assert detail["progress_percent"] == 25.0
    assert detail["last_lesson_slug"] == "toan-1-doc-viet-so"
    assert detail["next_lesson_slug"] == "toan-1-cong-tru-20"

    lesson_after = client.get("/api/courses/lessons/toan-1-doc-viet-so").json()
    assert lesson_after["is_completed"] is True


def test_complete_lesson_upper_grade_awards_more_xp():
    lesson = _lesson("toan-6-so-nguyen")
    body = client.post(f"/api/courses/lessons/{lesson.id}/complete").json()
    assert body["xp_awarded"] == 15
    assert body["total_xp"] == 15

    again = client.post(f"/api/courses/lessons/{lesson.id}/complete").json()
    assert again["xp_awarded"] == 0
    assert again["total_xp"] == 15


def test_complete_requires_login_and_anonymous_list_is_empty():
    app.dependency_overrides[get_current_user_optional] = lambda: None
    lesson = _lesson("toan-1-doc-viet-so")

    response = client.post(f"/api/courses/lessons/{lesson.id}/complete")
    assert response.status_code == 401

    listing = client.get("/api/courses")
    assert listing.status_code == 200
    assert all(course["completed_lessons"] == 0 for course in listing.json())


def test_unknown_course_and_lesson_return_404():
    assert client.get("/api/courses/khong-ton-tai").status_code == 404
    assert client.get("/api/courses/lessons/khong-ton-tai").status_code == 404
    assert (
        client.post("/api/courses/lessons/999999/complete").status_code == 404
    )
    missing = client.post(
        "/api/practice/generate", params={"lesson_id": 999999}
    )
    assert missing.status_code == 404


def test_generate_from_generator_lesson_all_types():
    lesson = _lesson("toan-1-doc-viet-so")

    for question_type in ("tu_luan", "trac_nghiem", "dung_sai"):
        data = _generate(lesson, question_type)
        assert data["source"] == "generator"
        assert data["verified"] is True
        assert data["question"]
        assert data["question_id"]
        assert "answer" not in data
        answer = decode_question(data["question_id"])["a"]
        assert answer

        if question_type == "trac_nghiem":
            assert len(data["options"]) == 4
            assert answer in {option["id"] for option in data["options"]}
        else:
            assert data["options"] == []


def test_grade_generated_lesson_question_awards_xp():
    lesson = _lesson("toan-3-chu-vi")
    data = _generate(lesson, "tu_luan")
    answer = decode_question(data["question_id"])["a"]

    graded = client.post(
        "/api/practice/grade",
        json={
            "question_id": data["question_id"],
            "answer": answer,
            "time_spent_ms": 1500,
        },
    )
    assert graded.status_code == 200, graded.text
    body = graded.json()
    assert body["is_correct"] is True
    assert body["xp_awarded"] == 30
    assert body["correct_answer"] == answer
    assert body["solution"]

    repeated = client.post(
        "/api/practice/grade",
        json={"question_id": data["question_id"], "answer": answer},
    )
    assert repeated.status_code == 200
    assert repeated.json()["xp_awarded"] == 0


def test_generate_from_bank_lesson_uses_bank():
    lesson = _lesson("toan-6-so-nguyen")
    data = _generate(lesson, "tu_luan")
    assert data["source"] == "bank"
    assert data["topic"]
    assert data["difficulty"]


def test_formulas_library_lists_seeded_formulas():
    response = client.get("/api/courses/formulas/list")
    assert response.status_code == 200, response.text
    formulas = response.json()
    assert len(formulas) >= 120
    pythagoras = next(item for item in formulas if item["name"] == "Định lý Pythagoras")
    assert pythagoras["slug"] == "dinh-ly-pythagoras"
    assert pythagoras["category"] == "Hình học"
    assert pythagoras["variables"]
