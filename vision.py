"""Đọc đề toán từ ảnh bằng vision model miễn phí (OpenRouter).

Ảnh được gửi dưới dạng data URL tới model OpenAI-compatible. Kết quả chỉ là
văn bản đề bài; pipeline giải toán hiện có sẽ xử lý tiếp.
"""

from __future__ import annotations

import base64
import mimetypes
from pathlib import Path

import router
from config import (
    VISION_ENABLED,
    VISION_MAX_IMAGE_BYTES,
    VISION_MODEL,
    VISION_MODELS,
    VISION_PROVIDER,
)
from prompts import build_vision_messages

ALLOWED_MIME = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
}


class VisionError(RuntimeError):
    """Không đọc được ảnh hoặc không có vision model khả dụng."""


def image_to_data_url(path: str | Path) -> str:
    image_path = Path(path)
    if not image_path.exists():
        raise VisionError(f"Không thấy ảnh: {image_path}")
    size = image_path.stat().st_size
    if size == 0:
        raise VisionError("Ảnh rỗng")
    if size > VISION_MAX_IMAGE_BYTES:
        raise VisionError(
            f"Ảnh quá lớn ({size / 1024 / 1024:.1f} MB); "
            f"giới hạn {VISION_MAX_IMAGE_BYTES / 1024 / 1024:.0f} MB"
        )

    mime, _ = mimetypes.guess_type(str(image_path))
    if mime not in ALLOWED_MIME:
        raise VisionError(
            f"Định dạng ảnh chưa hỗ trợ: {mime or 'không rõ'}. "
            "Dùng PNG, JPG, WEBP hoặc GIF."
        )
    payload = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def extract_problem_from_image(
    image_path: str | Path,
    hint: str = "",
    providers: list[str] | None = None,
    model: str | None = None,
    use_cache: bool = True,
) -> dict:
    """Chép đề bài từ ảnh. Trả về dict gồm text + metadata."""
    if not VISION_ENABLED:
        raise VisionError("Tính năng đọc ảnh đang tắt (VISION_ENABLED=0)")

    data_url = image_to_data_url(image_path)
    messages = build_vision_messages(data_url, hint)

    chosen_providers = providers or [VISION_PROVIDER]
    models = [model] if model else []
    for candidate in [VISION_MODEL, *VISION_MODELS]:
        if candidate and candidate not in models:
            models.append(candidate)

    last_error: Exception | None = None
    for candidate in models or [None]:
        try:
            result = router.generate(
                messages,
                providers=chosen_providers,
                model=candidate,
                temperature=0.0,
                max_tokens=1800,
                use_cache=use_cache,
            )
        except router.AllProvidersFailed as error:
            last_error = error
            continue

        text = result.text.strip()
        if not text or "KHÔNG ĐỌC ĐƯỢC ẢNH" in text.upper():
            raise VisionError("Vision model không đọc được nội dung ảnh")
        return {
            "text": text,
            "provider": result.provider,
            "model": result.model,
            "cached": result.cached,
            "image": str(Path(image_path).resolve()),
        }

    raise VisionError(
        "Không gọi được vision model. Kiểm tra OPENROUTER_API_KEY và "
        f"VISION_MODELS. Lỗi cuối: {last_error}"
    )
