"""API routes for practice / quiz."""

from __future__ import annotations

import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.engine import quick_text
from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.practice import PracticeAttempt
from app.schemas.user import PracticeAttemptCreate, PracticeAttemptOut

router = APIRouter()


def _parse_question_and_answer(text: str) -> tuple[str, str]:
    """Tách đề bài và đáp án từ đầu ra LLM."""
    match = re.search(r"ĐỀ\s*:\s*(.+?)\s*ĐÁP ÁN\s*:\s*(.+)", text, re.S | re.I)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return text.strip(), ""


def _answers_equivalent(user_answer: str, correct_answer: str) -> bool | None:
    """So sánh đáp án theo cách tất định (không gọi LLM).

    Trả về True khi chắc chắn đúng, False khi chắc chắn sai, None khi không
    dám kết luận -> chuyển sang LLM chấm.
    """
    user = (user_answer or "").strip()
    correct = (correct_answer or "").strip()
    if not user or not correct:
        return None
    import math_utils

    try:
        if math_utils.answers_equivalent(user, correct):
            return True
    except Exception:  # noqa: BLE001 - đáp án lạ: để LLM quyết định
        return None
    # Nếu cả hai đều dạng số và chênh lệch rõ ràng, kết luận sai.
    user_num = _parse_simple_number(user)
    correct_num = _parse_simple_number(correct)
    if user_num is not None and correct_num is not None:
        return abs(user_num - correct_num) <= 1e-6 * max(1.0, abs(correct_num))
    return None


def _parse_simple_number(text: str) -> float | None:
    cleaned = re.sub(r"[\$\s%]", "", str(text))
    cleaned = cleaned.replace(",", ".")
    match = re.fullmatch(r"-?\d+(\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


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

    result = quick_text(
        prompt,
        system=(
            "Bạn là trợ lý tạo bài tập toán THPT. Chỉ trả lời đúng định dạng "
            "yêu cầu, không giải thích, không thêm chữ ngoài định dạng."
        ),
        temperature=0.7,
        max_tokens=800,
        use_cache=True,
    )
    raw = result.get("text", "")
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
    """Chấm điểm câu trả lời của người học.

    So sánh tất định trước; chỉ gọi LLM khi không chắc chắn.
    """
    if question_type != "dung_sai":
        verdict = _answers_equivalent(user_answer, correct_answer)
        if verdict is True:
            return {
                "is_correct": True,
                "feedback": "Chính xác! Đáp án của bạn khớp với đáp án chuẩn.",
                "score": 10,
                "source": "equivalence",
            }
        if verdict is False:
            return {
                "is_correct": False,
                "feedback": "Đáp án của bạn không khớp với đáp án chuẩn.",
                "score": 0,
                "source": "equivalence",
            }

    prompt = f"""Hãy chấm điểm câu trả lời sau:
Đề: {question}
Đáp án đúng: {correct_answer}
Câu trả lời của học sinh: {user_answer}

Trả lời CHÍNH XÁC theo format:
ĐÚNG/SAI: [TRUE hoặc FALSE]
LÝ DO: [giải thích ngắn gọn bằng tiếng Việt]
Điểm: [0-10]"""

    result = quick_text(
        prompt,
        system=(
            "Bạn là gia sư toán học chấm bài. Chỉ chấm dựa trên đề và đáp án "
            "chuẩn. Trả lời đúng định dạng yêu cầu, không thêm nội dung khác."
        ),
        temperature=0.0,
        max_tokens=600,
        use_cache=True,
    )

    raw = result.get("text", "")
    match = re.search(r"ĐÚNG/SAI\s*[:：]\s*(TRUE|FALSE|ĐÚNG|SAI)", raw, re.I)
    if match:
        token = match.group(1).upper()
        is_correct = token in {"TRUE", "ĐÚNG"}
    else:
        # Không parse được: không dám kết luận -> coi là chưa đúng.
        is_correct = False

    score_match = re.search(r"Điểm\s*[:：]\s*(\d+(?:[.,]\d+)?)", raw, re.I)
    score = int(float(score_match.group(1).replace(",", "."))) if score_match else (10 if is_correct else 0)

    return {
        "is_correct": is_correct,
        "feedback": raw,
        "score": score,
        "source": "llm",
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
