"""Test các API hoàn thiện V2: teacher CRUD, password reset, admin, monitoring, chat delete."""

from __future__ import annotations

import os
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

from app.core.security import get_current_user, get_db, get_user_by_username  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.chat import ChatMessage, ChatSession  # noqa: E402
from app.models.parent import ParentChild, ParentMessage  # noqa: E402
from app.models.teacher import (  # noqa: E402
    TeacherAssignment,
    TeacherClass,
    TeacherClassMember,
    TeacherMessage,
    TeacherSubmission,
)
from app.models.user import PasswordResetToken, User  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)
session = TestingSession()
Base.metadata.create_all(bind=engine)

client = TestClient(app)

CLEAN_MODELS = (
    ParentMessage,
    ParentChild,
    ChatMessage,
    ChatSession,
    TeacherMessage,
    TeacherSubmission,
    TeacherAssignment,
    TeacherClassMember,
    TeacherClass,
    PasswordResetToken,
    User,
)


@pytest.fixture(autouse=True)
def _clean_tables():
    for model in CLEAN_MODELS:
        session.query(model).delete()
    session.commit()
    yield
    for model in CLEAN_MODELS:
        session.query(model).delete()
    session.commit()


@pytest.fixture(autouse=True)
def _deps():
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


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _register(email: str, username: str, password: str = "secret123", role: str = "student") -> str:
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
    return response.json()["access_token"]


def _user_id(username: str) -> int:
    user = get_user_by_username(session, username)
    assert user is not None
    return user.id


# ---------------------------------------------------------------------------
# Teacher class CRUD
# ---------------------------------------------------------------------------
def test_teacher_class_update_delete_and_members():
    admin_token = _register("admin@example.com", "admin1")
    assert client.get("/api/user/me", headers=_headers(admin_token)).json()["is_superuser"] is True
    teacher_token = _register("teacher@example.com", "teacher1", role="teacher")
    _register("student@example.com", "student1", role="student")
    student_id = _user_id("student1")

    created = client.post(
        "/api/teacher/classes",
        json={"name": "Toán 6A", "grade": 6, "description": "Ban đầu"},
        headers=_headers(teacher_token),
    )
    assert created.status_code == 200, created.text
    klass_id = created.json()["id"]

    updated = client.put(
        f"/api/teacher/classes/{klass_id}",
        json={"name": "Toán 6A - Nâng cao", "grade": 7},
        headers=_headers(teacher_token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Toán 6A - Nâng cao"
    assert updated.json()["grade"] == 7
    assert updated.json()["description"] == "Ban đầu"

    detail = client.get(f"/api/teacher/classes/{klass_id}", headers=_headers(teacher_token))
    assert detail.status_code == 200
    assert detail.json()["name"] == "Toán 6A - Nâng cao"

    added = client.post(
        f"/api/teacher/classes/{klass_id}/members",
        json={"username": "student1"},
        headers=_headers(teacher_token),
    )
    assert added.status_code == 201, added.text

    members = client.get(
        f"/api/teacher/classes/{klass_id}/members/detail", headers=_headers(teacher_token)
    )
    assert members.status_code == 200
    assert members.json()[0]["username"] == "student1"

    removed = client.delete(
        f"/api/teacher/classes/{klass_id}/members/{student_id}", headers=_headers(teacher_token)
    )
    assert removed.status_code == 200, removed.text
    assert client.get(
        f"/api/teacher/classes/{klass_id}/members", headers=_headers(teacher_token)
    ).json() == []

    deleted = client.delete(f"/api/teacher/classes/{klass_id}", headers=_headers(teacher_token))
    assert deleted.status_code == 200, deleted.text
    assert client.get(
        f"/api/teacher/classes/{klass_id}", headers=_headers(teacher_token)
    ).status_code == 404


def test_teacher_assignment_deadline_update_and_delete():
    _register("admin2@example.com", "admin2")
    teacher_token = _register("teacher2@example.com", "teacher2", role="teacher")
    klass_id = client.post(
        "/api/teacher/classes",
        json={"name": "Toán 8B", "grade": 8},
        headers=_headers(teacher_token),
    ).json()["id"]

    created = client.post(
        f"/api/teacher/classes/{klass_id}/assignments",
        json={"title": "Bài 1", "content_json": "{}", "due_at": "2026-01-10T10:00:00"},
        headers=_headers(teacher_token),
    )
    assert created.status_code == 200, created.text
    assignment_id = created.json()["id"]
    assert created.json()["due_at"].startswith("2026-01-10")

    updated = client.patch(
        f"/api/teacher/classes/{klass_id}/assignments/{assignment_id}",
        json={"due_at": "2026-02-15T09:30:00", "title": "Bài 1 (gia hạn)"},
        headers=_headers(teacher_token),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Bài 1 (gia hạn)"
    assert updated.json()["due_at"].startswith("2026-02-15")

    deleted = client.delete(
        f"/api/teacher/classes/{klass_id}/assignments/{assignment_id}",
        headers=_headers(teacher_token),
    )
    assert deleted.status_code == 200, deleted.text
    assert client.get(
        f"/api/teacher/classes/{klass_id}/assignments", headers=_headers(teacher_token)
    ).json() == []


def test_teacher_cannot_modify_another_teachers_class():
    _register("admin3@example.com", "admin3")
    teacher_a = _register("ta@example.com", "teacherA", role="teacher")
    teacher_b = _register("tb@example.com", "teacherB", role="teacher")
    klass_id = client.post(
        "/api/teacher/classes",
        json={"name": "Lớp A", "grade": 9},
        headers=_headers(teacher_a),
    ).json()["id"]

    response = client.put(
        f"/api/teacher/classes/{klass_id}",
        json={"name": "Chiếm lớp"},
        headers=_headers(teacher_b),
    )
    assert response.status_code == 403, response.text
    assert client.delete(
        f"/api/teacher/classes/{klass_id}", headers=_headers(teacher_b)
    ).status_code == 403


# ---------------------------------------------------------------------------
# Password reset / change
# ---------------------------------------------------------------------------
def test_forgot_reset_change_password_flow():
    _register("admin4@example.com", "admin4")
    _register("reset@example.com", "resetuser", password="oldpass123")

    forgot = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200, forgot.text
    reset_token = forgot.json().get("reset_token")
    assert reset_token, "development phải trả reset_token để test"

    reset = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "newpass456"},
    )
    assert reset.status_code == 200, reset.text

    # Token dùng một lần.
    reused = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "another789"},
    )
    assert reused.status_code == 400

    login = client.post(
        "/api/auth/login", json={"username": "resetuser", "password": "newpass456"}
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    wrong_current = client.post(
        "/api/auth/change-password",
        json={"current_password": "sai-mat-khau", "new_password": "x123456"},
        headers=_headers(token),
    )
    assert wrong_current.status_code == 400

    changed = client.post(
        "/api/auth/change-password",
        json={"current_password": "newpass456", "new_password": "finalpass999"},
        headers=_headers(token),
    )
    assert changed.status_code == 200, changed.text
    assert client.post(
        "/api/auth/login", json={"username": "resetuser", "password": "finalpass999"}
    ).status_code == 200


def test_forgot_password_unknown_email_is_generic():
    response = client.post("/api/auth/forgot-password", json={"email": "missing@example.com"})
    assert response.status_code == 200
    assert "reset_token" not in response.json()


# ---------------------------------------------------------------------------
# Admin classes / monitoring
# ---------------------------------------------------------------------------
def test_admin_classes_and_monitoring_permissions():
    admin_token = _register("admin5@example.com", "admin5")
    teacher_token = _register("teacher5@example.com", "teacher5", role="teacher")
    klass_id = client.post(
        "/api/teacher/classes",
        json={"name": "Lớp admin xem", "grade": 10},
        headers=_headers(teacher_token),
    ).json()["id"]

    classes = client.get("/api/admin/classes", headers=_headers(admin_token))
    assert classes.status_code == 200, classes.text
    row = next((item for item in classes.json() if item["id"] == klass_id), None)
    assert row is not None
    assert row["teacher_username"] == "teacher5"

    system = client.get("/api/monitoring/system", headers=_headers(admin_token))
    assert system.status_code == 200, system.text
    assert "db_counts" in system.json()
    assert "disk" in system.json()

    assert client.get("/api/admin/classes", headers=_headers(teacher_token)).status_code == 403
    assert client.get("/api/monitoring/system", headers=_headers(teacher_token)).status_code == 403

    deleted = client.delete(f"/api/admin/classes/{klass_id}", headers=_headers(admin_token))
    assert deleted.status_code == 200, deleted.text


# ---------------------------------------------------------------------------
# AI settings runtime
# ---------------------------------------------------------------------------
def test_ai_settings_update_whitelist_and_local_only(tmp_path, monkeypatch):
    from ai_engine import settings as ai_settings

    monkeypatch.setattr(ai_settings, "_OVERRIDES_PATH", tmp_path / "ai_runtime.json")
    saved_env = {}
    for env_name, _kind in ai_settings.WRITABLE_SETTINGS.values():
        saved_env[env_name] = os.environ.get(env_name)

    try:
        admin_token = _register("admin6@example.com", "admin6")
        student_token = _register("student6@example.com", "student6")

        forbidden = client.put(
            "/api/ai/settings", json={"rag_top_k": 7}, headers=_headers(student_token)
        )
        assert forbidden.status_code == 403

        updated = client.put(
            "/api/ai/settings", json={"rag_top_k": 7}, headers=_headers(admin_token)
        )
        assert updated.status_code == 200, updated.text
        assert "RAG_TOP_K" in updated.json()["updated"]
        assert updated.json()["rag_top_k"] == 7

        local_only = client.put(
            "/api/ai/settings",
            json={"ai_mode": "local_only", "cloud_fallback_enabled": True},
            headers=_headers(admin_token),
        )
        assert local_only.status_code == 200, local_only.text
        assert local_only.json()["ai_mode"] == "local_only"
        assert local_only.json()["local_only"] is True
        assert local_only.json()["cloud_fallback_enabled"] is False
        assert local_only.json()["cloud_fallback_flag"] is False

        invalid = client.put(
            "/api/ai/settings", json={"ai_mode": "not_a_mode"}, headers=_headers(admin_token)
        )
        assert invalid.status_code == 400
    finally:
        for env_name, value in saved_env.items():
            if value is None:
                os.environ.pop(env_name, None)
            else:
                os.environ[env_name] = value
        ai_settings.reset_settings_cache()


# ---------------------------------------------------------------------------
# Chat delete history
# ---------------------------------------------------------------------------
def test_delete_chat_session_and_message():
    _register("admin7@example.com", "admin7")
    token = _register("chat7@example.com", "chat7")
    created = client.post("/api/chat/sessions", json={"title": "Phiên test"}, headers=_headers(token))
    assert created.status_code == 200, created.text
    session_id = created.json()["id"]
    assert created.json()["title"] == "Phiên test"

    msg = ChatMessage(session_id=session_id, role="user", content="2 + 2 = ?")
    session.add(msg)
    session.commit()
    session.refresh(msg)

    assert client.delete(f"/api/user/chat/messages/{msg.id}", headers=_headers(token)).status_code == 200
    assert client.delete(f"/api/user/chat/sessions/{session_id}", headers=_headers(token)).status_code == 200
    assert client.get("/api/chat/sessions", headers=_headers(token)).json() == []


# ---------------------------------------------------------------------------
# Parent -> teacher message
# ---------------------------------------------------------------------------
def test_parent_sends_message_to_teacher():
    admin_token = _register("admin8@example.com", "admin8")
    teacher_token = _register("teacher8@example.com", "teacher8", role="teacher")
    parent_token = _register("parent8@example.com", "parent8", role="parent")
    _register("student8@example.com", "student8", role="student")
    parent_id = _user_id("parent8")
    student_id = _user_id("student8")
    teacher_id = _user_id("teacher8")

    link = client.post(
        "/api/admin/parent-links",
        json={"parent_id": parent_id, "student_id": student_id},
        headers=_headers(admin_token),
    )
    assert link.status_code == 200, link.text

    klass_id = client.post(
        "/api/teacher/classes",
        json={"name": "Lớp 8", "grade": 8},
        headers=_headers(teacher_token),
    ).json()["id"]
    client.post(
        f"/api/teacher/classes/{klass_id}/members",
        json={"username": "student8"},
        headers=_headers(teacher_token),
    )

    sent = client.post(
        f"/api/parent/children/{student_id}/messages",
        json={"content": "Con có tiến bộ không ạ?", "subject": "Hỏi thăm"},
        headers=_headers(parent_token),
    )
    assert sent.status_code == 201, sent.text
    assert sent.json()["teacher_id"] == teacher_id

    inbox = client.get("/api/teacher/parent-messages", headers=_headers(teacher_token))
    assert inbox.status_code == 200, inbox.text
    assert any(item["content"] == "Con có tiến bộ không ạ?" for item in inbox.json())

    outbox = client.get(
        f"/api/parent/children/{student_id}/messages/sent", headers=_headers(parent_token)
    )
    assert outbox.status_code == 200
    assert outbox.json()[0]["subject"] == "Hỏi thăm"
