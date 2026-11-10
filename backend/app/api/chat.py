"""API routes for chat (create session, send message via solve)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.engine import SolverOverloadedError, solve_math
from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.schemas.math import SolveRequest, SolveResponse

router = APIRouter()


@router.post("/sessions", tags=["chat"])
def create_session(
    title: str = "Cuộc trò chuyện mới",
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    session = ChatSession(user_id=current_user.id, title=title)
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "title": session.title}


@router.post("/sessions/{session_id}/solve", response_model=SolveResponse, tags=["chat"])
def solve_in_session(
    session_id: int,
    request: SolveRequest,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên trò chuyện")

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
            user_id=current_user.id,
        )
    except SolverOverloadedError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi giải bài toán: {exc}")

    db.add(ChatMessage(session_id=session.id, role="user", content=request.question))
    db.add(ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result.get("answer", ""),
        metadata_json=str({
            "provider": result.get("provider"),
            "model": result.get("model"),
            "verification": result.get("verification"),
            "final_answer": result.get("final_answer"),
        }),
    ))
    db.commit()
    return result
