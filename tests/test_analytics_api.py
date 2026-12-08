"""Regression tests cho analytics: không được 500 khi có attempt NULL/True.

Bug gốc: ``PracticeAttempt.is_correct.cast(int)`` làm SQLAlchemy 2.x ném
``AttributeError`` trong ``func.sum`` khi build truy vấn, khiến
``/api/analytics/topics`` và ``/api/analytics/timeline`` trả 500.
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
from app.models.practice import PracticeAttempt  # noqa: E402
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

    session.query(PracticeAttempt).delete()
    session.query(User).delete()
    session.commit()
    yield
    session.query(PracticeAttempt).delete()
    session.query(User).delete()
    session.commit()
    overrides.clear()
    overrides.update(saved)


def _register(username: str) -> tuple[str, int]:
    response = client.post(
        "/api/auth/register",
        json={
            "email": f"{username}@example.com",
            "username": username,
            "password": "secret123",
            "full_name": username,
            "role": "student",
        },
    )
    assert response.status_code == 200, response.text
    user = session.query(User).filter(User.username == username).first()
    return response.json()["access_token"], user.id


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_analytics_topics_and_timeline_handle_attempts():
    token, user_id = _register("analytics_user")
    session.add_all(
        [
            PracticeAttempt(
                user_id=user_id, topic="Đại số", difficulty="Dễ",
                question="2+2", is_correct=True,
            ),
            PracticeAttempt(
                user_id=user_id, topic="Đại số", difficulty="Dễ",
                question="3+3", is_correct=False,
            ),
            PracticeAttempt(
                user_id=user_id, topic="Hình học", difficulty="Dễ",
                question="Chu vi?", is_correct=None,
            ),
        ]
    )
    session.commit()

    topics = client.get("/api/analytics/topics", headers=_headers(token))
    assert topics.status_code == 200, topics.text
    by_topic = {row["topic"]: row for row in topics.json()}
    assert by_topic["Đại số"]["total"] == 2
    assert by_topic["Đại số"]["correct"] == 1
    assert by_topic["Hình học"]["total"] == 1
    assert by_topic["Hình học"]["correct"] == 0

    timeline = client.get("/api/analytics/timeline", headers=_headers(token))
    assert timeline.status_code == 200, timeline.text
    assert sum(row["total"] for row in timeline.json()) == 3
    assert sum(row["correct"] for row in timeline.json()) == 1


def test_analytics_requires_auth():
    assert client.get("/api/analytics/topics").status_code == 401
    assert client.get("/api/analytics/timeline").status_code == 401
