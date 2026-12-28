"""API Chấm bài & Bắt bẫy mất điểm (Exam Grader — Phần 2)."""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.core.config import VISION_ENABLED
from app.core.security import get_current_user_optional
from app.db.database import get_db
from app.models.exam import ExamGrading
from app.models.user import User
from app.services.exam_grader import grade_exam, rubric_meta

router = APIRouter()

MAX_IMAGE_BYTES = int(os.getenv("VISION_MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))
_CHUNK_SIZE = 1024 * 1024
_SUFFIX_BY_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}


@router.get("/rubric", tags=["exam"])
def get_rubric():
    """Bảng luật trừ điểm đang dùng (để giao diện hiển thị thang điểm)."""

    return rubric_meta()


def _read_upload(upload: UploadFile) -> bytes:
    allowed = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
    if upload.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh PNG, JPG, WEBP")
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = upload.file.read(_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"Ảnh quá lớn (vượt quá {MAX_IMAGE_BYTES // (1024 * 1024)} MB). "
                    "Hãy chụp lại hoặc chọn ảnh nhỏ hơn."
                ),
            )
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(status_code=400, detail="Ảnh rỗng, hãy chụp lại.")
    return b"".join(chunks)


def run_handwriting_ocr(upload: UploadFile) -> dict[str, Any]:
    """Đọc chữ viết tay từ ảnh bài làm. Tách riêng để test thay thế được."""

    if not VISION_ENABLED:
        return {"text": "", "provider": None, "model": None, "warning": "Tính năng đọc ảnh đang tắt."}
    data = _read_upload(upload)
    suffix = _SUFFIX_BY_MIME.get(upload.content_type, ".jpg")
    tmp_path = ""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        from vision import extract_problem_from_image  # noqa: E402

        result = extract_problem_from_image(
            tmp_path, hint="", providers=["gemini", "openrouter", "ollama"]
        )
        return {
            "text": str(result.get("text", "") or ""),
            "provider": result.get("provider"),
            "model": result.get("model"),
            "warning": str(result.get("warning", "") or ""),
        }
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        return {
            "text": "",
            "provider": None,
            "model": None,
            "warning": f"Không đọc được ảnh: {exc}",
        }
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _save_history(
    db: Session,
    current_user: Optional[User],
    *,
    question: str,
    solution: str,
    ocr_text: str,
    grade: str,
    subject: Optional[str],
    result: dict[str, Any],
) -> int | None:
    """Chỉ lưu lịch sử khi request có tài khoản (kể cả phiên khách)."""

    if current_user is None:
        return None
    record = ExamGrading(
        user_id=current_user.id,
        question=question,
        student_solution=solution,
        ocr_text=ocr_text or None,
        grade=result.get("grade", grade),
        subject=subject,
        score=float(result.get("score", 0)),
        max_score=float(result.get("max_score", 10)),
        deductions_json=json.dumps(result.get("deductions", []), ensure_ascii=False),
        step_status_json=json.dumps(result.get("step_status", []), ensure_ascii=False),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record.id


@router.post("/grade", tags=["exam"])
async def grade_student_work(
    request: Request,
    student_image: Optional[UploadFile] = File(default=None),
    question: str = Form(default=""),
    student_solution: str = Form(default=""),
    grade: str = Form(default="lop10"),
    subject: str = Form(default=""),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Chấm bài làm. Nhận JSON hoặc multipart/form-data (kèm ảnh bài làm).

    - JSON: ``{question, student_solution, grade, subject}``
    - Multipart: các trường trên + ``student_image`` (tuỳ chọn). Nếu có ảnh,
      hệ thống đọc chữ viết tay trước và trả kèm ``ocr_text``.
    """

    content_type = (request.headers.get("content-type") or "").lower()
    ocr_text = ""
    ocr_provider = None
    ocr_model = None
    ocr_warning = ""
    image: Optional[UploadFile] = student_image

    if "application/json" in content_type:
        try:
            payload = await request.json()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"JSON không hợp lệ: {exc}")
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Body phải là đối tượng JSON.")
        question = str(payload.get("question") or "")
        student_solution = str(payload.get("student_solution") or "")
        grade = str(payload.get("grade") or "lop10")
        subject = str(payload.get("subject") or "")
        image = None

    if image is not None:
        ocr = run_handwriting_ocr(image)
        ocr_text = ocr.get("text", "")
        ocr_provider = ocr.get("provider")
        ocr_model = ocr.get("model")
        ocr_warning = ocr.get("warning", "")
        if not student_solution.strip() and ocr_text.strip():
            student_solution = ocr_text

    question = question.strip()
    student_solution = student_solution.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Thiếu đề bài.")
    if not student_solution:
        detail = "Thiếu bài làm của học sinh."
        if image is not None:
            detail = (
                "Không đọc được chữ từ ảnh bài làm. Hãy chụp lại rõ hơn hoặc nhập bài làm bằng chữ."
            )
            if ocr_warning:
                detail += f" ({ocr_warning})"
        raise HTTPException(status_code=400, detail=detail)

    try:
        result = grade_exam(
            question,
            student_solution,
            grade=grade or "lop10",
            subject=subject or None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result["question"] = question
    result["student_solution"] = student_solution
    result["ocr_text"] = ocr_text
    result["ocr_provider"] = ocr_provider
    result["ocr_model"] = ocr_model
    result["ocr_warning"] = ocr_warning
    result["saved"] = False
    result["id"] = _save_history(
        db,
        current_user,
        question=question,
        solution=student_solution,
        ocr_text=ocr_text,
        grade=grade or "lop10",
        subject=subject or None,
        result=result,
    )
    result["saved"] = result["id"] is not None
    return result


@router.get("/history", tags=["exam"])
def get_history(
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """Lịch sử chấm gần đây của học sinh đang đăng nhập."""

    if current_user is None:
        return {"items": [], "total": 0}
    limit = max(1, min(int(limit or 10), 50))
    query = (
        db.query(ExamGrading)
        .filter(ExamGrading.user_id == current_user.id)
        .order_by(ExamGrading.id.desc())
    )
    total = query.count()
    items = []
    for record in query.limit(limit).all():
        try:
            deductions = json.loads(record.deductions_json or "[]")
        except Exception:  # noqa: BLE001
            deductions = []
        try:
            step_status = json.loads(record.step_status_json or "[]")
        except Exception:  # noqa: BLE001
            step_status = []
        items.append(
            {
                "id": record.id,
                "question": record.question,
                "student_solution": record.student_solution,
                "ocr_text": record.ocr_text or "",
                "grade": record.grade,
                "subject": record.subject,
                "score": record.score,
                "max_score": record.max_score,
                "total_deduction": round(
                    sum(float(item.get("points", 0)) for item in deductions), 2
                ),
                "deductions": deductions,
                "step_status": step_status,
                "created_at": record.created_at.isoformat() if record.created_at else None,
            }
        )
    return {"items": items, "total": total}
