"""Regression tests cho các lỗ hổng bảo mật đã sửa.

1. Tự đăng ký với ``role="admin"`` bị từ chối (HTTP 400). Vai trò admin giờ
   chỉ do admin hiện có gán qua endpoint quản trị, không qua tự đăng ký.
2. Token của tài khoản đã bị khóa vẫn dùng được. ``get_current_user`` giờ
   từ chối tài khoản ``is_active=False``.
"""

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

from app.core.security import get_current_user, get_db  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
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
def _deps():
    overrides = app.dependency_overrides
    saved = dict(overrides)

    def _session_override():
        yield session

    overrides.clear()
    overrides[get_db] = _session_override
    overrides.pop(get_current_user, None)

    session.query(User).delete()
    session.commit()
    yield
    session.query(User).delete()
    session.commit()
    overrides.clear()
    overrides.update(saved)


def _register(username: str, role: str = "student") -> str:
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{username}@example.com",
            "username": username,
            "password": "secret123",
            "full_name": username,
            "role": role,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_self_registration_cannot_become_admin():
    _register("real_admin", role="student")  # first real user -> superuser

    # Tự đăng ký với role=admin phải bị từ chối (không được silent-downgrade).
    response = client.post(
        "/api/auth/register",
        json={
            "email": "evil@example.com",
            "username": "evil",
            "password": "secret123",
            "full_name": "evil",
            "role": "admin",
        },
    )
    assert response.status_code == 400, response.text
    assert "admin" in response.json()["detail"].lower()

    # Không có user admin nào được tạo ra từ tự đăng ký.
    assert session.query(User).filter(User.username == "evil").first() is None

    # Một user học sinh bình thường vẫn không thể gọi endpoint quản trị AI.
    token = _register("normal", role="student")
    settings = client.put(
        "/api/ai/settings", headers=_headers(token), json={"ai_mode": "local_only"}
    )
    assert settings.status_code == 403, settings.text


def test_self_registration_keeps_teacher_and_parent():
    _register("real_admin2", role="student")
    teacher = _register("teacher_ok", role="teacher")
    parent = _register("parent_ok", role="parent")
    assert session.query(User).filter(User.username == "teacher_ok").first().role == "teacher"
    assert session.query(User).filter(User.username == "parent_ok").first().role == "parent"
    # teacher/parent guards accept these roles
    assert client.get("/api/teacher/classes", headers=_headers(teacher)).status_code == 200
    assert client.get("/api/parent/children", headers=_headers(parent)).status_code == 200


def test_deactivated_user_token_is_rejected():
    admin = _register("admin_deact", role="student")
    victim = _register("victim", role="student")
    victim_id = session.query(User).filter(User.username == "victim").first().id

    assert client.get("/api/user/me", headers=_headers(victim)).status_code == 200
    toggled = client.post(
        f"/api/admin/users/{victim_id}/toggle-active", headers=_headers(admin)
    )
    assert toggled.status_code == 200, toggled.text
    assert toggled.json()["is_active"] is False

    blocked = client.get("/api/user/me", headers=_headers(victim))
    assert blocked.status_code == 401, blocked.text
