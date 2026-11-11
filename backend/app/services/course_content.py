"""Nạp nội dung khóa học từ ``app/content/courses/*.json`` vào DB.

Upsert theo ``slug`` để thêm/ sửa nội dung mà không xoá DB và không mất tiến
độ người học. Chạy lúc startup, idempotent.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from app.models.course import Chapter, Course, Lesson

CONTENT_DIR = Path(__file__).resolve().parents[1] / "content" / "courses"


def load_course_payloads() -> list[dict[str, Any]]:
    if not CONTENT_DIR.exists():
        return []
    payloads: list[dict[str, Any]] = []
    for path in sorted(CONTENT_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and data.get("slug"):
            payloads.append(data)
    payloads.sort(key=lambda item: (item.get("order_index", 0), item.get("grade", 0)))
    return payloads


def _dump(value: Any) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False)


def upsert_courses(db) -> dict[str, int]:
    """Đồng bộ nội dung JSON vào DB. Trả về số khóa học đã tạo/cập nhật."""
    payloads = load_course_payloads()
    if not payloads:
        return {"courses": 0, "chapters": 0, "lessons": 0, "removed": 0}

    created_courses = 0
    chapter_total = 0
    lesson_total = 0

    for payload in payloads:
        slug = str(payload["slug"]).strip()
        course = db.query(Course).filter(Course.slug == slug).first()
        if course is None:
            course = Course(slug=slug, title=payload.get("title") or slug)
            db.add(course)
            db.flush()
            created_courses += 1

        course.title = payload.get("title") or course.title
        course.description = payload.get("description")
        course.subject = payload.get("subject") or "Toán"
        course.level = payload.get("level")
        course.grade = payload.get("grade")
        course.stage = payload.get("stage")
        course.order_index = int(payload.get("order_index", 0))
        course.is_published = True

        for chapter_index, chapter_payload in enumerate(payload.get("chapters") or []):
            chapter_slug = str(chapter_payload.get("slug") or f"{slug}-ch{chapter_index + 1}")
            chapter = (
                db.query(Chapter)
                .filter(Chapter.course_id == course.id, Chapter.slug == chapter_slug)
                .first()
            )
            if chapter is None:
                chapter = Chapter(course_id=course.id, slug=chapter_slug, title="")
                db.add(chapter)
                db.flush()
            chapter.title = chapter_payload.get("title") or chapter.title
            chapter.order_index = int(chapter_payload.get("order_index", chapter_index))
            chapter_total += 1

            for lesson_index, lesson_payload in enumerate(chapter_payload.get("lessons") or []):
                lesson_slug = str(
                    lesson_payload.get("slug") or f"{chapter_slug}-b{lesson_index + 1}"
                )
                lesson = (
                    db.query(Lesson)
                    .filter(Lesson.chapter_id == chapter.id, Lesson.slug == lesson_slug)
                    .first()
                )
                if lesson is None:
                    # DB cũ chưa có slug: khớp theo tiêu đề để giữ nguyên bản ghi.
                    lesson = (
                        db.query(Lesson)
                        .filter(
                            Lesson.chapter_id == chapter.id,
                            Lesson.title == (lesson_payload.get("title") or ""),
                        )
                        .first()
                    )
                if lesson is None:
                    lesson = Lesson(
                        chapter_id=chapter.id,
                        title=lesson_payload.get("title") or "",
                        content="",
                    )
                    db.add(lesson)
                    db.flush()

                lesson.slug = lesson_slug
                lesson.title = lesson_payload.get("title") or lesson.title
                lesson.content = str(lesson_payload.get("content") or "")
                lesson.summary = lesson_payload.get("summary")
                lesson.objectives_json = _dump(lesson_payload.get("objectives") or [])
                lesson.formulas_json = _dump(lesson_payload.get("formulas") or [])
                lesson.examples_json = _dump(lesson_payload.get("examples") or [])
                lesson.practice_json = _dump(lesson_payload.get("practice") or {})
                lesson.estimated_minutes = int(lesson_payload.get("estimated_minutes") or 10)
                lesson.order_index = int(lesson_payload.get("order_index", lesson_index))
                lesson_total += 1

    # Dọn khóa seed cũ (được tạo trước khi có slug) — chỉ khi không còn bài nào
    # người học đã hoàn thành, tránh xoá mất tiến độ thật.
    removed = 0
    from app.models.course import LessonProgress

    for legacy in db.query(Course).filter(Course.slug.is_(None)).all():
        lesson_ids = [lesson.id for chapter in legacy.chapters for lesson in chapter.lessons]
        has_progress = (
            db.query(LessonProgress.id)
            .filter(LessonProgress.lesson_id.in_(lesson_ids))
            .first()
            is not None
            if lesson_ids
            else False
        )
        if not has_progress:
            db.delete(legacy)
            removed += 1

    db.commit()
    return {
        "courses": created_courses,
        "chapters": chapter_total,
        "lessons": lesson_total,
        "removed": removed,
    }


def safe_json(value: Optional[str], fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback
    return parsed if parsed is not None else fallback
