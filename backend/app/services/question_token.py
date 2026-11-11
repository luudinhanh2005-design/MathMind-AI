"""Mã hoá câu hỏi luyện tập thành token có chữ ký (không tin client).

Câu hỏi + đáp án được đóng gói thành payload JSON, base64url và ký HMAC-SHA256
bằng ``SECRET_KEY``. Client chỉ cầm token; server giải mã khi chấm điểm nên
người học không thể sửa đáp án đúng.

Không lưu trạng thái trong RAM/RAM-cache -> sống sót khi restart, chạy được
nhiều worker (miễn cùng SECRET_KEY).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from app.core.config import SECRET_KEY

DEFAULT_TTL_SECONDS = 6 * 3600


class QuestionTokenError(ValueError):
    """Token hỏng, sai chữ ký hoặc đã hết hạn."""


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _sign(body: str) -> str:
    digest = hmac.new(SECRET_KEY.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return _b64encode(digest)


def encode_question(payload: dict[str, Any], ttl_seconds: int = DEFAULT_TTL_SECONDS) -> str:
    """Ký payload thành ``body.signature`` (URL-safe, dùng được trong JSON)."""
    data = dict(payload)
    data["exp"] = int(time.time()) + int(ttl_seconds)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    body = _b64encode(raw)
    return f"{body}.{_sign(body)}"


def decode_question(token: str) -> dict[str, Any]:
    """Giải mã + xác minh token. Ném ``QuestionTokenError`` khi không hợp lệ."""
    if not token or "." not in token:
        raise QuestionTokenError("Mã câu hỏi không hợp lệ")
    body, signature = token.rsplit(".", 1)
    if not hmac.compare_digest(signature, _sign(body)):
        raise QuestionTokenError("Mã câu hỏi không hợp lệ")
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except Exception as error:  # noqa: BLE001 - token hỏng từ client
        raise QuestionTokenError("Mã câu hỏi không hợp lệ") from error
    if not isinstance(payload, dict):
        raise QuestionTokenError("Mã câu hỏi không hợp lệ")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise QuestionTokenError("Câu hỏi đã hết hạn, hãy tạo câu mới")
    return payload


def question_id(payload: dict[str, Any]) -> str:
    """ID ngắn, ổn định để hiển thị/log (không dùng để chấm điểm)."""
    base = f"{payload.get('h', '')}|{payload.get('t', '')}|{payload.get('y', '')}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:12]
