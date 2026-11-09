"""API routes for AI error detection."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.core.engine import solve_math

router = APIRouter()


@router.post("/check", tags=["error_detection"])
def check_student_work(
    question: str,
    student_answer: str,
    correct_answer: Optional[str] = None,
):
    """Phân tích lời giải của học sinh, xác định lỗi sai."""
    prompt = f"""Bạn là gia sư toán học. Hãy phân tích lời giải của học sinh:

Đề bài: {question}

Lời giải của học sinh:
{student_answer}

Hãy trả lời CHÍNH XÁC theo format:
Lỗi sai: [mô tả lỗi sai cụ thể, hoặc "Không có lỗi sai" nếu đúng]
Bước sai: [số bước sai nếu có, hoặc "Không" nếu đúng]
Nguyên nhân: [giải thích vì sao sai]
Gợi ý sửa: [cách sửa lỗi]
Đánh giá: [mức độ hiểu bài của học sinh: Tốt / Trung bình / Yếu]"""

    try:
        result = solve_math(
            question=prompt,
            use_rag=False,
            use_cache=False,
            no_llm=False,
            draw=False,
            explain=False,
            mode="check",
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi phân tích: {exc}")

    return {
        "analysis": result.get("answer", ""),
        "provider": result.get("provider"),
        "model": result.get("model"),
    }
