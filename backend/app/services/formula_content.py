"""Nạp thư viện công thức từ ``app/content/formulas/*.json`` vào DB.

Upsert theo ``slug`` để cập nhật nội dung mà không xoá DB. Các bản ghi seed cũ
(chưa có slug) được nhận nuôi theo tên, phần còn lại bị dọn. Chạy lúc startup,
idempotent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from app.models.course import Formula

CONTENT_DIR = Path(__file__).resolve().parents[1] / "content" / "formulas"


def load_formula_payloads() -> list[dict[str, Any]]:
    if not CONTENT_DIR.exists():
        return []
    payloads: list[dict[str, Any]] = []
    for path in sorted(CONTENT_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, list):
            continue
        for item in data:
            if isinstance(item, dict) and item.get("slug") and item.get("latex"):
                payloads.append(item)
    payloads.sort(
        key=lambda item: (
            item.get("stage") or "",
            item.get("grade") if item.get("grade") is not None else 99,
            item.get("category") or "",
            item.get("order_index", 0),
        )
    )
    return payloads


def _dump(value: Any) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def upsert_formulas(db) -> dict[str, int]:
    """Đồng bộ nội dung JSON vào DB. Trả về số công thức đã tạo/cập nhật."""
    payloads = load_formula_payloads()
    if not payloads:
        return {"formulas": 0, "created": 0, "adopted": 0, "removed": 0}

    created = 0
    adopted = 0
    synced = 0
    claimed_ids: set[int] = set()

    for payload in payloads:
        slug = str(payload["slug"]).strip()
        formula = db.query(Formula).filter(Formula.slug == slug).first()

        if formula is None:
            name = str(payload.get("name") or "").strip()
            if name:
                # Bản ghi seed cũ chưa có slug: nhận nuôi theo tên.
                legacy = (
                    db.query(Formula)
                    .filter(Formula.slug.is_(None), Formula.name == name)
                    .first()
                )
                if legacy is not None and legacy.id not in claimed_ids:
                    formula = legacy
                    adopted += 1

        if formula is None:
            formula = Formula(name=payload.get("name") or slug, latex=payload["latex"])
            db.add(formula)
            db.flush()
            created += 1

        claimed_ids.add(formula.id)

        formula.slug = slug
        formula.name = payload.get("name") or formula.name
        formula.latex = payload["latex"]
        formula.category = payload.get("category")
        formula.description = payload.get("description")
        formula.grade = payload.get("grade")
        formula.stage = payload.get("stage")
        formula.variables_json = _dump(payload.get("variables") or [])
        formula.tags_json = _dump(payload.get("tags") or [])
        formula.lesson_slug = payload.get("lesson_slug")
        formula.order_index = int(payload.get("order_index", 0))
        formula.is_published = bool(payload.get("is_published", True))
        synced += 1

    # Dọn các bản ghi legacy không còn tương ứng trong JSON.
    removed = 0
    legacy_query = db.query(Formula).filter(Formula.slug.is_(None))
    if claimed_ids:
        legacy_query = legacy_query.filter(~Formula.id.in_(claimed_ids))
    for legacy in legacy_query.all():
        db.delete(legacy)
        removed += 1

    db.commit()
    return {
        "formulas": synced,
        "created": created,
        "adopted": adopted,
        "removed": removed,
    }
