"""API routes for practice / quiz."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.engine import solve_math
from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.practice import PracticeAttempt
from app.schemas.math import SolveRequest
from app.schemas.user import PracticeAttemptCreate, PracticeAttemptOut

router = APIRouter()


@router.post("/generate", tags=["practice"])
def generate_practice(
    topic: str,
    difficulty: str,
    current_user: User = Depends(get_current_user),
):
    """Tạo câu hỏi luyện tập dựa trên chủ đề và độ khó."""
    prompt = f"""Tạo một câu toán lớp THPT về chủ đề "{topic}", độ khó {difficulty}.
Yêu cầu: chỉ đưa ra đề bài, không đưa đáp án. Trả lời bằng tiếng Việt."""
    try:
        result = solve_math(
            question=prompt,
            use_rag=True,
            use_cache=True,
            no_llm=False,
            draw=False,
            explain=False,
        )
        return {"question": result.get("answer", "") or "Không tạo được câu hỏi."}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi tạo câu hỏi: {exc}")


@router.post("/attempts", response_model=PracticeAttemptOut, tags=["practice"])
def create_attempt(
    attempt_in: PracticeAttemptCreate,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    attempt = PracticeAttempt(
        user_id=current_user.id,
        topic=attempt_in.topic,
        difficulty=attempt_in.difficulty,
        question=attempt_in.question,
        user_answer=attempt_in.user_answer,
        is_correct=attempt_in.is_correct,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


@router.get("/history", response_model=List[PracticeAttemptOut], tags=["practice"])
@router.get("/attempts", response_model=List[PracticeAttemptOut], tags=["practice"])
def list_attempts(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    return (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == current_user.id)
        .order_by(PracticeAttempt.created_at.desc())
        .all()
    )
