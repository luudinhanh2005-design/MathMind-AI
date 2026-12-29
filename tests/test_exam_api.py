# -*- coding: utf-8 -*-
"""Test API Chấm bài (Phần 2): /api/exam/grade, /api/exam/history, /api/exam/rubric."""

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

from app.core.security import get_current_user_optional  # noqa: E402
from app.db.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
import app.models as _models  # noqa: E402,F401 - đăng ký bảng exam_gradings
from app.models.exam import ExamGrading  # noqa: E402
from app.models.user import User  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)
Base.metadata.create_all(bind=engine)

TEST_USER = User(
    id=1,
    email="exam-test@example.com",
    username="exam-test",
    hashed_password="x",
    is_active=True,
    is_superuser=False,
)
_session = TestingSession()
_session.add(TEST_USER)
_session.commit()


@pytest.fixture(autouse=True)
def _client(monkeypatch):
    """Mỗi test gắn override riêng rồi trả lại nguyên trạng (không giẫm test khác)."""

    _session.query(ExamGrading).delete()
    _session.commit()

    def _get_db():
        yield _session

    def _current_user():
        return _session.get(User, 1)

    monkeypatch.setenv("EXAM_GRADER_AI_ENABLED", "0")
    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_current_user_optional] = _current_user
    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_rubric_endpoint_lists_quarter_point_rules(_client):
    response = _client.get("/api/exam/rubric")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["max_score"] == 10
    assert data["default_points"] == 0.25
    codes = {rule["code"] for rule in data["rules"]}
    assert "thieu_dieu_kien_xac_dinh" in codes
    assert "quen_truong_hop_a_bang_0" in codes


def test_grade_json_returns_deductions_and_saves_history(_client):
    response = _client.post(
        "/api/exam/grade",
        json={
            "question": r"Giải phương trình $\sqrt{2x-1} = x-2$",
            "student_solution": (
                "Bước 1: Bình phương hai vế: x^2 - 6x + 5 = 0 <=> x = 1 hoặc x = 5\n"
                "Vậy x = 1 hoặc x = 5."
            ),
            "grade": "lop10",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["score"] == 9.25
    assert data["max_score"] == 10.0
    assert data["graded"] is True
    codes = [item["code"] for item in data["deductions"]]
    assert "thieu_dieu_kien_xac_dinh" in codes
    assert "nghiem_ngoai_lai" in codes
    for item in data["deductions"]:
        assert item["points"] >= 0.25
        assert item["evidence"] and item["fix"] and item["label"]
    assert data["ocr_text"] == ""
    assert data["saved"] is True
    assert data["id"]

    history = _client.get("/api/exam/history")
    assert history.status_code == 200, history.text
    body = history.json()
    assert body["total"] == 1
    assert body["items"][0]["score"] == 9.25
    assert body["items"][0]["question"].startswith("Giải phương trình")
    assert len(body["items"][0]["deductions"]) == len(data["deductions"])


def test_grade_from_image_uses_handwriting_ocr(_client, monkeypatch):
    captured = {}

    def _fake_ocr(upload):
        captured["content_type"] = upload.content_type
        return {
            "text": "Bước 1: x^2 - 4 = 0 <=> x = 2 hoặc x = -2\nVậy x = 2 hoặc x = -2.",
            "provider": "fake-ocr",
            "model": "fake",
            "warning": "",
        }

    monkeypatch.setattr("app.api.exam.run_handwriting_ocr", _fake_ocr)
    response = _client.post(
        "/api/exam/grade",
        data={"question": "Giải phương trình x^2 - 4 = 0", "grade": "thpt"},
        files={"student_image": ("bai-lam.png", b"\x89PNG fake", "image/png")},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert captured["content_type"] == "image/png"
    assert data["ocr_text"].startswith("Bước 1: x^2 - 4 = 0")
    assert data["student_solution"] == data["ocr_text"]
    assert data["grade"] == "thpt"
    assert data["score"] == 10.0


def test_image_without_readable_text_returns_400(_client, monkeypatch):
    monkeypatch.setattr(
        "app.api.exam.run_handwriting_ocr",
        lambda upload: {"text": "", "provider": None, "model": None, "warning": "Ảnh mờ"},
    )
    response = _client.post(
        "/api/exam/grade",
        data={"question": "Giải phương trình x^2 - 4 = 0"},
        files={"student_image": ("bai-lam.png", b"\x89PNG fake", "image/png")},
    )
    assert response.status_code == 400
    assert "Không đọc được chữ" in response.json()["detail"]


def test_grade_without_login_does_not_save_history(_client, monkeypatch):
    app.dependency_overrides[get_current_user_optional] = lambda: None
    response = _client.post(
        "/api/exam/grade",
        json={
            "question": "Giải phương trình 2x + 3 = 7",
            "student_solution": "Bước 1: 2x = 4\nVậy x = 2.",
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["saved"] is False
    assert data["id"] is None
    assert _session.query(ExamGrading).count() == 0
    history = _client.get("/api/exam/history")
    assert history.status_code == 200
    assert history.json()["items"] == []


def test_grade_validates_missing_fields(_client):
    missing_question = _client.post(
        "/api/exam/grade", json={"question": "", "student_solution": "x = 2"}
    )
    assert missing_question.status_code == 400
    missing_solution = _client.post(
        "/api/exam/grade", json={"question": "Giải phương trình x^2 = 4", "student_solution": ""}
    )
    assert missing_solution.status_code == 400
