"""API routes for authentication."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import ENVIRONMENT, FRONTEND_URL
from app.core.security import (
    authenticate_user,
    create_access_token,
    get_current_user,
    get_password_hash,
    get_user_by_email,
    get_user_by_username,
    get_db,
    verify_password,
)
from app.models.user import PasswordResetToken, User
from app.schemas.user import (
    ChangePasswordIn,
    ForgotPasswordIn,
    ResetPasswordIn,
    Token,
    UserCreate,
    UserLogin,
)

from app.services.email import send_password_reset_email, smtp_configured

router = APIRouter()

RESET_TOKEN_TTL_MINUTES = 30
MIN_PASSWORD_LENGTH = 6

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
    requested_role = (user_in.role or "student").strip().lower()
    # Tự đăng ký chỉ được chọn các vai trò tự phục vụ. Vai trò "admin" chỉ có
    # thể được gán bởi admin hiện có (hoặc user thật đầu tiên qua is_superuser),
    # nếu không bất kỳ ai cũng có thể tự nâng quyền.
    if requested_role not in {"student"}:
        raise HTTPException(
            status_code=400,
            detail="Tự đăng ký không được chọn vai trò admin.",
        )
    user = User(
        email=user_in.email,
        username=user_in.username,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        is_superuser=(_count_real_users(db) == 0),
        role=requested_role,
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


def _hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _validate_new_password(password: str) -> None:
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise HTTPException(
            status_code=400,
            detail=f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự",
        )


@router.post("/forgot-password", tags=["auth"])
def forgot_password(payload: ForgotPasswordIn, db: Session = Depends(get_db)):
    """Tạo token đặt lại mật khẩu và gửi liên kết qua email (nếu đã cấu hình SMTP).

    Khi chưa cấu hình SMTP, ở môi trường development token được trả trực tiếp
    trong response để có thể test. Response luôn giống nhau với email không tồn
    tại để tránh dò email.
    """
    response: dict = {
        "message": "Nếu email tồn tại, hướng dẫn đặt lại mật khẩu đã được gửi tới email của bạn.",
    }
    user = get_user_by_email(db, payload.email)
    if not user or not user.is_active:
        return response

    # Vô hiệu hóa token cũ còn hiệu lực.
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used.is_(False),
    ).update({PasswordResetToken.used: True})

    token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_hash_reset_token(token),
            expires_at=datetime.utcnow() + timedelta(minutes=RESET_TOKEN_TTL_MINUTES),
        )
    )
    db.commit()

    # Tài khoản khách có email giả (@guest.local) -> không gửi email.
    email_sent = False
    if not _is_guest(user) and smtp_configured():
        reset_url = f"{FRONTEND_URL}/reset-password?token={token}"
        email_sent = send_password_reset_email(user.email, reset_url, RESET_TOKEN_TTL_MINUTES)

    if ENVIRONMENT != "production" and (not email_sent or not smtp_configured()):
        response["reset_token"] = token
        response["expires_in_minutes"] = RESET_TOKEN_TTL_MINUTES
    return response


@router.post("/reset-password", tags=["auth"])
def reset_password(payload: ResetPasswordIn, db: Session = Depends(get_db)):
    """Đặt lại mật khẩu bằng token từ /forgot-password (token dùng 1 lần)."""
    _validate_new_password(payload.new_password)
    token_hash = _hash_reset_token(payload.token)
    row = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_hash)
        .first()
    )
    if not row or row.used or row.expires_at < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token không hợp lệ hoặc đã hết hạn")

    user = db.query(User).filter(User.id == row.user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Tài khoản không khả dụng")

    user.hashed_password = get_password_hash(payload.new_password)
    row.used = True
    db.commit()
    return {"message": "Đặt lại mật khẩu thành công. Hãy đăng nhập lại."}


@router.post("/change-password", tags=["auth"])
def change_password(
    payload: ChangePasswordIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Đổi mật khẩu khi đã đăng nhập (cần mật khẩu hiện tại)."""
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng")
    _validate_new_password(payload.new_password)
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải khác mật khẩu cũ")
    current_user.hashed_password = get_password_hash(payload.new_password)
    db.commit()
    return {"message": "Đổi mật khẩu thành công"}
