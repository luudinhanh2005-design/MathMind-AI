"""API routes for practice / quiz."""

from __future__ import annotations

import json
import random
import re
from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.engine import quick_text
from app.core.security import get_current_user, get_current_user_optional, get_db
from app.models.course import Chapter, Course, Lesson, LessonProgress
from app.models.gamification import UserStats
from app.models.practice import PracticeAttempt
from app.models.user import User
from app.schemas.practice import (
    DayStat,
    GroupStat,
    PracticeGenerateOut,
    PracticeGradeIn,
    PracticeGradeOut,
    PracticeStatsOut,
    PracticeTodayOut,
    TodayLesson,
)
from app.schemas.user import PracticeAttemptCreate, PracticeAttemptOut
from app.services.basic_math import generate_basic_question
from app.services.course_content import safe_json
from app.services.practice_grading import deterministic_grade
from app.services.question_bank import (
    LEVELS_BY_DIFFICULTY,
    bank_size,
    make_options,
    make_true_false,
    normalize_difficulty,
    normalize_topic,
    sample_question,
    stable_hash,
    topic_names,
)
from app.services.question_token import (
    QuestionTokenError,
    decode_question,
    encode_question,
)
from app.services.visualization_engine import visualizations_from_question
from app.services.xp import award_xp as _award_xp

router = APIRouter()

QUESTION_TYPES = [
    {"id": "tu_luan", "label": "Tự luận"},
    {"id": "trac_nghiem", "label": "Trắc nghiệm"},
    {"id": "dung_sai", "label": "Đúng/Sai"},
]

_TYPE_ALIASES = {
    "tu_luan": "tu_luan",
    "tu luan": "tu_luan",
    "tự luận": "tu_luan",
    "essay": "tu_luan",
    "trac_nghiem": "trac_nghiem",
    "trắc nghiệm": "trac_nghiem",
    "mcq": "trac_nghiem",
    "multiple_choice": "trac_nghiem",
    "dung_sai": "dung_sai",
    "đúng/sai": "dung_sai",
    "true_false": "dung_sai",
}

XP_CORRECT = 30
XP_ATTEMPT = 5


def _canonical_type(raw: str) -> str:
    return _TYPE_ALIASES.get((raw or "").strip().lower(), "tu_luan")


def _parse_question_and_answer(text: str) -> tuple[str, str]:
    """Tách đề bài và đáp án từ đầu ra LLM dạng văn bản (fallback cũ)."""
    match = re.search(r"ĐỀ\s*:\s*(.+?)\s*ĐÁP ÁN\s*:\s*(.+)", text, re.S | re.I)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return text.strip(), ""


def _extract_json(text: str) -> Optional[dict]:
    """Lấy object JSON đầu tiên trong đầu ra LLM (bỏ code fence nếu có)."""
    cleaned = re.sub(r"```(?:json)?", "", text or "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


# ---------------------------------------------------------------------------
# Tạo câu hỏi
# ---------------------------------------------------------------------------
@router.get("/topics", tags=["practice"])
def practice_topics():
    """Danh sách chủ đề / độ khó / loại câu lấy từ ngân hàng thật."""
    return {
        "topics": topic_names(),
        "difficulties": list(LEVELS_BY_DIFFICULTY.keys()),
        "types": QUESTION_TYPES,
        "bank_size": bank_size(),
    }


@router.post("/generate", response_model=PracticeGenerateOut, tags=["practice"])
def generate_practice(
    topic: str = "Đại số",
    difficulty: str = "Trung bình",
    question_type: str = "tu_luan",
    session_id: Optional[str] = None,
    use_bank: bool = True,
    lesson_id: Optional[int] = None,
    prompt: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tạo câu hỏi luyện tập.

    Ưu tiên ngân hàng câu hỏi có sẵn (0 quota, đáp án tin cậy); chỉ gọi LLM khi
    ngân hàng thiếu câu phù hợp hoặc người dùng đã làm hết. Khi có ``lesson_id``,
    cấu hình luyện tập của bài học quyết định nguồn câu (bank hoặc generator
    cho khối mầm non – lớp 5).

    ``prompt`` cho phép người dùng mô tả ví dụ mình muốn (ví dụ "có hai nghiệm
    nguyên"); khi có ``prompt`` thì bỏ qua ngân hàng và sinh bằng LLM.
    """
    topic_name = normalize_topic(topic)
    difficulty_name = normalize_difficulty(difficulty)
    qtype = _canonical_type(question_type)
    custom_prompt = (prompt or "").strip()
    if len(custom_prompt) > 300:
        raise HTTPException(status_code=400, detail="Mô tả ví dụ quá dài (tối đa 300 ký tự)")

    lesson = None
    if lesson_id is not None:
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if lesson is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài học")

    practice_cfg = safe_json(lesson.practice_json, {}) if lesson else {}
    if not isinstance(practice_cfg, dict):
        practice_cfg = {}

    if practice_cfg:
        topic_name = normalize_topic(str(practice_cfg.get("topic") or topic_name))
        difficulty_name = normalize_difficulty(
            str(practice_cfg.get("difficulty") or difficulty_name)
        )

    if lesson is not None and str(practice_cfg.get("mode")) == "generator":
        grade = practice_cfg.get("grade")
        if grade is None:
            grade = lesson.chapter.course.grade if lesson.chapter and lesson.chapter.course else 1
        generated = generate_basic_question(
            int(grade), practice_cfg.get("strand"), qtype
        )
        return _issue_question(
            question=generated.question,
            answer=generated.answer,
            solution=generated.solution,
            topic=generated.topic,
            difficulty=generated.difficulty,
            question_type=qtype,
            options=list(generated.options),
            verified=True,
            source="generator",
            question_hash=generated.hash,
            session_id=session_id,
        )

    recent_hashes = {
        row[0]
        for row in db.query(PracticeAttempt.question_hash)
        .filter(
            PracticeAttempt.user_id == current_user.id,
            PracticeAttempt.question_hash.isnot(None),
        )
        .order_by(PracticeAttempt.created_at.desc())
        .limit(300)
        .all()
        if row[0]
    }

    rng = random.Random()

    if use_bank and not custom_prompt:
        bank_question = sample_question(topic_name, difficulty_name, recent_hashes, rng)
        if bank_question is not None:
            options: list[dict[str, str]] = []
            if qtype == "trac_nghiem":
                made = make_options(bank_question, rng)
                if made is not None:
                    options, answer = made
                    question_text = bank_question.question
                else:
                    bank_question = None
            elif qtype == "dung_sai":
                question_text, answer = make_true_false(bank_question, rng)
            else:
                question_text = bank_question.question
                answer = bank_question.answer

            if bank_question is not None:
                return _issue_question(
                    question=question_text,
                    answer=answer,
                    solution=bank_question.solution,
                    topic=bank_question.topic,
                    difficulty=bank_question.difficulty,
                    question_type=qtype,
                    options=options,
                    verified=True,
                    source="bank",
                    question_hash=bank_question.hash,
                    session_id=session_id,
                )

    # Fallback: sinh bằng LLM (đánh dấu verified=False vì chưa kiểm chứng)
    generated: Optional[dict] = None
    try:
        generated = _generate_with_llm(
            topic_name, difficulty_name, qtype, custom_prompt or None
        )
    except HTTPException:
        # Mô tả tự do mà LLM lỗi/không trả JSON hợp lệ: quay về ngân hàng câu
        # hỏi cùng chủ đề để người dùng vẫn có đề hợp lệ (bỏ qua mô tả).
        if not custom_prompt or qtype != "tu_luan":
            raise

    if generated is None:
        bank_question = sample_question(
            topic_name, difficulty_name, recent_hashes, rng
        )
        if bank_question is None:
            raise HTTPException(
                status_code=502,
                detail="Không tạo được câu hỏi, vui lòng thử lại",
            )
        return _issue_question(
            question=bank_question.question,
            answer=bank_question.answer,
            solution=bank_question.solution,
            topic=bank_question.topic,
            difficulty=bank_question.difficulty,
            question_type=qtype,
            options=[],
            verified=True,
            source="bank",
            question_hash=bank_question.hash,
            session_id=session_id,
        )

    return _issue_question(
        question=generated["question"],
        answer=generated["answer"],
        solution=generated.get("solution", ""),
        topic=topic_name,
        difficulty=difficulty_name,
        question_type=qtype,
        options=generated.get("options", []),
        verified=False,
        source="llm",
        question_hash=stable_hash("llm", generated["question"], generated["answer"]),
        session_id=session_id,
    )


def _issue_question(
    *,
    question: str,
    answer: str,
    solution: str,
    topic: str,
    difficulty: str,
    question_type: str,
    options: list[dict[str, str]],
    verified: bool,
    source: str,
    question_hash: str,
    session_id: Optional[str],
) -> PracticeGenerateOut:
    payload = {
        "q": question,
        "a": answer,
        "s": solution,
        "t": topic,
        "d": difficulty,
        "y": question_type,
        "o": options,
        "v": verified,
        "h": question_hash,
        "sid": session_id or "",
    }
    return PracticeGenerateOut(
        question_id=encode_question(payload),
        question=question,
        question_type=question_type,
        topic=topic,
        difficulty=difficulty,
        options=options,
        verified=verified,
        source=source,
    )


def _generate_with_llm(
    topic: str, difficulty: str, qtype: str, extra_request: str | None = None
) -> dict:
    type_instruction = {
        "tu_luan": 'tự luận (options = [])',
        "trac_nghiem": "trắc nghiệm 4 phương án A/B/C/D (answer là một trong A/B/C/D)",
        "dung_sai": 'đúng/sai (answer là "true" hoặc "false")',
    }[qtype]

    extra_line = (
        f'\nYêu cầu riêng của học sinh: "{extra_request}". Đề phải cùng dạng với yêu cầu này.'
        if extra_request
        else ""
    )

    prompt = f"""Tạo một câu toán lớp THPT về chủ đề "{topic}", độ khó {difficulty}, loại {type_instruction}.{extra_line}
Chỉ trả về JSON đúng schema sau, không thêm chữ nào khác:
{{"question": "đề bài (LaTeX trong $...$)", "answer": "đáp án ngắn", "solution": "lời giải ngắn gọn", "options": [{{"id": "A", "text": "..."}}]}}
Toàn bộ nội dung bằng tiếng Việt."""

    result = quick_text(
        prompt,
        system="Bạn là giáo viên toán THPT tạo đề luyện tập. Chỉ trả về JSON hợp lệ.",
        temperature=0.7,
        max_tokens=900,
        use_cache=False,
    )
    raw = result.get("text", "")
    if not raw:
        raise HTTPException(status_code=502, detail="Không tạo được câu hỏi, vui lòng thử lại")

    data = _extract_json(raw)
    if not data:
        question, answer = _parse_question_and_answer(raw)
        if not answer:
            raise HTTPException(status_code=502, detail="Không tạo được câu hỏi, vui lòng thử lại")
        return {"question": question, "answer": answer, "solution": "", "options": []}

    question = str(data.get("question") or "").strip()
    answer = str(data.get("answer") or "").strip()
    if not question or not answer:
        raise HTTPException(status_code=502, detail="Câu hỏi sinh ra không hợp lệ, vui lòng thử lại")

    options: list[dict[str, str]] = []
    if qtype == "trac_nghiem":
        raw_options = data.get("options") or []
        options = [
            {"id": str(item.get("id", "")).strip().upper()[:1], "text": str(item.get("text", "")).strip()}
            for item in raw_options
            if isinstance(item, dict) and str(item.get("text", "")).strip()
        ]
        if len(options) != 4 or answer.upper()[:1] not in {"A", "B", "C", "D"}:
            raise HTTPException(
                status_code=502, detail="Không tạo được câu trắc nghiệm hợp lệ, vui lòng thử lại"
            )
        answer = answer.upper()[:1]

    return {
        "question": question,
        "answer": answer,
        "solution": str(data.get("solution") or "").strip(),
        "options": options,
    }


# ---------------------------------------------------------------------------
# Chấm điểm
# ---------------------------------------------------------------------------
def _llm_grade(question: str, user_answer: str, correct_answer: str) -> dict:
    prompt = f"""Chấm bài làm của học sinh.
Đề: {question}
Đáp án chuẩn: {correct_answer}
Bài làm: {user_answer}

Quy tắc: chỉ chấp nhận khi kết quả cuối cùng tương đương đáp án chuẩn
(khác cách viết, phân số/thập phân, thứ tự nghiệm... đều được).
Nếu bài làm trống hoặc không thể xác định, dùng verdict "unclear".
Trả về JSON: {{"verdict": "correct" | "incorrect" | "unclear", "score": 0-10, "reason": "giải thích ngắn bằng tiếng Việt"}}"""

    result = quick_text(
        prompt,
        system="Bạn là giáo viên chấm toán công bằng và chính xác. Chỉ trả về JSON hợp lệ.",
        temperature=0.0,
        max_tokens=400,
        use_cache=False,
    )
    raw = result.get("text", "")
    data = _extract_json(raw)

    verdict: Optional[bool] = None
    reason = ""
    score = 0.0
    if data:
        label = str(data.get("verdict", "")).strip().lower()
        reason = str(data.get("reason", "")).strip()
        try:
            score = float(data.get("score", 0) or 0)
        except (TypeError, ValueError):
            score = 0.0
        if label == "correct":
            verdict = True
        elif label == "incorrect":
            verdict = False
    else:
        match = re.search(r"ĐÚNG/SAI\s*[:：]\s*(TRUE|FALSE|ĐÚNG|SAI)", raw, re.I)
        if match:
            verdict = match.group(1).upper() in {"TRUE", "ĐÚNG"}
            reason = raw.strip()
            score = 10.0 if verdict else 0.0

    score = max(0.0, min(10.0, score))
    return {"verdict": verdict, "reason": reason, "score": score}


@router.post("/grade", response_model=PracticeGradeOut, tags=["practice"])
def grade_practice(
    payload: PracticeGradeIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Chấm câu trả lời. Đáp án đúng nằm trong token có chữ ký, không tin client."""
    try:
        question_payload = decode_question(payload.question_id)
    except QuestionTokenError as error:
        raise HTTPException(status_code=400, detail=str(error))

    question = str(question_payload.get("q", ""))
    correct_answer = str(question_payload.get("a", ""))
    solution = str(question_payload.get("s", ""))
    topic = str(question_payload.get("t", ""))
    difficulty = str(question_payload.get("d", ""))
    qtype = _canonical_type(str(question_payload.get("y", "tu_luan")))
    options = question_payload.get("o") or []
    verified = bool(question_payload.get("v", False))
    question_hash = str(question_payload.get("h", "")) or None
    session_id = payload.session_id or str(question_payload.get("sid", "")) or None

    verdict = deterministic_grade(qtype, payload.answer, correct_answer, options)
    source = "deterministic"
    reason = ""
    score = 0.0

    if verdict is True:
        reason = "Chính xác! Đáp án của bạn khớp với đáp án chuẩn."
        score = 10.0
    elif verdict is False:
        reason = "Chưa đúng. Xem lời giải bên dưới để rút kinh nghiệm."
        score = 0.0
    else:
        graded = _llm_grade(question, payload.answer, correct_answer)
        verdict = graded["verdict"]
        reason = graded["reason"]
        score = graded["score"]
        source = "llm" if verdict is not None else "unclear"
        if verdict is None:
            reason = "Chưa xác định được đáp án cuối cùng. Hãy đối chiếu với lời giải bên dưới."
            score = 0.0

    is_correct = bool(verdict)

    # Chỉ cộng XP cho lần đầu làm câu này (chống farm XP bằng cách nộp lại).
    already_done = False
    if question_hash:
        already_done = (
            db.query(PracticeAttempt.id)
            .filter(
                PracticeAttempt.user_id == current_user.id,
                PracticeAttempt.question_hash == question_hash,
            )
            .first()
            is not None
        )

    attempt = PracticeAttempt(
        user_id=current_user.id,
        topic=topic,
        difficulty=difficulty,
        question=question,
        user_answer=payload.answer,
        correct_answer=correct_answer,
        is_correct=is_correct,
        explanation=solution,
        question_type=qtype,
        options_json=json.dumps(options, ensure_ascii=False) if options else None,
        score=score,
        time_spent_ms=payload.time_spent_ms,
        session_id=session_id,
        question_hash=question_hash,
        verified=verified,
        source=source,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    xp_awarded = 0
    if not already_done and source != "unclear":
        xp_awarded = XP_CORRECT if is_correct else XP_ATTEMPT
    stats = _award_xp(db, current_user, xp_awarded, is_correct=is_correct)

    return PracticeGradeOut(
        attempt_id=attempt.id,
        is_correct=is_correct,
        score=score,
        reason=reason,
        solution=solution,
        correct_answer=correct_answer,
        source=source,
        xp_awarded=xp_awarded,
        total_xp=stats.xp,
        level=stats.level,
        visualizations=visualizations_from_question(question),
    )


@router.post("/attempts", response_model=PracticeAttemptOut, tags=["practice"])
def create_attempt(
    attempt_in: PracticeAttemptCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ghi nhận lượt làm bài (client cũ).

    Không tin ``is_correct`` do client gửi: chỉ dùng để tương thích ngược,
    XP đã được cộng ở ``/grade``.
    """
    attempt = PracticeAttempt(
        user_id=current_user.id,
        topic=attempt_in.topic,
        difficulty=attempt_in.difficulty,
        question=attempt_in.question,
        user_answer=attempt_in.user_answer,
        correct_answer=attempt_in.correct_answer,
        is_correct=attempt_in.is_correct,
        question_type=attempt_in.question_type or "tu_luan",
        source="legacy",
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)
    return attempt


@router.get("/history", response_model=List[PracticeAttemptOut], tags=["practice"])
@router.get("/attempts", response_model=List[PracticeAttemptOut], tags=["practice"])
def list_attempts(
    limit: int = 20,
    offset: int = 0,
    topic: Optional[str] = None,
    question_type: Optional[str] = None,
    session_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PracticeAttempt).filter(PracticeAttempt.user_id == current_user.id)
    if topic:
        query = query.filter(PracticeAttempt.topic == normalize_topic(topic))
    if question_type:
        query = query.filter(PracticeAttempt.question_type == _canonical_type(question_type))
    if session_id:
        query = query.filter(PracticeAttempt.session_id == session_id)
    return (
        query.order_by(PracticeAttempt.created_at.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 100)))
        .all()
    )


def _today_bank_question(
    topic: str,
    difficulty: str,
    qtype: str,
    exclude: set[str],
    rng: random.Random,
) -> Optional[PracticeGenerateOut]:
    """Lấy một câu từ ngân hàng cho khối Gợi ý hôm nay."""
    bank_question = sample_question(topic, difficulty, exclude, rng)
    if bank_question is None:
        return None
    options: list[dict[str, str]] = []
    if qtype == "trac_nghiem":
        made = make_options(bank_question, rng)
        if made is None:
            return None
        options, answer = made
        question_text = bank_question.question
    elif qtype == "dung_sai":
        question_text, answer = make_true_false(bank_question, rng)
    else:
        question_text = bank_question.question
        answer = bank_question.answer
    return _issue_question(
        question=question_text,
        answer=answer,
        solution=bank_question.solution,
        topic=bank_question.topic,
        difficulty=bank_question.difficulty,
        question_type=qtype,
        options=options,
        verified=True,
        source="bank",
        question_hash=bank_question.hash,
        session_id=None,
    )


@router.get("/today", response_model=PracticeTodayOut, tags=["practice"])
def practice_today(
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Gợi ý hôm nay: chủ đề yếu nhất, vài câu luyện đề xuất và bài học liên quan."""
    attempts = []
    if current_user is not None:
        attempts = (
            db.query(PracticeAttempt)
            .filter(PracticeAttempt.user_id == current_user.id)
            .all()
        )

    buckets: dict[str, list[int]] = {}
    for row in attempts:
        label = row.topic or "Khác"
        entry = buckets.setdefault(label, [0, 0])
        entry[0] += 1
        entry[1] += 1 if row.is_correct else 0
    by_topic = [
        GroupStat(
            label=label,
            total=counts[0],
            correct=counts[1],
            accuracy=round(counts[1] / counts[0] * 100, 2) if counts[0] else 0.0,
        )
        for label, counts in buckets.items()
    ]
    by_topic.sort(key=lambda item: item.total, reverse=True)

    weakest: Optional[GroupStat] = None
    if by_topic:
        weakest = min(by_topic, key=lambda item: (item.accuracy, -item.total))

    all_topics = topic_names()
    if weakest is not None:
        focus_topic = weakest.label
        reason = (
            f"Bạn đúng {weakest.accuracy:g}% ở {weakest.label} "
            f"({weakest.correct}/{weakest.total} câu). Ôn lại chủ đề này để tiến bộ nhanh hơn."
        )
        if weakest.accuracy < 50:
            suggested_difficulty = "Dễ"
        elif weakest.accuracy < 75:
            suggested_difficulty = "Trung bình"
        else:
            suggested_difficulty = "Khó"
    else:
        focus_topic = all_topics[0] if all_topics else "Đại số"
        reason = (
            "Bạn chưa có dữ liệu làm bài. Hãy thử vài câu ở chủ đề này "
            "để hệ thống gợi ý chính xác hơn."
        )
        suggested_difficulty = "Trung bình"

    recent_hashes: set[str] = set()
    if current_user is not None:
        recent_hashes = {
            row[0]
            for row in db.query(PracticeAttempt.question_hash)
            .filter(
                PracticeAttempt.user_id == current_user.id,
                PracticeAttempt.question_hash.isnot(None),
            )
            .order_by(PracticeAttempt.created_at.desc())
            .limit(300)
            .all()
            if row[0]
        }

    rng = random.Random()
    used = set(recent_hashes)
    questions: list[PracticeGenerateOut] = []
    for qtype in ("tu_luan", "trac_nghiem", "dung_sai"):
        issued = _today_bank_question(focus_topic, suggested_difficulty, qtype, used, rng)
        if issued is None and qtype != "tu_luan":
            issued = _today_bank_question(focus_topic, suggested_difficulty, "tu_luan", used, rng)
        if issued is None:
            continue
        # Câu vừa lấy phải bị loại ở lượt sau để 3 câu không trùng nhau.
        question_payload = decode_question(issued.question_id)
        used.add(str(question_payload.get("h", "")))
        questions.append(issued)

    completed_ids: set[int] = set()
    if current_user is not None:
        completed_ids = {
            row[0]
            for row in db.query(LessonProgress.lesson_id)
            .filter(
                LessonProgress.user_id == current_user.id,
                LessonProgress.status == "completed",
            )
            .all()
        }

    focus_key = normalize_topic(focus_topic).lower()
    lesson_rows = (
        db.query(Lesson)
        .join(Chapter, Lesson.chapter_id == Chapter.id)
        .join(Course, Chapter.course_id == Course.id)
        .filter(Course.is_published == True)  # noqa: E712 - SQLAlchemy
        .order_by(Course.grade, Lesson.order_index, Lesson.id)
        .all()
    )
    matching: list[Lesson] = []
    for lesson in lesson_rows:
        practice_cfg = safe_json(lesson.practice_json, {})
        if not isinstance(practice_cfg, dict):
            continue
        raw_topic = practice_cfg.get("topic")
        if not raw_topic or normalize_topic(str(raw_topic)).lower() != focus_key:
            continue
        matching.append(lesson)
    matching.sort(key=lambda lesson: lesson.id in completed_ids)

    lessons: list[TodayLesson] = []
    for lesson in matching:
        chapter = lesson.chapter
        course = chapter.course if chapter is not None else None
        if course is None or not lesson.slug or not course.slug:
            continue
        lessons.append(
            TodayLesson(
                lesson_id=lesson.id,
                slug=lesson.slug,
                title=lesson.title,
                course_slug=course.slug,
                course_title=course.title,
                grade=course.grade,
                estimated_minutes=lesson.estimated_minutes,
                is_completed=lesson.id in completed_ids,
            )
        )
        if len(lessons) >= 3:
            break

    return PracticeTodayOut(
        weakest_topic=weakest,
        focus_topic=focus_topic,
        reason=reason,
        suggested_difficulty=suggested_difficulty,
        questions=questions,
        lessons=lessons,
    )


@router.get("/stats", response_model=PracticeStatsOut, tags=["practice"])
def practice_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Thống kê luyện tập: tổng, theo chủ đề, theo loại câu, 7 ngày gần nhất."""
    rows = (
        db.query(PracticeAttempt)
        .filter(PracticeAttempt.user_id == current_user.id)
        .all()
    )

    total = len(rows)
    correct = sum(1 for row in rows if row.is_correct)
    accuracy = round(correct / total * 100, 2) if total else 0.0

    def _group(key) -> list[GroupStat]:
        buckets: dict[str, list[int]] = {}
        for row in rows:
            label = key(row) or "Khác"
            entry = buckets.setdefault(label, [0, 0])
            entry[0] += 1
            entry[1] += 1 if row.is_correct else 0
        result = [
            GroupStat(
                label=label,
                total=counts[0],
                correct=counts[1],
                accuracy=round(counts[1] / counts[0] * 100, 2) if counts[0] else 0.0,
            )
            for label, counts in buckets.items()
        ]
        result.sort(key=lambda item: item.total, reverse=True)
        return result

    day_buckets: dict[str, list[int]] = {}
    today = date.today()
    for offset in range(6, -1, -1):
        day_buckets[(today - timedelta(days=offset)).isoformat()] = [0, 0]
    for row in rows:
        if row.created_at is None:
            continue
        key = row.created_at.date().isoformat()
        if key in day_buckets:
            day_buckets[key][0] += 1
            day_buckets[key][1] += 1 if row.is_correct else 0

    stats = db.query(UserStats).filter(UserStats.user_id == current_user.id).first()

    return PracticeStatsOut(
        total_attempts=total,
        correct_attempts=correct,
        accuracy_percent=accuracy,
        streak_days=stats.streak_days if stats else 0,
        by_topic=_group(lambda row: row.topic),
        by_type=_group(lambda row: row.question_type or "tu_luan"),
        last7=[
            DayStat(day=day, total=counts[0], correct=counts[1])
            for day, counts in day_buckets.items()
        ],
    )
