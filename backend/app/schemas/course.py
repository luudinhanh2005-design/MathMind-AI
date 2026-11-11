"""Pydantic schemas cho khóa học / bài học."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel


class LessonBrief(BaseModel):
    id: int
    slug: Optional[str] = None
    title: str
    order_index: int = 0
    estimated_minutes: Optional[int] = None
    is_completed: bool = False


class ChapterOut(BaseModel):
    id: int
    slug: Optional[str] = None
    title: str
    order_index: int = 0
    lessons: list[LessonBrief] = []


class CourseOut(BaseModel):
    id: int
    slug: Optional[str] = None
    title: str
    description: Optional[str] = None
    subject: Optional[str] = None
    level: Optional[str] = None
    grade: Optional[int] = None
    stage: Optional[str] = None
    order_index: int = 0
    chapters_count: int = 0
    lessons_count: int = 0
    completed_lessons: int = 0
    progress_percent: float = 0.0
    last_lesson_slug: Optional[str] = None


class CourseDetailOut(CourseOut):
    chapters: list[ChapterOut] = []
    next_lesson_slug: Optional[str] = None


class FormulaItem(BaseModel):
    name: str
    latex: str
    note: Optional[str] = None


class FormulaVariable(BaseModel):
    symbol: str
    meaning: str = ""


class FormulaLessonOut(BaseModel):
    slug: str
    title: str
    course_slug: Optional[str] = None


class FormulaOut(BaseModel):
    id: int
    slug: Optional[str] = None
    name: str
    latex: str
    category: Optional[str] = None
    description: Optional[str] = None
    grade: Optional[int] = None
    stage: Optional[str] = None
    variables: list[FormulaVariable] = []
    tags: list[str] = []
    lesson: Optional[FormulaLessonOut] = None


class ExampleItem(BaseModel):
    prompt: str
    solution: str = ""
    answer: str = ""


class PracticeConfigOut(BaseModel):
    mode: str = "bank"  # bank | generator
    topic: Optional[str] = None
    difficulty: Optional[str] = None
    grade: Optional[int] = None
    strand: Optional[str] = None
    count: int = 4


class NeighborLesson(BaseModel):
    slug: Optional[str] = None
    title: str


class LessonOut(BaseModel):
    id: int
    slug: Optional[str] = None
    title: str
    summary: Optional[str] = None
    content: str = ""
    chapter_id: int
    chapter_title: str
    course_id: int
    course_slug: Optional[str] = None
    course_title: str
    grade: Optional[int] = None
    objectives: list[str] = []
    formulas: list[FormulaItem] = []
    examples: list[ExampleItem] = []
    practice: PracticeConfigOut = PracticeConfigOut()
    estimated_minutes: Optional[int] = None
    is_completed: bool = False
    prev_lesson: Optional[NeighborLesson] = None
    next_lesson: Optional[NeighborLesson] = None


class LessonCompleteOut(BaseModel):
    lesson_id: int
    is_completed: bool
    xp_awarded: int
    total_xp: int
    level: int
    streak_days: int


class StageGroup(BaseModel):
    stage: str
    label: str
    courses: list[CourseOut] = []
