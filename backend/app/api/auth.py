"""API routes for authentication."""

from __future__ import annotations

import secrets
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    authenticate_user,
    create_access_token,
    get_current_user,
    get_password_hash,
    get_user_by_email,
    get_user_by_username,
    get_db,
)
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserLogin

router = APIRouter()

# Tài khoản khách (dùng thử không cần đăng nhập) dùng email giả trong domain này.
# Không cần thêm cột DB: chỉ cần nhìn đuôi email là biết khách hay user thật.
GUEST_DOMAIN = "@guest.local"


def _is_guest(user: User) -> bool:
    return (user.email or "").lower().endswith(GUEST_DOMAIN)


def _token_for(user: User) -> dict:
    return {
        "access_token": create_access_token(data={"sub": user.username}),
        "token_type": "bearer",
    }


def _count_real_users(db: Session) -> int:
    """Đếm user thật (bỏ qua khách) để xác định admin đầu tiên."""
    return db.query(User).filter(~User.email.like(f"%{GUEST_DOMAIN}")).count()


@router.post("/register", response_model=Token, tags=["auth"])
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    if get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=400, detail="Email đã được đăng ký")
    if get_user_by_username(db, user_in.username):
        raise HTTPException(status_code=400, detail="Tên đăng nhập đã tồn tại")
    # Nguoi dung that dau tien tro thanh admin
    user = User(
        email=user_in.email,
        username=user_in.username,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        is_superuser=(_count_real_users(db) == 0),
        role=user_in.role or "student",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    # Trả luôn token để frontend đăng nhập ngay (trước đây trả UserOut -> token undefined).
    return _token_for(user)


@router.post("/guest", response_model=Token, tags=["auth"])
def guest_login(db: Session = Depends(get_db)):
    """Tạo phiên khách ẩn danh: bấm "Dùng thử miễn phí" là dùng được ngay."""
    suffix = uuid4().hex[:8]
    user = User(
        email=f"khach_{suffix}{GUEST_DOMAIN}",
        username=f"khach_{suffix}",
        hashed_password=get_password_hash(secrets.token_urlsafe(16)),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token_for(user)


@router.post("/upgrade", response_model=Token, tags=["auth"])
def upgrade_guest(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Nâng cấp tài khoản khách thành tài khoản thật, giữ nguyên XP/lịch sử."""
    if not _is_guest(current_user):
        raise HTTPException(status_code=400, detail="Tài khoản này không phải chế độ khách")

    email_owner = get_user_by_email(db, user_in.email)
    if email_owner and email_owner.id != current_user.id:
        raise HTTPException(status_code=400, detail="Email đã được đăng ký")
    username_owner = get_user_by_username(db, user_in.username)
    if username_owner and username_owner.id != current_user.id:
        raise HTTPException(status_code=400, detail="Tên đăng nhập đã tồn tại")

    first_real_user = _count_real_users(db) == 0
    current_user.email = user_in.email
    current_user.username = user_in.username
    current_user.hashed_password = get_password_hash(user_in.password)
    if user_in.full_name:
        current_user.full_name = user_in.full_name
    current_user.is_superuser = current_user.is_superuser or first_real_user
    db.commit()
    db.refresh(current_user)

    # Username đổi -> JWT cũ mất hiệu lực, phải phát token mới.
    return _token_for(current_user)


@router.post("/login", response_model=Token, tags=["auth"])
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(db, user_in.username, user_in.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không đúng",
        )
    return _token_for(user)
