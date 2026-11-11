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
