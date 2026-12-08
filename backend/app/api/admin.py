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
from app.models.teacher import TeacherAssignment, TeacherClass, TeacherClassMember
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
    q: Optional[str] = None,
    role: Optional[str] = None,
    _=Depends(_require_admin),
    db=Depends(get_db),
):
    query = db.query(User)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            (User.email.ilike(like)) | (User.username.ilike(like)) | (User.full_name.ilike(like))
        )
    if role:
        query = query.filter(User.role == role.strip().lower())
    users = query.order_by(User.id).offset(skip).limit(limit).all()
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


@router.get("/parent-links", tags=["admin"])
def admin_list_parent_links(
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """Danh sách liên kết phụ huynh ↔ học sinh."""
    rows = db.query(ParentChild).order_by(ParentChild.created_at.desc()).all()
    parent_ids = {row.parent_id for row in rows}
    student_ids = {row.student_id for row in rows}
    users = {
        user.id: user
        for user in db.query(User).filter(User.id.in_(parent_ids | student_ids)).all()
    } if (parent_ids or student_ids) else {}
    result = []
    for row in rows:
        parent = users.get(row.parent_id)
        student = users.get(row.student_id)
        result.append(
            {
                "id": row.id,
                "parent_id": row.parent_id,
                "parent_username": parent.username if parent else None,
                "parent_email": parent.email if parent else None,
                "student_id": row.student_id,
                "student_username": student.username if student else None,
                "student_email": student.email if student else None,
                "created_at": row.created_at,
            }
        )
    return result


@router.delete("/parent-links/{link_id}", tags=["admin"])
def admin_delete_parent_link(
    link_id: int,
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    link = db.query(ParentChild).filter(ParentChild.id == link_id).first()
    if not link:
        raise HTTPException(status_code=404, detail="Không tìm thấy liên kết")
    db.delete(link)
    db.commit()
    return {"message": "Đã xóa liên kết", "id": link_id}


# ---------------------------------------------------------------------------
# Quản lý lớp học tập trung (admin xem/xóa mọi lớp của giáo viên)
# ---------------------------------------------------------------------------
@router.get("/classes", tags=["admin"])
def admin_list_classes(
    skip: int = 0,
    limit: int = 100,
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """Danh sách toàn bộ lớp học kèm giáo viên phụ trách và số liệu."""
    classes = (
        db.query(TeacherClass)
        .order_by(TeacherClass.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    teacher_ids = {klass.teacher_id for klass in classes}
    teachers = {
        user.id: user
        for user in db.query(User).filter(User.id.in_(teacher_ids)).all()
    } if teacher_ids else {}
    result = []
    for klass in classes:
        teacher = teachers.get(klass.teacher_id)
        result.append(
            {
                "id": klass.id,
                "name": klass.name,
                "grade": klass.grade,
                "description": klass.description,
                "teacher_id": klass.teacher_id,
                "teacher_username": teacher.username if teacher else None,
                "teacher_full_name": teacher.full_name if teacher else None,
                "member_count": db.query(TeacherClassMember)
                .filter(TeacherClassMember.klass_id == klass.id)
                .count(),
                "assignment_count": db.query(TeacherAssignment)
                .filter(TeacherAssignment.klass_id == klass.id)
                .count(),
                "created_at": klass.created_at,
            }
        )
    return result


@router.delete("/classes/{klass_id}", tags=["admin"])
def admin_delete_class(
    klass_id: int,
    _=Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """Admin xóa lớp bất kỳ (kèm thành viên/bài tập nhờ cascade)."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    db.delete(klass)
    db.commit()
    return {"message": "Đã xóa lớp", "id": klass_id}
