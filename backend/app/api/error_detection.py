"""API routes for AI error detection."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.engine import quick_text

router = APIRouter()


class ErrorCheckRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Đề bài toán")
    student_answer: str = Field(..., min_length=1, description="Lời giải của học sinh")
    correct_answer: Optional[str] = Field(default=None, description="Đáp án đúng (nếu có)")


@router.post("/check", tags=["error_detection"])
def check_student_work(payload: ErrorCheckRequest):
    """Phân tích lời giải của học sinh, xác định lỗi sai."""
    prompt = f"""Bạn là gia sư toán học. Hãy phân tích lời giải của học sinh:

Đề bài: {payload.question}

Lời giải của học sinh:
{payload.student_answer}
"""
    if payload.correct_answer:
        prompt += f"\nĐáp án đúng: {payload.correct_answer}\n"

    prompt += """
Hãy trả lời CHÍNH XÁC theo format:
Lỗi sai: [mô tả lỗi sai cụ thể, hoặc "Không có lỗi sai" nếu đúng]
Bước sai: [số bước sai nếu có, hoặc "Không" nếu đúng]
Nguyên nhân: [giải thích vì sao sai]
Gợi ý sửa: [cách sửa lỗi]
Đánh giá: [mức độ hiểu bài của học sinh: Tốt / Trung bình / Yếu]"""

    result = quick_text(
        prompt,
        system=(
            "Bạn là gia sư toán học giàu kinh nghiệm. Phân tích lời giải học "
            "sinh theo đúng định dạng yêu cầu, không trình bày lời giải mới."
        ),
        temperature=0.0,
        max_tokens=800,
        use_cache=True,
    )
    if result.get("error"):
        raise HTTPException(status_code=500, detail="Không gọi được LLM để kiểm lỗi")

    return {
        "analysis": result.get("text", ""),
        "provider": result.get("provider"),
        "model": result.get("model"),
    }
