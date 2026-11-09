"""API routes for practice / quiz."""

from __future__ import annotations

import json
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.practice import PracticeAttempt
from app.schemas.user import PracticeAttemptCreate, PracticeAttemptOut
from app.schemas.math import SolveRequest

router = APIRouter()


def _parse_question_and_answer(text: str) -> tuple[str, str]:
    """Tách đề bài và đáp án từ đầu ra LLM."""
    # Tìm pattern: ĐỀ: ... ĐÁP ÁN: ...
    match = re.search(r"ĐỀ\s*:\s*(.+?)\s*ĐÁP ÁN\s*:\s*(.+)", text, re.S | re.I)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    # Fallback: dùng toàn bộ text làm đề, không có đáp án
    return text.strip(), ""


@router.post("/generate", tags=["practice"])
def generate_practice(
    topic: str,
    difficulty: str,
    question_type: str = "tu_luan",  # tu_luan | trac_nghiem | dung_sai
    current_user: User = Depends(get_current_user),
):
    """Tạo câu hỏi luyện tập kèm đáp án."""
    type_instruction = {
        "tu_luan": "tự luận (viết lời giải ngắn gọn)",
        "trac_nghiem": "trắc nghiệm (4 lựa chọn A/B/C/D)",
        "dung_sai": "đúng/sai",
    }.get(question_type, "tự luận")

    prompt = f"""Tạo một câu toán lớp THPT về chủ đề "{topic}", độ khó {difficulty}, loại {type_instruction}.
Yêu cầu định dạng trả lời CHÍNH XÁC:
ĐỀ: [đề bài]
ĐÁP ÁN: [đáp án, nếu là trắc nghiệm thì ghi phương án A/B/C/D]
Trả lời bằng tiếng Việt."""

    try:
        from app.core.engine import solve_math  # noqa: E402
        result = solve_math(
            question=prompt,
            use_rag=False,
            use_cache=True,
            no_llm=False,
            draw=False,
            explain=False,
            mode="solve",
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi tạo câu hỏi: {exc}")

    raw = result.get("answer", "")
    if not raw:
        raise HTTPException(status_code=500, detail="LLM không trả về câu hỏi")

    question, answer = _parse_question_and_answer(raw)
    return {
        "question": question,
        "answer": answer,
        "question_type": question_type,
        "topic": topic,
        "difficulty": difficulty,
    }


@router.post("/grade", tags=["practice"])
def grade_practice(
    question: str,
    user_answer: str,
    correct_answer: str,
    question_type: str,
    current_user: User = Depends(get_current_user),
):
    """Chấm điểm câu trả lời của người học qua LLM."""
    prompt = f"""Hãy chấm điểm câu trả lời sau:
Đề: {question}
Đáp án đúng: {correct_answer}
Câu trả lời của học sinh: {user_answer}

Trả lời CHÍNH XÁC theo format:
ĐÚNG/SAI: [TRUE hoặc FALSE]
LÝ DO: [giải thích ngắn gọn bằng tiếng Việt]
Điểm: [0-10]"""

    try:
        from app.core.engine import solve_math  # noqa: E402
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
        raise HTTPException(status_code=500, detail=f"Lỗi chấm điểm: {exc}")

    raw = result.get("answer", "")
    is_correct = "TRUE" in raw.upper() or "ĐÚNG" in raw.upper()
    return {
        "is_correct": is_correct,
        "feedback": raw,
        "score": 10 if is_correct else 0,
    }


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
        correct_answer=attempt_in.correct_answer,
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


@router.get("/stats", tags=["practice"])
def practice_stats(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Thống kê luyện tập của người dùng."""
    total = db.query(PracticeAttempt).filter(PracticeAttempt.user_id == current_user.id).count()
    correct = db.query(PracticeAttempt).filter(
        PracticeAttempt.user_id == current_user.id,
        PracticeAttempt.is_correct == True,
    ).count()
    accuracy = (correct / total * 100) if total > 0 else 0
    return {
        "total_attempts": total,
        "correct_attempts": correct,
        "accuracy_percent": round(accuracy, 2),
    }
