"""Pydantic schemas cho API web."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    top_k: int | None = Field(default=None, ge=1, le=16)
    use_rag: bool = True
    providers: str | None = None  # danh sách cách nhau bằng dấu phẩy
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=128, le=32000)
    reasoning_effort: str | None = None


class ExplainRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(min_length=1, max_length=20000)
    providers: str | None = None
    model: str | None = None
    max_tokens: int | None = Field(default=None, ge=256, le=8000)


class FigureRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    answer: str = Field(default="", max_length=20000)
    providers: str | None = None
    model: str | None = None


class SettingsRequest(BaseModel):
    settings: dict[str, str]
