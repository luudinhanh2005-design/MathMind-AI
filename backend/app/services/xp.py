"""Cộng XP / cập nhật streak / trao huy hiệu dùng chung cho practice và courses."""

from __future__ import annotations

from datetime import date, datetime, timedelta

from app.models.gamification import Badge, UserStats, UserBadge
from app.models.user import User


def get_or_create_stats(db, user_id: int) -> UserStats:
    stats = db.query(UserStats).filter(UserStats.user_id == user_id).first()
    if stats is None:
        stats = UserStats(user_id=user_id, xp=0, level=1, streak_days=0)
        db.add(stats)
        db.flush()
    return stats


def level_for_xp(xp: int) -> int:
    # Mỗi 100 XP = 1 level
    return max(1, xp // 100 + 1)


def award_badges(db, user: User, stats: UserStats) -> list[Badge]:
    earned: list[Badge] = []
    badges = db.query(Badge).all()
    existing_badge_ids = {ub.badge_id for ub in user.badges}
    for badge in badges:
        if badge.id in existing_badge_ids:
            continue
        if stats.xp >= badge.xp_required:
            db.add(UserBadge(user_id=user.id, badge_id=badge.id))
            earned.append(badge)
    if earned:
        db.commit()
    return earned


def award_xp(db, user: User, amount: int, *, is_correct: bool) -> UserStats:
    """Cộng XP + cập nhật streak. Gọi sau khi đã ghi nhận lượt làm bài."""
    stats = get_or_create_stats(db, user.id)
    stats.xp += max(0, amount)
    stats.level = level_for_xp(stats.xp)
    stats.total_solved += 1
    if is_correct:
        stats.total_correct += 1

    today = date.today()
    last = stats.last_activity_date.date() if stats.last_activity_date else None
    if last is None:
        stats.streak_days = 1
    elif last == today:
        pass
    elif last == today - timedelta(days=1):
        stats.streak_days += 1
    else:
        stats.streak_days = 1
    stats.last_activity_date = datetime.utcnow()

    db.commit()
    db.refresh(stats)
    award_badges(db, user, stats)
    return stats


def award_activity_xp(db, user: User, amount: int) -> UserStats:
    """Cộng XP cho hoạt động không phải 'giải bài' (vd hoàn thành bài học).

    Không tăng ``total_solved`` để thống kê số câu đã làm vẫn chính xác.
    """
    stats = get_or_create_stats(db, user.id)
    stats.xp += max(0, amount)
    stats.level = level_for_xp(stats.xp)

    today = date.today()
    last = stats.last_activity_date.date() if stats.last_activity_date else None
    if last is None:
        stats.streak_days = 1
    elif last == today:
        pass
    elif last == today - timedelta(days=1):
        stats.streak_days += 1
    else:
        stats.streak_days = 1
    stats.last_activity_date = datetime.utcnow()

    db.commit()
    db.refresh(stats)
    award_badges(db, user, stats)
    return stats
