"""API routes for vision OCR (đọc ảnh đề toán)."""

from __future__ import annotations

import os

from fastapi import APIRouter, File, UploadFile, HTTPException

from app.core.config import VISION_ENABLED

router = APIRouter()

# Giới hạn ảnh upload (mặc định 8MB, đồng bộ với vision.py phía root).
MAX_IMAGE_BYTES = int(os.getenv("VISION_MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))
_CHUNK_SIZE = 1024 * 1024
_SUFFIX_BY_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}


@router.post("/extract", tags=["vision"])
def extract_vision(file: UploadFile = File(...), mode: str = "auto"):
    """Nhận diện nội dung toán học từ ảnh (hỗ trợ auto/printed/handwriting)."""
    if not VISION_ENABLED:
        raise HTTPException(status_code=503, detail="Tính năng đọc ảnh đang tắt")

    # Kiểm tra định dạng
    allowed = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh PNG, JPG, WEBP")

    try:
        # Đọc theo chunk, chặn ảnh quá lớn trước khi ghi ra đĩa.
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = file.file.read(_CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_IMAGE_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=(
                        f"Ảnh quá lớn (vượt quá "
                        f"{MAX_IMAGE_BYTES // (1024 * 1024)} MB). "
                        "Hãy chụp lại hoặc chọn ảnh nhỏ hơn."
                    ),
                )
            chunks.append(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="Ảnh rỗng, hãy chụp lại.")

        # Lưu tạm và gọi vision module
        import tempfile
        from vision import extract_problem_from_image  # noqa: E402

        suffix = _SUFFIX_BY_MIME.get(file.content_type, ".jpg")
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(b"".join(chunks))
            tmp_path = tmp.name

        providers = None
        normalized_mode = (mode or "auto").strip().lower()
        if normalized_mode == "handwriting":
            providers = ["gemini", "openrouter", "ollama"]
        elif normalized_mode == "printed":
            providers = ["easyocr", "pix2text", "gemini"]

        try:
            result = extract_problem_from_image(tmp_path, hint="", providers=providers)
            return {
                "text": result.get("text", ""),
                "provider": result.get("provider"),
                "model": result.get("model"),
                "warning": result.get("warning", ""),
            }
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi OCR: {exc}")
