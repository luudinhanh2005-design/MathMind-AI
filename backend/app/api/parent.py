"""API routes cho luồng Parent: liệt học sinh, báo cáo rút con, tin nhắn, tiến độ bài học."""

from __future__ import annotations

from datetime import date, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.course import Chapter, Course, Lesson, LessonProgress
from app.models.parent import ParentChild
from app.models.practice import PracticeAttempt
from app.models.gamification import UserStats
from app.models.teacher import TeacherMessage
from app.models.user import User
from app.schemas.parent import ParentChildOut, ParentStudentOut
from app.schemas.practice import DayStat, GroupStat, PracticeStatsOut

router = APIRouter()


def require_parent(current_user: User = Depends(get_current_user)) -> User:
    """Guard cho parent: cho phép parent hoặc admin (is_superuser)."""
    if not current_user.is_superuser and (current_user.role or "student") != "parent":
        raise HTTPException(status_code=403, detail="Chỉ phụ huynh (hoặc admin) mới thực hiện thao tác này")
    return current_user


# ---------------------------------------------------------------------------
# Liệt học sinh
# ---------------------------------------------------------------------------
@router.get("/children", response_model=list[ParentStudentOut], tags=["parent"])
def list_children(
    current_user: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    """Danh sách học sinh mà user hiện tại là phụ huynh."""
    links = (
        db.query(ParentChild)
        .filter(ParentChild.parent_id == current_user.id)
        .order_by(ParentChild.created_at.desc())
        .all()
    )
    result: list[ParentStudentOut] = []
    for link in links:
        student = db.query(User).filter(User.id == link.student_id).first()
        if not student:
            continue
        result.append(
            ParentStudentOut(
                id=student.id,
                username=student.username,
                full_name=student.full_name,
                email=student.email,
                is_active=student.is_active,
            )
        )
    return result


# ---------------------------------------------------------------------------
# Báo cáo tổng hợp cho học sinh
# ---------------------------------------------------------------------------
@router.get("/children/{student_id}/stats", response_model=PracticeStatsOut, tags=["parent"])
def child_stats(
    student_id: int,
    current_user: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    """Báo cáo thống kê học tập của 1 học sinh (dành cho parent xem)."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh")

    link = (
        db.query(ParentChild)
        .filter(ParentChild.parent_id == current_user.id, ParentChild.student_id == student_id)
        .first()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Không có quyền xem báo cáo của học sinh này")

    rows = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == student_id)
        .all()
    )
    total = len(rows)
    correct = sum(1 for row in rows if row.is_correct)
    accuracy = round(correct / total * 100, 2) if total else 0.0

    def _group(key) -> list[GroupStat]:
        buckets: dict[str, list[int]] = {}
        for row in rows:
            label = key(row) or "Khác"
            entry = buckets.setdefault(label, [0, 0])
            entry[0] += 1
            entry[1] += 1 if row.is_correct else 0
        result = [
            GroupStat(label=label, total=counts[0], correct=counts[1], accuracy=round(counts[1] / counts[0] * 100, 2) if counts[0] else 0.0)
            for label, counts in buckets.items()
        ]
        result.sort(key=lambda item: item.total, reverse=True)
        return result

    day_buckets: dict[str, list[int]] = {}
    today = date.today()
    for offset in range(6, -1, -1):
        day_buckets[(today - timedelta(days=offset)).isoformat()] = [0, 0]
    for row in rows:
        if row.created_at is None:
            continue
        key = row.created_at.date().isoformat()
        if key in day_buckets:
            day_buckets[key][0] += 1
            day_buckets[key][1] += 1 if row.is_correct else 0

    stats = db.query(UserStats).filter(UserStats.user_id == student_id).first()

    return PracticeStatsOut(
        total_attempts=total,
        correct_attempts=correct,
        accuracy_percent=accuracy,
        streak_days=stats.streak_days if stats else 0,
        by_topic=_group(lambda row: row.topic),
        by_type=_group(lambda row: row.question_type or "tu_luan"),
        last7=[
            DayStat(day=day, total=counts[0], correct=counts[1])
            for day, counts in sorted(day_buckets.items())
        ],
    )


# ---------------------------------------------------------------------------
# Tiến độ bài học (dành cho parent xem)
# ---------------------------------------------------------------------------
@router.get("/children/{student_id}/lesson-progress", response_model=list[dict], tags=["parent"])
def child_lesson_progress(
    student_id: int,
    current_user: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    """Tiến độ học theo bài của học sinh (dành cho parent xem)."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh")

    link = (
        db.query(ParentChild)
        .filter(ParentChild.parent_id == current_user.id, ParentChild.student_id == student_id)
        .first()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Không có quyền xem tiến độ của học sinh này")

    rows = (
        db.query(LessonProgress)
        .filter(LessonProgress.user_id == student_id)
        .order_by(LessonProgress.updated_at.desc())
        .all()
    )
    result = []
    for lp in rows:
        lesson = db.query(Lesson).filter(Lesson.id == lp.lesson_id).first()
        if not lesson:
            continue
        chapter = db.query(Chapter).filter(Chapter.id == lesson.chapter_id).first()
        course = db.query(Course).filter(Course.id == chapter.course_id).first() if chapter else None
        result.append(
            {
                "lesson_id": lp.lesson_id,
                "lesson_title": lesson.title,
                "chapter_title": chapter.title if chapter else None,
                "course_title": course.title if course else None,
                "status": lp.status,
                "seconds_spent": lp.seconds_spent or 0,
                "xp_awarded": lp.xp_awarded or 0,
                "completed_at": lp.completed_at.isoformat() if lp.completed_at else None,
            }
        )
    return result


# ---------------------------------------------------------------------------
# Tin nhắn teacher → student (dành cho parent xem)
# ---------------------------------------------------------------------------
@router.get("/children/{student_id}/messages", response_model=list[dict], tags=["parent"])
def child_messages(
    student_id: int,
    current_user: User = Depends(require_parent),
    db: Session = Depends(get_db),
):
    """Lịch sử tin nhắn giáo viên → học sinh (dành cho parent)."""
    student = db.query(User).filter(User.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh")

    link = (
        db.query(ParentChild)
        .filter(ParentChild.parent_id == current_user.id, ParentChild.student_id == student_id)
        .first()
    )
    if not link:
        raise HTTPException(status_code=404, detail="Không có quyền xem tin nhắn của học sinh này")

    messages = (
        db.query(TeacherMessage)
        .filter(TeacherMessage.student_id == student_id)
        .order_by(TeacherMessage.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": m.id,
            "teacher_id": m.teacher_id,
            "student_id": m.student_id,
            "assignment_id": m.assignment_id,
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in messages
    ]
