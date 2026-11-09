"""API routes for math solving."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.engine import solve_math, verify_math_answer
from app.db.database import get_db
from app.models.chat import ChatSession, ChatMessage
from app.schemas.math import (
    SolveRequest,
    SolveResponse,
    VerifyRequest,
    VerifyResponse,
    ExplainRequest,
    ExplainResponse,
)

router = APIRouter()


@router.post("/solve", response_model=SolveResponse, tags=["math"])
def solve_endpoint(
    request: SolveRequest,
    db: Session = Depends(get_db),
):
    """Giải một bài toán toán học."""
    try:
        result = solve_math(
            question=request.question,
            use_rag=request.use_rag,
            use_cache=request.use_cache,
            provider=request.provider,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            reasoning_effort=request.reasoning_effort,
            self_consistency=request.self_consistency,
            no_llm=request.no_llm,
            draw=request.draw,
            explain=request.explain,
            mode=request.mode,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi giải bài toán: {exc}")

    return result


@router.post("/verify", response_model=VerifyResponse, tags=["math"])
def verify_endpoint(request: VerifyRequest):
    """Kiểm chứng đáp án bằng SymPy."""
    return verify_math_answer(question=request.question, final_answer=request.final_answer)


@router.post("/explain", response_model=ExplainResponse, tags=["math"])
def explain_endpoint(request: ExplainRequest):
    """Viết lại giải thích chi tiết cho lời giải."""
    try:
        from explain import explain_solution  # noqa: E402
        result = explain_solution(
            request.question,
            request.answer,
            use_cache=True,
            max_tokens=3000,
        )
        return {"text": result.get("text", "")}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo giải thích: {exc}")


@router.get("/config", tags=["math"])
def math_config():
    from app.core.engine import get_engine_config
    return get_engine_config()


@router.post("/figure", tags=["math"])
def create_figure(question: str):
    """Tạo hình vẽ 2D từ mô tả đề bài (geometry pipeline)."""
    try:
        from geometry_pipeline import create_figure  # noqa: E402
        result = create_figure(question, "", output_path=None)
        return {
            "figure_path": result.get("path"),
            "spec": result.get("spec"),
            "assessment": result.get("assessment"),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi tạo hình vẽ: {exc}")
