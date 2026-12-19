"""Test API /api/visualizations (TestClient + SQLite tạm, không gọi LLM)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.api import visualizations as visualizations_api  # noqa: E402
from app.core.security import (  # noqa: E402
    get_current_user,
    get_current_user_optional,
    get_db as security_get_db,
)
from app.db.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.visualization import Visualization  # noqa: E402

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)
Base.metadata.create_all(bind=engine)

session = TestingSession()
session.add_all(
    [
        User(
            id=1,
            email="viz-owner@example.com",
            username="viz-owner",
            hashed_password="x",
            is_active=True,
            is_superuser=False,
        ),
        User(
            id=2,
            email="viz-other@example.com",
            username="viz-other",
            hashed_password="x",
            is_active=True,
            is_superuser=False,
        ),
    ]
)
session.commit()

USERS_BY_TOKEN = {"owner-token": 1, "other-token": 2}


def _get_db_override():
    yield session


def _token_from_header(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    prefix, _, token = authorization.partition(" ")
    if prefix.lower() != "bearer":
        return None
    return token.strip() or None


def _current_user_override(authorization: Optional[str] = None):
    token = _token_from_header(authorization)
    user_id = USERS_BY_TOKEN.get(token or "")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập")
    return session.get(User, user_id)


# FastAPI inject header thủ công ở dependency override bên dưới.
from fastapi import Header  # noqa: E402


def _override_required_user(authorization: Optional[str] = Header(default=None)):
    return _current_user_override(authorization)


def _override_optional_user(authorization: Optional[str] = Header(default=None)):
    try:
        return _current_user_override(authorization)
    except HTTPException:
        return None


client = TestClient(app)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _with_overrides():
    """Cài dependency override theo từng test và khôi phục nguyên trạng cho module khác."""
    saved = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _get_db_override
    app.dependency_overrides[security_get_db] = _get_db_override
    app.dependency_overrides[get_current_user] = _override_required_user
    app.dependency_overrides[get_current_user_optional] = _override_optional_user
    try:
        yield
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


@pytest.fixture(autouse=True)
def _clean_and_reset():
    session.query(Visualization).delete()
    session.commit()
    visualizations_api._RATE_BUCKETS.clear()
    yield
    session.query(Visualization).delete()
    session.commit()
    visualizations_api._RATE_BUCKETS.clear()


def _spec(expression: str = "x^2 - 2*x - 3", **overrides) -> dict:
    spec = {
        "version": "1.0",
        "template": "test",
        "title": "Parabol",
        "kind": "graph2d",
        "expressions": [
            {
                "id": "f1",
                "kind": "explicit",
                "expression": expression,
                "color": "#4f46e5",
                "visible": True,
                "weight": 2.5,
            }
        ],
        "parameters": [],
        "viewport": {"x": [-5, 5], "y": [-6, 10]},
        "markers": [],
        "analysis": {},
        "geometry": {},
        "step_ids": [],
        "caption": "",
        "source": "manual",
    }
    spec.update(overrides)
    return spec


def test_validate_endpoint_good_and_bad_spec():
    ok = client.post("/api/visualizations/validate", json={"spec": _spec()})
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["valid"] is True
    assert body["errors"] == []

    bad = client.post(
        "/api/visualizations/validate",
        json={"spec": _spec("__import__('os')")},
    )
    assert bad.status_code == 200
    assert bad.json()["valid"] is False
    assert bad.json()["errors"]


def test_from_expression_and_evaluate():
    res = client.post(
        "/api/visualizations/from-expression",
        json={"expression": "x^2 - 2*x - 3", "kind": "explicit", "parameters": {"a": 1}},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["errors"] == []
    assert data["samples"]["f1"]
    assert any(m["kind"] == "root" for m in data["markers"])
    assert data["analysis"]["vertex"] == {"x": 1.0, "y": -4.0}

    parametric = client.post(
        "/api/visualizations/from-expression",
        json={
            "expression": "",
            "kind": "parametric",
            "x_expression": "3*cos(t)",
            "y_expression": "3*sin(t)",
        },
    )
    assert parametric.status_code == 200, parametric.text
    assert parametric.json()["samples"]["f1"]

    implicit = client.post(
        "/api/visualizations/from-expression",
        json={"expression": "x^2 + y^2 = 9", "kind": "implicit"},
    )
    assert implicit.status_code == 200, implicit.text
    assert len(implicit.json()["samples"]["f1"]) > 20

    empty_polar = client.post(
        "/api/visualizations/from-expression",
        json={"expression": "", "kind": "polar"},
    )
    assert empty_polar.status_code == 422

    bad = client.post(
        "/api/visualizations/from-expression",
        json={"expression": "open('secret')", "kind": "explicit"},
    )
    assert bad.status_code == 422

    spec = _spec(
        "a*x^2 - 4",
        parameters=[
            {"name": "a", "value": 1, "min": -5, "max": 5, "step": 0.1, "label": ""}
        ],
    )
    ev = client.post(
        "/api/visualizations/evaluate",
        json={"spec": spec, "parameters": {"a": -1}, "include_samples": True},
    )
    assert ev.status_code == 200, ev.text
    ev_data = ev.json()
    assert ev_data["spec"]["parameters"][0]["value"] == -1
    assert [m for m in ev_data["markers"] if m["kind"] == "root"] == []
    vertex = next(m for m in ev_data["markers"] if m["kind"] == "vertex")
    assert vertex["y"] == pytest.approx(-4.0)
    assert ev_data["samples"]["f1"]


def test_save_requires_auth_and_validates_spec():
    unauth = client.post(
        "/api/visualizations",
        json={"title": "A", "spec": _spec(), "visibility": "private"},
    )
    assert unauth.status_code == 401

    invalid = client.post(
        "/api/visualizations",
        headers=_auth("owner-token"),
        json={"title": "A", "spec": _spec("__import__('os')"), "visibility": "private"},
    )
    assert invalid.status_code == 422


def test_crud_and_visibility_access_control():
    created = client.post(
        "/api/visualizations",
        headers=_auth("owner-token"),
        json={
            "title": "Parabol của tôi",
            "spec": _spec(
                "a*x^2 - 4",
                parameters=[
                    {"name": "a", "value": 1, "min": -5, "max": 5, "step": 0.1, "label": ""}
                ],
            ),
            "visibility": "private",
            "source": "studio",
            "problem_hash": "abc123",
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    viz_id = item["id"]
    assert item["owner_id"] == 1
    assert item["visibility"] == "private"
    assert item["spec"]["version"] == "1.0"
    assert item["spec"]["markers"]  # backend đã tính marker trước khi lưu

    # Private: chủ sở hữu xem được, người khác và khách nhận 404.
    assert client.get(f"/api/visualizations/{viz_id}", headers=_auth("owner-token")).status_code == 200
    assert client.get(f"/api/visualizations/{viz_id}", headers=_auth("other-token")).status_code == 404
    assert client.get(f"/api/visualizations/{viz_id}").status_code == 404
    assert client.get("/api/visualizations/public").json()["total"] == 0

    # Danh sách của tôi chỉ trả hình của tôi.
    mine = client.get("/api/visualizations", headers=_auth("owner-token"))
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    other_list = client.get("/api/visualizations", headers=_auth("other-token"))
    assert other_list.json()["total"] == 0

    # Người khác không được sửa/xoá.
    assert (
        client.patch(
            f"/api/visualizations/{viz_id}",
            headers=_auth("other-token"),
            json={"visibility": "public"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/visualizations/{viz_id}", headers=_auth("other-token")).status_code == 403

    # Chủ sở hữu đổi sang unlisted → ai có link cũng xem được, chưa lên gallery public.
    unlisted = client.patch(
        f"/api/visualizations/{viz_id}",
        headers=_auth("owner-token"),
        json={"visibility": "unlisted"},
    )
    assert unlisted.status_code == 200
    assert unlisted.json()["visibility"] == "unlisted"
    assert client.get(f"/api/visualizations/{viz_id}").status_code == 200
    assert client.get("/api/visualizations/public").json()["total"] == 0

    # Chủ sở hữu đổi sang public → xuất hiện trong gallery public.
    public = client.patch(
        f"/api/visualizations/{viz_id}",
        headers=_auth("owner-token"),
        json={"visibility": "public", "title": "Parabol công khai"},
    )
    assert public.status_code == 200
    assert public.json()["title"] == "Parabol công khai"
    gallery = client.get("/api/visualizations/public")
    assert gallery.json()["total"] == 1
    assert gallery.json()["items"][0]["id"] == viz_id

    # Cập nhật spec qua PATCH cũng được backend kiểm chứng lại.
    bad_patch = client.patch(
        f"/api/visualizations/{viz_id}",
        headers=_auth("owner-token"),
        json={"spec": _spec("__import__('os')")},
    )
    assert bad_patch.status_code == 422

    good_patch = client.patch(
        f"/api/visualizations/{viz_id}",
        headers=_auth("owner-token"),
        json={"spec": _spec("x^2 - 9")},
    )
    assert good_patch.status_code == 200
    assert good_patch.json()["spec"]["expressions"][0]["expression"] == "x^2 - 9"

    deleted = client.delete(
        f"/api/visualizations/{viz_id}", headers=_auth("owner-token")
    )
    assert deleted.status_code == 204
    assert client.get(f"/api/visualizations/{viz_id}").status_code == 404


def test_guest_rate_limit(monkeypatch):
    monkeypatch.setattr(visualizations_api, "_RATE_LIMIT", 3)
    headers = {"x-forwarded-for": "203.0.113.9"}
    for _ in range(3):
        res = client.post(
            "/api/visualizations/validate",
            headers=headers,
            json={"spec": _spec()},
        )
        assert res.status_code == 200
    limited = client.post(
        "/api/visualizations/validate",
        headers=headers,
        json={"spec": _spec()},
    )
    assert limited.status_code == 429
    # Client khác không bị ảnh hưởng.
    other = client.post(
        "/api/visualizations/validate",
        headers={"x-forwarded-for": "203.0.113.10"},
        json={"spec": _spec()},
    )
    assert other.status_code == 200
