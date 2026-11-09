"""API routes for admin dashboard and management."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.models.practice import PracticeAttempt
from app.models.gamification import UserStats
from app.schemas.user import UserOut

router = APIRouter()


def _require_admin(current_user: User = Depends(get_current_user)):
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Chỉ admin mới truy cập")


@router.get("/stats", tags=["admin"])
def admin_stats(
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    return {
        "total_users": db.query(User).count(),
        "total_sessions": db.query(ChatSession).count(),
        "total_messages": db.query(ChatMessage).count(),
        "total_practice": db.query(PracticeAttempt).count(),
        "total_xp": db.query(func.sum(UserStats.xp)).scalar() or 0,
    }


@router.get("/users", tags=["admin"])
def admin_list_users(
    skip: int = 0,
    limit: int = 50,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    users = db.query(User).offset(skip).limit(limit).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "full_name": u.full_name,
            "is_active": u.is_active,
            "is_superuser": u.is_superuser,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.post("/users/{user_id}/toggle-active", tags=["admin"])
def admin_toggle_active(
    user_id: int,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy user")
    user.is_active = not user.is_active
    db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.post("/users/{user_id}/toggle-superuser", tags=["admin"])
def admin_toggle_superuser(
    user_id: int,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy user")
    user.is_superuser = not user.is_superuser
    db.commit()
    return {"id": user.id, "is_superuser": user.is_superuser}


@router.delete("/users/{user_id}", tags=["admin"])
def admin_delete_user(
    user_id: int,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy user")
    if user.is_superuser:
        raise HTTPException(status_code=400, detail="Không thể xóa admin")
    db.delete(user)
    db.commit()
    return {"message": f"Đã xóa user {user_id}"}


@router.get("/sessions", tags=["admin"])
def admin_list_sessions(
    skip: int = 0,
    limit: int = 50,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    sessions = db.query(ChatSession).order_by(ChatSession.created_at.desc()).offset(skip).limit(limit).all()
    return [
        {
            "id": s.id,
            "user_id": s.user_id,
            "title": s.title,
            "created_at": s.created_at,
            "updated_at": s.updated_at,
        }
        for s in sessions
    ]
