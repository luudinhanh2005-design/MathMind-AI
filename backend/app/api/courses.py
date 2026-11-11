"""API routes for courses and formula library."""

from __future__ import annotations

import unicodedata
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user_optional, get_db
from app.models.course import Chapter, Course, Formula, Lesson, LessonProgress
from app.models.user import User
from app.schemas.course import (
    ChapterOut,
    CourseDetailOut,
    CourseOut,
    ExampleItem,
    FormulaItem,
    FormulaOut,
    LessonBrief,
    LessonCompleteOut,
    LessonOut,
    NeighborLesson,
    PracticeConfigOut,
)
from app.services.course_content import safe_json
from app.services.xp import award_activity_xp, get_or_create_stats

router = APIRouter()

XP_LESSON_LOWER = 10  # mầm non – lớp 5
XP_LESSON_UPPER = 15  # lớp 6 – 12


def _lesson_xp(grade: Optional[int]) -> int:
    if grade is not None and grade <= 5:
        return XP_LESSON_LOWER
    return XP_LESSON_UPPER


def _normalize_text(value: str) -> str:
    """Chuẩn hoá tiếng Việt để tìm kiếm không phân biệt dấu."""
    text = unicodedata.normalize("NFD", str(value or ""))
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return text.replace("đ", "d").replace("Đ", "D").lower()


def _formula_lesson(db: Session, lesson_slug: Optional[str], cache: dict) -> Optional[dict]:
    if not lesson_slug:
        return None
    if lesson_slug in cache:
        return cache[lesson_slug]
    lesson = db.query(Lesson).filter(Lesson.slug == lesson_slug).first()
    payload = None
    if lesson is not None:
        chapter = lesson.chapter
        course = chapter.course if chapter is not None else None
        payload = {
            "slug": lesson.slug,
            "title": lesson.title,
            "course_slug": course.slug if course is not None else None,
        }
    cache[lesson_slug] = payload
    return payload


def _formula_out(db: Session, formula: Formula, cache: dict) -> dict:
    variables = [
        variable
        for variable in safe_json(formula.variables_json, [])
        if isinstance(variable, dict) and variable.get("symbol")
    ]
    tags = [tag for tag in safe_json(formula.tags_json, []) if isinstance(tag, str)]
    return {
        "id": formula.id,
        "slug": formula.slug,
        "name": formula.name,
        "latex": formula.latex,
        "category": formula.category,
        "description": formula.description,
        "grade": formula.grade,
        "stage": formula.stage,
        "variables": variables,
        "tags": tags,
        "lesson": _formula_lesson(db, formula.lesson_slug, cache),
    }


def _ordered_lessons(course: Course) -> list[Lesson]:
    chapters = sorted(course.chapters, key=lambda item: (item.order_index, item.id))
    lessons: list[Lesson] = []
    for chapter in chapters:
        lessons.extend(sorted(chapter.lessons, key=lambda item: (item.order_index, item.id)))
    return lessons


def _completed_ids(db: Session, user: Optional[User], lesson_ids: list[int]) -> set[int]:
    if user is None or not lesson_ids:
        return set()
    rows = (
        db.query(LessonProgress.lesson_id)
        .filter(
            LessonProgress.user_id == user.id,
            LessonProgress.lesson_id.in_(lesson_ids),
            LessonProgress.status == "completed",
        )
        .all()
    )
    return {row[0] for row in rows}


def _course_summary(
    course: Course, completed: set[int], lessons: list[Lesson]
) -> dict:
    total = len(lessons)
    done = sum(1 for lesson in lessons if lesson.id in completed)
    last_done = None
    for lesson in lessons:
        if lesson.id in completed:
            last_done = lesson
    next_lesson = next((lesson for lesson in lessons if lesson.id not in completed), None)
    return {
        "id": course.id,
        "slug": course.slug,
        "title": course.title,
        "description": course.description,
        "subject": course.subject,
        "level": course.level,
        "grade": course.grade,
        "stage": course.stage,
        "order_index": course.order_index,
        "chapters_count": len(course.chapters),
        "lessons_count": total,
        "completed_lessons": done,
        "progress_percent": round(done / total * 100, 1) if total else 0.0,
        "last_lesson_slug": (last_done or next_lesson).slug if (last_done or next_lesson) else None,
        "_next_lesson_slug": next_lesson.slug if next_lesson else None,
    }


def _find_course(db: Session, identifier: str) -> Course:
    course = None
    if str(identifier).isdigit():
        course = db.query(Course).filter(Course.id == int(identifier)).first()
    if course is None:
        course = db.query(Course).filter(Course.slug == str(identifier)).first()
    if course is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khóa học")
    return course


def _find_lesson(db: Session, identifier: str) -> Lesson:
    lesson = None
    if str(identifier).isdigit():
        lesson = db.query(Lesson).filter(Lesson.id == int(identifier)).first()
    if lesson is None:
        lesson = db.query(Lesson).filter(Lesson.slug == str(identifier)).first()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học")
    return lesson


@router.get("", response_model=List[CourseOut], tags=["courses"])
@router.get("/", response_model=List[CourseOut], include_in_schema=False)
def list_courses(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    courses = (
        db.query(Course)
        .filter(Course.is_published == True)  # noqa: E712 - SQLAlchemy
        .order_by(Course.order_index, Course.grade, Course.id)
        .all()
    )
    all_lessons = {course.id: _ordered_lessons(course) for course in courses}
    lesson_ids = [lesson.id for lessons in all_lessons.values() for lesson in lessons]
    completed = _completed_ids(db, current_user, lesson_ids)

    result = []
    for course in courses:
        summary = _course_summary(course, completed, all_lessons[course.id])
        summary.pop("_next_lesson_slug", None)
        result.append(summary)
    return result


@router.get("/lessons/{identifier}", response_model=LessonOut, tags=["courses"])
def get_lesson(
    identifier: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    lesson = _find_lesson(db, identifier)
    chapter = db.query(Chapter).filter(Chapter.id == lesson.chapter_id).first()
    if chapter is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học")
    course = db.query(Course).filter(Course.id == chapter.course_id).first()
    if course is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khóa học")

    ordered = _ordered_lessons(course)
    index = next((i for i, item in enumerate(ordered) if item.id == lesson.id), -1)
    prev_lesson = ordered[index - 1] if index > 0 else None
    next_lesson = ordered[index + 1] if 0 <= index < len(ordered) - 1 else None

    completed = _completed_ids(db, current_user, [lesson.id])
    practice = safe_json(lesson.practice_json, {}) or {}
    if not isinstance(practice, dict):
        practice = {}

    return LessonOut(
        id=lesson.id,
        slug=lesson.slug,
        title=lesson.title,
        summary=lesson.summary,
        content=lesson.content or "",
        chapter_id=chapter.id,
        chapter_title=chapter.title,
        course_id=course.id,
        course_slug=course.slug,
        course_title=course.title,
        grade=course.grade,
        objectives=[str(item) for item in safe_json(lesson.objectives_json, [])],
        formulas=[FormulaItem(**item) for item in safe_json(lesson.formulas_json, []) if isinstance(item, dict)],
        examples=[ExampleItem(**item) for item in safe_json(lesson.examples_json, []) if isinstance(item, dict)],
        practice=PracticeConfigOut(
            mode=str(practice.get("mode") or "bank"),
            topic=practice.get("topic"),
            difficulty=practice.get("difficulty"),
            grade=practice.get("grade", course.grade),
            strand=practice.get("strand"),
            count=int(practice.get("count") or 4),
        ),
        estimated_minutes=lesson.estimated_minutes,
        is_completed=lesson.id in completed,
        prev_lesson=(
            NeighborLesson(slug=prev_lesson.slug, title=prev_lesson.title)
            if prev_lesson
            else None
        ),
        next_lesson=(
            NeighborLesson(slug=next_lesson.slug, title=next_lesson.title)
            if next_lesson
            else None
        ),
    )


@router.post("/lessons/{lesson_id}/complete", response_model=LessonCompleteOut, tags=["courses"])
def complete_lesson(
    lesson_id: int,
    seconds_spent: Optional[int] = Query(default=None, ge=0),
    current_user: User = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Đánh dấu hoàn thành bài học. Chỉ cộng XP ở lần đầu (idempotent)."""
    if current_user is None:
        raise HTTPException(status_code=401, detail="Cần đăng nhập để lưu tiến độ")

    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if lesson is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học")
    chapter = db.query(Chapter).filter(Chapter.id == lesson.chapter_id).first()
    course = db.query(Course).filter(Course.id == chapter.course_id).first() if chapter else None

    progress = (
        db.query(LessonProgress)
        .filter(
            LessonProgress.user_id == current_user.id,
            LessonProgress.lesson_id == lesson.id,
        )
        .first()
    )
    first_time = progress is None or progress.status != "completed"

    if progress is None:
        progress = LessonProgress(
            user_id=current_user.id,
            lesson_id=lesson.id,
            status="completed",
            seconds_spent=seconds_spent,
            xp_awarded=0,
            completed_at=datetime.utcnow(),
        )
        db.add(progress)
    else:
        progress.status = "completed"
        progress.completed_at = progress.completed_at or datetime.utcnow()
        if seconds_spent is not None:
            progress.seconds_spent = (progress.seconds_spent or 0) + seconds_spent

    xp = _lesson_xp(course.grade if course else None) if first_time else 0
    if xp:
        progress.xp_awarded = (progress.xp_awarded or 0) + xp
    db.commit()

    stats = award_activity_xp(db, current_user, xp) if xp else None
    stats = stats or get_or_create_stats(db, current_user.id)
    db.commit()

    return LessonCompleteOut(
        lesson_id=lesson.id,
        is_completed=True,
        xp_awarded=xp,
        total_xp=stats.xp,
        level=stats.level,
        streak_days=stats.streak_days,
    )


@router.get("/{identifier}", response_model=CourseDetailOut, tags=["courses"])
def get_course(
    identifier: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    course = _find_course(db, identifier)
    lessons = _ordered_lessons(course)
    completed = _completed_ids(db, current_user, [lesson.id for lesson in lessons])
    summary = _course_summary(course, completed, lessons)
    next_slug = summary.pop("_next_lesson_slug", None)

    chapters = []
    for chapter in sorted(course.chapters, key=lambda item: (item.order_index, item.id)):
        chapters.append(
            ChapterOut(
                id=chapter.id,
                slug=chapter.slug,
                title=chapter.title,
                order_index=chapter.order_index,
                lessons=[
                    LessonBrief(
                        id=lesson.id,
                        slug=lesson.slug,
                        title=lesson.title,
                        order_index=lesson.order_index,
                        estimated_minutes=lesson.estimated_minutes,
                        is_completed=lesson.id in completed,
                    )
                    for lesson in sorted(chapter.lessons, key=lambda item: (item.order_index, item.id))
                ],
            )
        )

    return CourseDetailOut(
        **summary,
        chapters=chapters,
        next_lesson_slug=next_slug,
    )


@router.get("/formulas/list", tags=["courses"])
def list_formulas(
    q: Optional[str] = Query(None, description="Từ khoá tên, mô tả, tag, LaTeX"),
    category: Optional[str] = Query(None),
    stage: Optional[str] = Query(None),
    grade: Optional[int] = Query(None, ge=0, le=12),
    db=Depends(get_db),
):
    """Danh sách công thức, lọc theo từ khoá / chủ đề / cấp học / lớp."""
    query = db.query(Formula).filter(Formula.is_published.is_(True))

    if category:
        query = query.filter(Formula.category == category)
    if stage:
        query = query.filter(Formula.stage == stage)
    if grade is not None:
        query = query.filter(Formula.grade == grade)

    formulas = query.order_by(
        Formula.order_index,
        Formula.grade,
        Formula.name,
    ).all()

    lesson_cache: dict[str, Optional[dict]] = {}
    results = [_formula_out(db, formula, lesson_cache) for formula in formulas]

    term = _normalize_text(q or "")
    if term:
        results = [
            item
            for item in results
            if term
            in _normalize_text(
                " ".join(
                    [
                        item["name"],
                        item["category"] or "",
                        item["description"] or "",
                        item["latex"],
                        " ".join(item["tags"]),
                        " ".join(variable["symbol"] for variable in item["variables"]),
                    ]
                )
            )
        ]

    return results


@router.get("/formulas/{slug}", response_model=FormulaOut, tags=["courses"])
def get_formula(slug: str, db=Depends(get_db)):
    formula = (
        db.query(Formula)
        .filter(Formula.slug == slug, Formula.is_published.is_(True))
        .first()
    )
    if formula is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy công thức")
    return _formula_out(db, formula, {})
