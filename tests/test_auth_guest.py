"""Test luồng tài khoản khách: dùng thử không cần đăng nhập, nâng cấp giữ lịch sử."""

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

from app.core.security import get_current_user_optional, get_db  # noqa: E402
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
def _isolated_users():
    """Chỉ ghi đè get_db, giữ nguyên auth thật để kiểm tra token.

    ``app.dependency_overrides`` là biến toàn cục dùng chung với các file test
    khác, nên lưu lại và khôi phục sau mỗi test.
    """
    overrides = app.dependency_overrides
    saved = dict(overrides)

    def _session_override():
        yield session

    overrides.clear()
    overrides[get_db] = _session_override
    # Không override get_current_user: ta cần JWT được xác thực thật sự.
    overrides.pop(get_current_user_optional, None)

    session.query(User).delete()
    session.commit()

    yield

    session.query(User).delete()
    session.commit()
    overrides.clear()
    overrides.update(saved)


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_guest() -> tuple[str, dict]:
    response = client.post("/api/auth/guest")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    token = body["access_token"]
    me = client.get("/api/user/me", headers=_headers(token)).json()
    return token, me


def test_guest_session_works_without_login():
    token, me = _create_guest()

    assert me["email"].endswith("@guest.local")
    assert me["username"].startswith("khach_")
    assert me["is_superuser"] is False

    # Các endpoint trước đây trả 401 "Không thể xác thực thông tin đăng nhập"
    # phải chạy được với token khách.
    stats = client.get("/api/practice/stats", headers=_headers(token))
    assert stats.status_code == 200, stats.text
    history = client.get("/api/user/practice/history", headers=_headers(token))
    assert history.status_code == 200, history.text


def test_guest_accounts_do_not_take_first_admin_slot():
    _create_guest()

    response = client.post(
        "/api/auth/register",
        json={
            "email": "owner@example.com",
            "username": "owner",
            "password": "secret123",
            "full_name": "Chủ app",
        },
    )
    assert response.status_code == 200, response.text

    # Đăng ký phải trả token ngay (trước đây trả UserOut -> localStorage lưu "undefined").
    token = response.json()["access_token"]
    me = client.get("/api/user/me", headers=_headers(token)).json()
    assert me["email"] == "owner@example.com"
    assert me["is_superuser"] is True


def test_upgrade_guest_keeps_progress_and_enables_login():
    guest_token, guest_me = _create_guest()

    response = client.post(
        "/api/auth/upgrade",
        headers=_headers(guest_token),
        json={
            "email": "upgraded@example.com",
            "username": "upgraded",
            "password": "secret123",
            "full_name": "Khách nâng cấp",
        },
    )
    assert response.status_code == 200, response.text
    new_token = response.json()["access_token"]

    me = client.get("/api/user/me", headers=_headers(new_token)).json()
    assert me["id"] == guest_me["id"], "nâng cấp phải giữ nguyên user row để giữ lịch sử"
    assert me["email"] == "upgraded@example.com"
    assert me["username"] == "upgraded"
    assert me["full_name"] == "Khách nâng cấp"

    # Username đổi -> token khách cũ phải mất hiệu lực.
    old = client.get("/api/user/me", headers=_headers(guest_token))
    assert old.status_code == 401

    # Tài khoản nâng cấp phải đăng nhập được bằng mật khẩu mới.
    login = client.post(
        "/api/auth/login",
        json={"username": "upgraded", "password": "secret123"},
    )
    assert login.status_code == 200, login.text


def test_upgrade_rejects_non_guest_and_duplicate_email():
    # User thật không thể gọi /upgrade.
    created = client.post(
        "/api/auth/register",
        json={
            "email": "normal@example.com",
            "username": "normal",
            "password": "secret123",
        },
    )
    assert created.status_code == 200, created.text
    real_token = created.json()["access_token"]

    not_guest = client.post(
        "/api/auth/upgrade",
        headers=_headers(real_token),
        json={"email": "other@example.com", "username": "other", "password": "secret123"},
    )
    assert not_guest.status_code == 400

    # Khách nâng cấp trùng email của user khác -> 400, tài khoản khách giữ nguyên.
    guest_token, _ = _create_guest()
    duplicate = client.post(
        "/api/auth/upgrade",
        headers=_headers(guest_token),
        json={"email": "normal@example.com", "username": "khac", "password": "secret123"},
    )
    assert duplicate.status_code == 400
    still_guest = client.get("/api/user/me", headers=_headers(guest_token)).json()
    assert still_guest["email"].endswith("@guest.local")
