"""Test API luồng Parent: liệt học sinh, báo cáo rút con, tin nhắn."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta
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
from app.models.parent import ParentChild  # noqa: E402
from app.models.practice import PracticeAttempt  # noqa: E402
from app.models.gamification import UserStats  # noqa: E402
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
def _clean_parent_tables():
    session.query(PracticeAttempt).delete()
    session.query(UserStats).delete()
    session.query(ParentChild).delete()
    session.query(User).delete()
    session.commit()
    yield
    session.query(PracticeAttempt).delete()
    session.query(UserStats).delete()
    session.query(ParentChild).delete()
    session.query(User).delete()
    session.commit()


@pytest.fixture(autouse=True)
def _parent_deps():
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
    token = response.json()["access_token"]
    user = get_user_by_username(session, username)
    assert user is not None, f"user {username} phải tồn tại sau khi register"
    return token, user.id


def _create_parent_and_student() -> tuple[str, int, str, int, str]:
    """Tạo: owner(admin/superuser đầu tiên), parent, student.
    Trả (parent_token, parent_id, student_token, student_id, owner_token)."""
    owner_token, owner_id = _register("parent_owner@example.com", "parent_owner", "secret123", role="student")
    assert client.get("/api/user/me", headers=_headers(owner_token)).json()["is_superuser"] is True

    parent_token, parent_id = _register("parent@example.com", "parent1", "secret123", role="parent")
    student_token, student_id = _register("student@example.com", "student1", "secret123", role="student")

    parent_user = get_user_by_username(session, "parent1")
    student_user = get_user_by_username(session, "student1")
    assert parent_user is not None and student_user is not None
    return parent_token, parent_id, student_token, student_id, owner_token


def _create_attempts(student_id: int, count: int = 5, correct: int = 3) -> None:
    for i in range(count):
        attempt = PracticeAttempt(
            user_id=student_id,
            topic="Đại số",
            difficulty="Trung bình",
            question=f"câu {i}",
            user_answer="2",
            correct_answer="2",
            is_correct=(i < correct),
            question_type="tu_luan",
            source="bank",
        )
        session.add(attempt)
    session.commit()
    stats = UserStats(
        user_id=student_id,
        xp=90,
        level=1,
        streak_days=4,
        total_solved=count,
        total_correct=correct,
        last_activity_date=datetime.now(),
    )
    session.add(stats)
    session.commit()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_parent_endpoints_require_auth():
    response = client.get("/api/parent/children")
    assert response.status_code == 401, response.text


def test_student_cannot_use_parent_endpoints():
    # Tạo owner trước để student sau không phải superuser
    owner_token, _owner_id = _register("student_owner@example.com", "student_owner", "secret123", role="student")
    assert client.get("/api/user/me", headers=_headers(owner_token)).json()["is_superuser"] is True

    student_token, student_id = _register("student2@example.com", "student2", "secret123", role="student")
    _ = student_id
    response = client.get("/api/parent/children", headers=_headers(student_token))
    assert response.status_code == 403, response.text


def test_admin_creates_parent_link():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = parent_token
    _ = student_token

    admin_link_resp = client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )
    assert admin_link_resp.status_code == 200, admin_link_resp.text
    link = admin_link_resp.json()
    assert link["parent_id"] == parent_id
    assert link["student_id"] == student_id


def test_parent_sees_children():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = student_token

    client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )

    resp = client.get("/api/parent/children", headers=_headers(parent_token))
    assert resp.status_code == 200, resp.text
    children = resp.json()
    assert isinstance(children, list)
    assert any(c["id"] == student_id for c in children)


def test_parent_sees_child_stats():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = student_token

    client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )

    _create_attempts(student_id, count=5, correct=3)

    resp = client.get(f"/api/parent/children/{student_id}/stats", headers=_headers(parent_token))
    assert resp.status_code == 200, resp.text
    stats = resp.json()
    assert stats["total_attempts"] == 5
    assert stats["correct_attempts"] == 3
    assert stats["accuracy_percent"] == 60.0
    assert stats["streak_days"] == 4


def test_parent_sees_other_child_stats_rejected():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = parent_token
    _ = student_token

    # Tạo student khác không liên kết với parent này
    student2_token, student2_id = _register("student2_parent@example.com", "student2_parent", "secret123", role="student")
    _ = student2_token

    client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )

    resp = client.get(f"/api/parent/children/{student2_id}/stats", headers=_headers(parent_token))
    # parent không có liên kết với student2 -> 404 (không tìm thấy học sinh)
    assert resp.status_code == 404, resp.text


def test_parent_sees_child_lesson_progress():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = student_token

    client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )

    resp = client.get(f"/api/parent/children/{student_id}/lesson-progress", headers=_headers(parent_token))
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)


def test_parent_sees_child_messages():
    parent_token, parent_id, student_token, student_id, owner_token = _create_parent_and_student()
    _ = student_token

    client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(owner_token),
    )

    resp = client.get(f"/api/parent/children/{student_id}/messages", headers=_headers(parent_token))
    assert resp.status_code == 200, resp.text
    assert isinstance(resp.json(), list)
