"""Schemas cho luồng Parent: học sinh do phụ huynh quản, báo cáo rút con."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class ParentChildOut(BaseModel):
    id: int
    parent_id: int
    student_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class ParentChildCreate(BaseModel):
    parent_id: int
    student_id: int


class ParentStudentOut(BaseModel):
    id: int
    username: str
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: bool = True


class ParentMessageCreate(BaseModel):
    content: str
    subject: Optional[str] = None
    teacher_id: Optional[int] = None


class ParentMessageOut(BaseModel):
    id: int
    parent_id: int
    student_id: int
    teacher_id: Optional[int] = None
    subject: Optional[str] = None
    content: str
    created_at: datetime

    class Config:
        from_attributes = True
