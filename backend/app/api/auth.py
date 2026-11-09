"""API routes for authentication."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    authenticate_user,
    create_access_token,
    get_password_hash,
    get_user_by_email,
    get_user_by_username,
    get_db,
)
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserLogin, Token

router = APIRouter()


@router.post("/register", response_model=UserOut, tags=["auth"])
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    if get_user_by_email(db, user_in.email):
        raise HTTPException(status_code=400, detail="Email đã được đăng ký")
    if get_user_by_username(db, user_in.username):
        raise HTTPException(status_code=400, detail="Tên đăng nhập đã tồn tại")
    # Nguoi dung dang ky dau tien tro thanh admin
    existing_users = db.query(User).count()
    user = User(
        email=user_in.email,
        username=user_in.username,
        hashed_password=get_password_hash(user_in.password),
        is_superuser=(existing_users == 0),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token, tags=["auth"])
def login(user_in: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(db, user_in.username, user_in.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tên đăng nhập hoặc mật khẩu không đúng",
        )
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}
