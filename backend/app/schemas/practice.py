"""Pydantic schemas cho phần luyện tập / quiz."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class OptionOut(BaseModel):
    id: str
    text: str


class PracticeGenerateOut(BaseModel):
    question_id: str
    question: str
    question_type: str
    topic: str
    difficulty: str
    options: list[OptionOut] = []
    verified: bool = True
    source: str = "bank"  # bank | llm


class PracticeGradeIn(BaseModel):
    question_id: str
    answer: str = ""
    time_spent_ms: Optional[int] = None
    session_id: Optional[str] = None


class PracticeGradeOut(BaseModel):
    attempt_id: int
    is_correct: bool
    score: float
    reason: str
    solution: str
    correct_answer: str
    source: str  # deterministic | llm | unclear
    xp_awarded: int
    total_xp: int
    level: int
    # VisualizationSpec v1 dựng từ biểu thức trong câu hỏi (chỉ trả sau khi đã chấm).
    visualizations: list[dict] = []


class GroupStat(BaseModel):
    label: str
    total: int
    correct: int
    accuracy: float


class DayStat(BaseModel):
    day: str
    total: int
    correct: int


class PracticeStatsOut(BaseModel):
    total_attempts: int
    correct_attempts: int
    accuracy_percent: float
    streak_days: int
    by_topic: list[GroupStat] = []
    by_type: list[GroupStat] = []
    last7: list[DayStat] = []


class TodayLesson(BaseModel):
    lesson_id: int
    slug: str
    title: str
    course_slug: Optional[str] = None
    course_title: str = ""
    grade: Optional[int] = None
    estimated_minutes: Optional[int] = None
    is_completed: bool = False


class PracticeTodayOut(BaseModel):
    weakest_topic: Optional[GroupStat] = None
    focus_topic: str
    reason: str
    suggested_difficulty: str
    questions: list[PracticeGenerateOut] = []
    lessons: list[TodayLesson] = []
