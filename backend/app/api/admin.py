"""API routes for admin dashboard."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.models.practice import PracticeAttempt

router = APIRouter()


def _require_admin(current_user: User):
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Chỉ admin mới truy cập")


@router.get("/stats", tags=["admin"])
def admin_stats(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    _require_admin(current_user)
    return {
        "total_users": db.query(User).count(),
        "total_sessions": db.query(ChatSession).count(),
        "total_messages": db.query(ChatMessage).count(),
        "total_practice": db.query(PracticeAttempt).count(),
    }


@router.get("/users", tags=["admin"])
def admin_list_users(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    _require_admin(current_user)
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "username": u.username,
            "is_active": u.is_active,
            "is_superuser": u.is_superuser,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.post("/users/{user_id}/make-admin", tags=["admin"])
def admin_make_admin(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    _require_admin(current_user)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy user")
    user.is_superuser = True
    db.commit()
    return {"message": f"Đã tạo admin cho {user.username}"}
