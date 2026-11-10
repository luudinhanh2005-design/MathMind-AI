"""Pydantic schemas for math solving and verification."""

from __future__ import annotations

from pydantic import BaseModel, Field
from typing import Optional, List, Any


class SolveRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Đề bài toán")
    use_rag: bool = True
    use_cache: bool = True
    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    reasoning_effort: Optional[str] = None
    self_consistency: Optional[bool] = None
    no_llm: bool = False
    draw: bool = Field(
        default=False,
        description="Vẽ hình 2D là tuỳ chọn (on-demand) vì tốn một lượt gọi LLM",
    )
    explain: bool = False
    mode: str = Field(default="solve", description="Chế độ: learn/solve/hint/practice/check/challenge")


class SourceSchema(BaseModel):
    id: int
    problem: str
    solution_excerpt: str
    score: float
    cosine_score: float
    labels: List[str] = []
    subject: str = ""
    type: str = ""
    level: str = ""
    has_diagram: bool = False

    class Config:
        from_attributes = True


class VerificationSchema(BaseModel):
    status: Optional[str] = None
    method: Optional[str] = None
    detail: Optional[str] = None
    retried: bool = False

    class Config:
        from_attributes = True


class SolveResponse(BaseModel):
    question: str
    answer: str
    final_answer: Optional[str] = None
    sources: List[SourceSchema] = []
    provider: str
    model: str
    cached: bool = False
    used_rag: bool = False
    truncated: bool = False
    verification: Optional[VerificationSchema] = None
    figure: Optional[dict] = None
    explanation: str = ""
    difficulty: str = "easy"
    latency: float = 0.0
    top_k: int = 0
    reasoning_effort: str = ""
    usage: dict = {}
    attempts: List[dict] = []
    timings: dict = {}

    class Config:
        from_attributes = True


class VerifyRequest(BaseModel):
    question: str
    final_answer: str


class VerifyResponse(BaseModel):
    status: str
    method: str
    detail: str
    retried: bool


class ExplainRequest(BaseModel):
    question: str
    answer: str


class ExplainResponse(BaseModel):
    text: str


class FigureRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Đề bài hình học")
