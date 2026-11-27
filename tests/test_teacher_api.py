"""Test API luồng Teacher: tạo lớp, thêm học sinh, bài tập, chấm điểm, tin nhắn."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import get_current_user, get_db, get_user_by_username  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.teacher import (  # noqa: E402
    TeacherAssignment,
    TeacherClass,
    TeacherClassMember,
    TeacherMessage,
    TeacherSubmission,
)
from app.models.user import User  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)
session = TestingSession()
Base.metadata.create_all(bind=engine)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_teacher_tables():
    for model in (
        TeacherMessage,
        TeacherSubmission,
        TeacherAssignment,
        TeacherClassMember,
        TeacherClass,
    ):
        session.query(model).delete()
        session.commit()
    session.query(User).delete()
    session.commit()
    yield
    for model in (
        TeacherMessage,
        TeacherSubmission,
        TeacherAssignment,
        TeacherClassMember,
        TeacherClass,
    ):
        session.query(model).delete()
    session.commit()
    session.query(User).delete()
    session.commit()


@pytest.fixture(autouse=True)
def _teacher_deps():
    overrides = app.dependency_overrides
    saved = dict(overrides)

    def _session_override():
        yield session

    overrides.clear()
    overrides[get_db] = _session_override
    overrides.pop(get_current_user, None)

    yield

    overrides.clear()
    overrides.update(saved)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(email: str, username: str, password: str, role: str = "student") -> tuple[str, int]:
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "username": username,
            "password": password,
            "full_name": username,
            "role": role,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    token = body["access_token"]
    user = get_user_by_username(session, username)
    assert user is not None, f"user {username} phải tồn tại sau khi register"
    return token, user.id


def _create_teacher_and_student() -> tuple[str, int, str, int, int]:
    """Tạo: owner(admin), teacher, student. Trả (teacher_token, teacher_id, student_token, student_id, student_user_id)."""
    owner_token, _owner_id = _register("owner@example.com", "owner", "secret123", role="student")
    assert client.get("/api/user/me", headers=_headers(owner_token)).json()["is_superuser"] is True

    teacher_token, teacher_id = _register("teacher@example.com", "teacher1", "secret123", role="teacher")
    student_token, student_id = _register("student@example.com", "student1", "secret123", role="student")

    teacher_user = get_user_by_username(session, "teacher1")
    student_user = get_user_by_username(session, "student1")
    assert teacher_user is not None and student_user is not None
    return teacher_token, teacher_id, student_token, student_id, student_user.id


def _current_teacher_id() -> int:
    user = get_user_by_username(session, "teacher1")
    assert user is not None
    return user.id


def _current_student_id() -> int:
    user = get_user_by_username(session, "student1")
    assert user is not None
    return user.id


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_teacher_endpoints_require_auth():
    response = client.post("/api/teacher/classes", json={"name": "Toán 6A", "grade": 6})
    assert response.status_code == 401, response.text


def test_student_cannot_use_teacher_endpoints():
    owner_token, _owner_id = _register("owner2@example.com", "owner2", "secret123", role="student")
    _ = client.get("/api/user/me", headers=_headers(owner_token)).json()["is_superuser"]

    student_token, _student_id = _register("student2@example.com", "student2", "secret123", role="student")
    response = client.post(
        "/api/teacher/classes",
        json={"name": "Lớp giả", "grade": 6},
        headers=_headers(student_token),
    )
    assert response.status_code == 403, response.text


def test_teacher_full_flow():
    teacher_token, teacher_id, student_token, student_db_id, student_user_id = _create_teacher_and_student()

    # T1: tạo lớp
    create_resp = client.post(
        "/api/teacher/classes",
        json={"name": "Toán 6A - K1", "grade": 6, "description": "Lớp Toán nền tảng"},
        headers=_headers(teacher_token),
    )
    assert create_resp.status_code == 200, create_resp.text
    klass = create_resp.json()
    klass_id = klass["id"]
    assert klass["teacher_id"] == teacher_id
    assert klass["name"] == "Toán 6A - K1"

    # T2: thêm học sinh vào lớp
    add_resp = client.post(
        f"/api/teacher/classes/{klass_id}/members",
        json={"username": "student1"},
        headers=_headers(teacher_token),
    )
    assert add_resp.status_code == 201, add_resp.text

    list_resp = client.get(f"/api/teacher/classes/{klass_id}/members", headers=_headers(teacher_token))
    assert list_resp.status_code == 200, list_resp.text
    assert student_user_id in list_resp.json()

    # T3: tạo bài tập
    assignment_resp = client.post(
        f"/api/teacher/classes/{klass_id}/assignments",
        json={"title": "Bài 1: Định nghĩa đại số", "content_json": json.dumps({"q": "2x + 1 = 5"}), "due_at": None},
        headers=_headers(teacher_token),
    )
    assert assignment_resp.status_code == 200, assignment_resp.text
    assignment = assignment_resp.json()
    assignment_id = assignment["id"]

    # T4: tạo submission của học sinh
    submission = TeacherSubmission(
        assignment_id=assignment_id,
        student_id=student_user_id,
        teacher_id=teacher_id,
        answers_json=json.dumps({"answer": "x = 2"}),
        status="submitted",
        submitted_at=datetime.utcnow(),
    )
    session.add(submission)
    session.commit()
    session.refresh(submission)
    submission_id = submission.id

    # T5: chấm điểm
    grade_resp = client.post(
        f"/api/teacher/submissions/{submission_id}/grade",
        json={"score": 8.5, "feedback": "Rất tốt"},
        headers=_headers(teacher_token),
    )
    assert grade_resp.status_code == 200, grade_resp.text
    graded = grade_resp.json()
    assert graded["status"] == "graded"
    assert graded["score"] == 8.5

    # T6: gửi tin nhắn
    message_resp = client.post(
        "/api/teacher/messages",
        json={"student_id": student_user_id, "content": "Cố gắng lên nhé!", "assignment_id": assignment_id},
        headers=_headers(teacher_token),
    )
    assert message_resp.status_code == 200, message_resp.text


def test_teacher_lists_own_classes_only():
    teacher_token, teacher_id, _student_token, _student_id, _student_user = _create_teacher_and_student()

    other_token, _other_id = _register("teacher2@example.com", "teacher2", "secret123", role="teacher")
    other_resp = client.post("/api/teacher/classes", json={"name": "Lớp khác", "grade": 7}, headers=_headers(other_token))
    assert other_resp.status_code == 200
    other_klass_id = other_resp.json()["id"]

    my_resp = client.get("/api/teacher/classes", headers=_headers(teacher_token))
    assert my_resp.status_code == 200, my_resp.text
    mine = my_resp.json()
    assert isinstance(mine, list)
    for klass in mine:
        assert klass["teacher_id"] == teacher_id
    assert other_klass_id not in {k["id"] for k in mine}
