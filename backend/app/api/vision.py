"""API routes for vision OCR (đọc ảnh đề toán)."""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

from app.core.config import VISION_ENABLED

router = APIRouter()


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
        # Lưu tạm và gọi vision module
        import tempfile
        import os
        from pathlib import Path
        from vision import extract_problem_from_image  # noqa: E402

        suffix = Path(file.filename or "image").suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(file.file.read())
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
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi OCR: {exc}")
