"""API routes for gamification (XP, badges, streak)."""

from __future__ import annotations

from datetime import date, datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.gamification import UserStats, Badge, UserBadge
from app.models.practice import PracticeAttempt

router = APIRouter()


def _get_or_create_stats(db, user_id: int) -> UserStats:
    stats = db.query(UserStats).filter(UserStats.user_id == user_id).first()
    if not stats:
        stats = UserStats(user_id=user_id, xp=0, level=1, streak_days=0)
        db.add(stats)
        db.commit()
        db.refresh(stats)
    return stats


def _level_for_xp(xp: int) -> int:
    # Mỗi 100 XP = 1 level
    return max(1, xp // 100 + 1)


def _award_badges(db, user: User, stats: UserStats) -> List[Badge]:
    earned = []
    badges = db.query(Badge).all()
    existing_badge_ids = {ub.badge_id for ub in user.badges}
    for badge in badges:
        if badge.id in existing_badge_ids:
            continue
        if stats.xp >= badge.xp_required:
            ub = UserBadge(user_id=user.id, badge_id=badge.id)
            db.add(ub)
            earned.append(badge)
    if earned:
        db.commit()
    return earned


@router.get("/me", tags=["gamification"])
def my_gamification(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    stats = _get_or_create_stats(db, current_user.id)
    earned_badges = [
        {
            "id": b.badge.id,
            "name": b.badge.name,
            "icon": b.badge.icon,
            "description": b.badge.description,
            "earned_at": b.earned_at,
        }
        for b in current_user.badges
    ]
    return {
        "xp": stats.xp,
        "level": stats.level,
        "streak_days": stats.streak_days,
        "total_solved": stats.total_solved,
        "total_correct": stats.total_correct,
        "progress_to_next_level": stats.xp % 100,
        "badges": earned_badges,
    }


@router.post("/award-xp", tags=["gamification"])
def award_xp(
    amount: int,
    reason: str = "solve",
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    stats = _get_or_create_stats(db, current_user.id)
    stats.xp += max(0, amount)
    stats.level = _level_for_xp(stats.xp)
    if reason == "solve":
        stats.total_solved += 1
    if reason == "correct":
        stats.total_correct += 1
    stats.last_activity_date = datetime.utcnow()
    db.commit()
    earned = _award_badges(db, current_user, stats)
    return {
        "xp": stats.xp,
        "level": stats.level,
        "new_badges": [{"name": b.name, "icon": b.icon} for b in earned],
    }


@router.get("/badges", tags=["gamification"])
def list_badges(db=Depends(get_db)):
    return [
        {
            "id": b.id,
            "name": b.name,
            "description": b.description,
            "icon": b.icon,
            "xp_required": b.xp_required,
        }
        for b in db.query(Badge).all()
    ]


@router.get("/leaderboard", tags=["gamification"])
def leaderboard(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    rows = (
        db.query(UserStats)
        .order_by(UserStats.xp.desc())
        .limit(10)
        .all()
    )
    return [
        {
            "user_id": r.user_id,
            "xp": r.xp,
            "level": r.level,
            "streak_days": r.streak_days,
            "total_solved": r.total_solved,
        }
        for r in rows
    ]
