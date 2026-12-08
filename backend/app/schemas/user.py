"""Pydantic schemas for user authentication and profile."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str
    full_name: Optional[str] = None
    role: str = "student"


class UserLogin(BaseModel):
    username: str
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    username: str
    full_name: Optional[str] = None
    is_active: bool
    is_superuser: bool
    role: str = "student"
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


class ChatMessageCreate(BaseModel):
    session_id: int
    role: str
    content: str


class ChatMessageOut(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True


class ChatSessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PracticeAttemptCreate(BaseModel):
    topic: str
    difficulty: str
    question: str
    user_answer: Optional[str] = None
    correct_answer: Optional[str] = None
    is_correct: Optional[bool] = None
    question_type: Optional[str] = None


class PracticeAttemptOut(BaseModel):
    id: int
    topic: str
    difficulty: str
    question: str
    user_answer: Optional[str]
    correct_answer: Optional[str]
    is_correct: Optional[bool]
    explanation: Optional[str]
    question_type: Optional[str] = None
    options_json: Optional[str] = None
    score: Optional[float] = None
    time_spent_ms: Optional[int] = None
    session_id: Optional[str] = None
    question_hash: Optional[str] = None
    verified: Optional[bool] = None
    source: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str
    new_password: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str
