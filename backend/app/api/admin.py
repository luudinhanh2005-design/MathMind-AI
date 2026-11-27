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
from app.models.parent import ParentChild
from app.schemas.parent import ParentChildCreate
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
            "role": u.role or "student",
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


@router.post("/users/{user_id}/role", tags=["admin"])
def admin_set_role(
    user_id: int,
    body: dict,
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """Gán vai trò cho user: student | teacher | parent | admin."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy user")
    role = str(body.get("role") or "student").strip().lower()
    if role not in {"student", "teacher", "parent", "admin"}:
        raise HTTPException(status_code=400, detail="Vai trò không hợp lệ")
    user.role = role
    db.commit()
    return {"id": user.id, "role": user.role}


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


@router.post("/parent-links", tags=["admin"])
def admin_create_parent_link(
    payload: ParentChildCreate,
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """Tạo liên kết phụ huynh ↔ học sinh (do admin tạo)."""
    parent = db.query(User).filter(User.id == payload.parent_id).first()
    if not parent:
        raise HTTPException(status_code=404, detail="Không tìm thấy phụ huynh")
    student = db.query(User).filter(User.id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh")
    if payload.parent_id == payload.student_id:
        raise HTTPException(status_code=400, detail="Không thể liên kết phụ huynh với chính mình")
    existing = (
        db.query(ParentChild)
        .filter(ParentChild.parent_id == payload.parent_id, ParentChild.student_id == payload.student_id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Liên kết này đã tồn tại")
    link = ParentChild(parent_id=payload.parent_id, student_id=payload.student_id)
    db.add(link)
    db.commit()
    db.refresh(link)
    return {"id": link.id, "parent_id": link.parent_id, "student_id": link.student_id}
