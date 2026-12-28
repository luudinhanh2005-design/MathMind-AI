"""API routes for learning analytics."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy import case

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.practice import PracticeAttempt
from app.models.chat import ChatSession
from app.models.visualization import Visualization, VisualizationEvent

router = APIRouter()


def _date_str(dt) -> str:
    if isinstance(dt, datetime):
        return dt.date().isoformat()
    if isinstance(dt, date):
        return dt.isoformat()
    return str(dt)


@router.get("/overview", tags=["analytics"])
def analytics_overview(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Tổng quan tiến độ học tập."""
    attempts = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == current_user.id)
        .all()
    )
    total = len(attempts)
    correct = sum(1 for a in attempts if a.is_correct)
    accuracy = (correct / total * 100) if total > 0 else 0

    # Streak: đếm số ngày liên tiếp có làm bài
    unique_dates = sorted(
        {_date_str(a.created_at) for a in attempts},
        reverse=True,
    )
    streak = 0
    today = date.today()
    expected = today
    for d in unique_dates:
        if d == expected.isoformat():
            streak += 1
            expected -= timedelta(days=1)
        else:
            break

    return {
        "total_attempts": total,
        "correct_attempts": correct,
        "accuracy_percent": round(accuracy, 2),
        "streak_days": streak,
        "total_sessions": db.query(ChatSession).filter(ChatSession.user_id == current_user.id).count(),
    }


@router.get("/topics", tags=["analytics"])
def analytics_by_topic(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Phân tích theo chủ đề."""
    rows = (
        db.query(
            PracticeAttempt.topic,
            func.count(PracticeAttempt.id).label("total"),
            func.sum(case((PracticeAttempt.is_correct.is_(True), 1), else_=0)).label("correct"),
        )
        .filter(PracticeAttempt.user_id == current_user.id)
        .group_by(PracticeAttempt.topic)
        .all()
    )
    return [
        {
            "topic": row.topic or "Không xác định",
            "total": row.total,
            "correct": int(row.correct or 0),
            "accuracy": round((int(row.correct or 0) / row.total * 100) if row.total else 0, 2),
        }
        for row in rows
    ]


@router.get("/timeline", tags=["analytics"])
def analytics_timeline(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Timeline 30 ngày gần nhất."""
    cutoff = date.today() - timedelta(days=30)
    rows = (
        db.query(
            func.date(PracticeAttempt.created_at).label("day"),
            func.count(PracticeAttempt.id).label("total"),
            func.sum(case((PracticeAttempt.is_correct.is_(True), 1), else_=0)).label("correct"),
        )
        .filter(
            PracticeAttempt.user_id == current_user.id,
            PracticeAttempt.created_at >= cutoff,
        )
        .group_by(func.date(PracticeAttempt.created_at))
        .order_by(func.date(PracticeAttempt.created_at))
        .all()
    )
    return [
        {
            "date": _date_str(row.day),
            "total": row.total,
            "correct": int(row.correct or 0),
        }
        for row in rows
    ]


@router.get("/visualizations", tags=["analytics"])
def analytics_visualizations(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Thống kê tương tác với hình toán học của học sinh hiện tại."""
    rows = (
        db.query(VisualizationEvent)
        .filter(VisualizationEvent.user_id == current_user.id)
        .order_by(VisualizationEvent.created_at.desc())
        .limit(200)
        .all()
    )
    counts = {"view": 0, "save": 0, "param_change": 0}
    for row in rows:
        if row.event_type in counts:
            counts[row.event_type] += 1
    titles = {}
    viz_ids = {row.visualization_id for row in rows if row.visualization_id}
    if viz_ids:
        for viz in db.query(Visualization).filter(Visualization.id.in_(viz_ids)).all():
            titles[viz.id] = viz.title
    recent = [
        {
            "id": row.id,
            "event_type": row.event_type,
            "visualization_id": row.visualization_id,
            "title": titles.get(row.visualization_id, ""),
            "detail": row.detail or "",
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows[:20]
    ]
    return {
        "views": counts["view"],
        "saves": counts["save"],
        "param_changes": counts["param_change"],
        "total": len(rows),
        "recent": recent,
    }
