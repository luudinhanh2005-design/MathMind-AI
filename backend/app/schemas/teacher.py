"""Schemas cho luồng Teacher: lớp học, bài tập, submission, tin nhắn."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class TeacherClassCreate(BaseModel):
    name: str
    grade: int = 6
    description: Optional[str] = None


class TeacherClassOut(BaseModel):
    id: int
    teacher_id: int
    name: str
    grade: int
    description: Optional[str] = None
    created_at: datetime
    student_ids: List[int] = []

    class Config:
        from_attributes = True


class TeacherClassMemberAdd(BaseModel):
    username: str


class TeacherAssignmentCreate(BaseModel):
    title: str
    content_json: str = "{}"
    due_at: Optional[datetime] = None


class TeacherAssignmentOut(BaseModel):
    id: int
    klass_id: int
    teacher_id: int
    title: str
    content_json: str
    due_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class TeacherSubmissionOut(BaseModel):
    id: int
    assignment_id: int
    student_id: int
    teacher_id: Optional[int]
    answers_json: str
    status: str
    score: Optional[float]
    feedback_json: Optional[str]
    submitted_at: Optional[datetime]
    graded_at: Optional[datetime]

    class Config:
        from_attributes = True


class TeacherSubmissionGradeIn(BaseModel):
    score: float
    feedback: Optional[str] = None


class TeacherMessageOut(BaseModel):
    id: int
    teacher_id: int
    student_id: int
    assignment_id: Optional[int]
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class TeacherMessageCreate(BaseModel):
    student_id: int
    content: str
    assignment_id: Optional[int] = None
