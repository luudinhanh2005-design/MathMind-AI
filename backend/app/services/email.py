"""Gửi email giao dịch qua SMTP (thư viện chuẩn, không cần thư viện ngoài)."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import (
    SMTP_FROM,
    SMTP_HOST,
    SMTP_PASSWORD,
    SMTP_PORT,
    SMTP_USER,
    SMTP_USE_SSL,
    SMTP_USE_TLS,
)

logger = logging.getLogger(__name__)


def smtp_configured() -> bool:
    """True nếu đã cấu hình SMTP để gửi email thật."""
    return bool(SMTP_HOST and SMTP_FROM)


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Gửi 1 email văn bản thuần. Trả False nếu chưa cấu hình hoặc gửi lỗi."""
    if not smtp_configured():
        logger.warning("Chưa cấu hình SMTP, bỏ qua gửi email tới %s", to_email)
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = SMTP_FROM
    message["To"] = to_email
    message.set_content(body)

    try:
        if SMTP_USE_SSL or SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15)
        else:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15)
        with server:
            if SMTP_USE_TLS and not (SMTP_USE_SSL or SMTP_PORT == 465):
                server.starttls()
            if SMTP_USER:
                server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(message)
        return True
    except Exception as error:  # noqa: BLE001 - gửi email lỗi không được làm sập API
        logger.error("Gửi email tới %s thất bại: %s", to_email, error)
        return False


def send_password_reset_email(to_email: str, reset_url: str, expires_minutes: int) -> bool:
    subject = "MathMind AI - Đặt lại mật khẩu"
    body = (
        "Xin chào,\n\n"
        "Bạn (hoặc ai đó) đã yêu cầu đặt lại mật khẩu cho tài khoản MathMind AI.\n"
        f"Nhấn vào liên kết sau để đặt mật khẩu mới (hết hạn sau {expires_minutes} phút):\n\n"
        f"{reset_url}\n\n"
        "Nếu bạn không yêu cầu, hãy bỏ qua email này.\n"
    )
    return send_email(to_email, subject, body)
