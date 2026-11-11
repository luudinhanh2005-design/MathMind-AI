"""Test thư viện công thức: nội dung JSON, đồng bộ DB và API."""

from __future__ import annotations

import json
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
    get_current_user_optional,
    get_db,
)
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.course import Formula  # noqa: E402
from app.services.course_content import upsert_courses  # noqa: E402
from app.services.formula_content import (  # noqa: E402
    CONTENT_DIR,
    load_formula_payloads,
    upsert_formulas,
)

STAGES = {"mam_non", "tieu_hoc", "thcs", "thpt"}

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False)
session = TestingSession()
Base.metadata.create_all(bind=engine)
upsert_courses(session)
upsert_formulas(session)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_state():
    """Ghi đè dependency rồi khôi phục để không ảnh hưởng file test khác."""
    overrides = app.dependency_overrides
    saved = dict(overrides)

    def _session_override():
        yield session

    def _guest_override():
        return None

    overrides.clear()
    overrides[get_db] = _session_override
    overrides[get_current_user_optional] = _guest_override

    yield

    overrides.clear()
    overrides.update(saved)


def _all_payloads() -> list[dict]:
    return load_formula_payloads()


def test_content_files_are_present_and_large_enough():
    files = sorted(CONTENT_DIR.glob("*.json"))
    assert len(files) >= 8


def test_content_entries_are_valid():
    payloads = _all_payloads()
    assert 120 <= len(payloads) <= 200

    slugs = [item["slug"] for item in payloads]
    names = [item["name"] for item in payloads]
    assert len(set(slugs)) == len(slugs), "slug bị trùng"
    assert len(set(names)) == len(names), "tên công thức bị trùng"

    for item in payloads:
        assert item["slug"].strip()
        assert item["name"].strip()
        assert item["latex"].strip()
        assert "$" not in item["latex"], f"{item['slug']}: LaTeX không chứa $"
        assert item["category"]
        assert 0 <= int(item["grade"]) <= 12
        assert item["stage"] in STAGES
        assert item["description"]
        assert isinstance(item["tags"], list) and item["tags"]
        assert isinstance(item["variables"], list)
        for variable in item["variables"]:
            assert set(variable) == {"symbol", "meaning"}
            assert variable["symbol"]
        assert isinstance(item["order_index"], int)


def test_content_covers_every_stage_and_category():
    payloads = _all_payloads()
    stages = {item["stage"] for item in payloads}
    categories = {item["category"] for item in payloads}
    assert stages == STAGES
    assert len(categories) >= 8


def test_upsert_is_idempotent_and_adopts_legacy_rows():
    db = TestingSession()
    try:
        db.query(Formula).delete()
        db.add(
            Formula(
                name="Tổ hợp",
                latex=r"C_n^k = \frac{n!}{k!(n-k)!}",
                category="Tổ hợp",
                description="Bản seed cũ",
            )
        )
        db.add(
            Formula(
                name="Công thức cũ không còn trong JSON",
                latex=r"x = 1",
                category="Khác",
                description="Sẽ bị dọn",
            )
        )
        db.commit()

        legacy = db.query(Formula).filter(Formula.name == "Tổ hợp").one()
        legacy_id = legacy.id

        first = upsert_formulas(db)
        second = upsert_formulas(db)

        total = db.query(Formula).count()
        adopted = db.query(Formula).filter(Formula.slug == "to-hop").one()
        assert adopted.id == legacy_id
        assert first["adopted"] == 1
        assert first["removed"] == 1
        assert first["created"] >= 149
        assert second["created"] == 0
        assert second["adopted"] == 0
        assert second["removed"] == 0
        assert total == len(_all_payloads())
        assert db.query(Formula).filter(Formula.slug.is_(None)).count() == 0
    finally:
        db.close()


def test_list_returns_all_formulas_with_detail_fields():
    response = client.get("/api/courses/formulas/list")
    assert response.status_code == 200, response.text
    formulas = response.json()
    assert len(formulas) >= 120

    sample = next(item for item in formulas if item["slug"] == "dinh-ly-pythagoras")
    assert sample["name"] == "Định lý Pythagoras"
    assert sample["latex"] == r"a^2 + b^2 = c^2"
    assert sample["grade"] == 8
    assert sample["stage"] == "thcs"
    assert sample["variables"]
    assert sample["tags"]
    assert set(sample) >= {
        "id",
        "slug",
        "name",
        "latex",
        "category",
        "description",
        "grade",
        "stage",
        "variables",
        "tags",
        "lesson",
    }


def test_list_filters_by_stage_category_and_grade():
    stage_response = client.get("/api/courses/formulas/list", params={"stage": "thcs"})
    assert stage_response.status_code == 200
    stage_items = stage_response.json()
    assert stage_items
    assert {item["stage"] for item in stage_items} == {"thcs"}

    category_response = client.get(
        "/api/courses/formulas/list", params={"category": "Hình học"}
    )
    assert category_response.status_code == 200
    category_items = category_response.json()
    assert category_items
    assert {item["category"] for item in category_items} == {"Hình học"}

    grade_response = client.get("/api/courses/formulas/list", params={"grade": 12})
    assert grade_response.status_code == 200
    grade_items = grade_response.json()
    assert grade_items
    assert {item["grade"] for item in grade_items} == {12}


def test_search_is_accent_insensitive():
    with_accent = client.get(
        "/api/courses/formulas/list", params={"q": "phương trình bậc hai"}
    )
    without_accent = client.get(
        "/api/courses/formulas/list", params={"q": "phuong trinh bac hai"}
    )
    assert with_accent.status_code == 200
    assert without_accent.status_code == 200
    names = {item["slug"] for item in without_accent.json()}
    assert "cong-thuc-nghiem-bac-hai" in names
    assert names == {item["slug"] for item in with_accent.json()}


def test_detail_returns_related_lesson():
    response = client.get("/api/courses/formulas/to-hop")
    assert response.status_code == 200, response.text
    formula = response.json()
    assert formula["slug"] == "to-hop"
    assert formula["lesson"]["slug"] == "toan-11-hoan-vi-chinh-hop"
    assert formula["lesson"]["course_slug"] == "toan-11"
    assert formula["lesson"]["title"]


def test_detail_unknown_slug_returns_404():
    response = client.get("/api/courses/formulas/khong-ton-tai")
    assert response.status_code == 404
