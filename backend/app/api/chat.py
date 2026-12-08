"""API routes for chat (create session, send message via solve)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.engine import SolverOverloadedError, solve_math
from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.schemas.math import SolveRequest, SolveResponse

router = APIRouter()


class SessionCreateRequest(BaseModel):
    title: str = "Cuộc trò chuyện mới"


@router.post("/sessions", tags=["chat"])
def create_session(
    payload: SessionCreateRequest | None = None,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    title = (payload.title if payload and payload.title else "Cuộc trò chuyện mới").strip()
    session = ChatSession(user_id=current_user.id, title=title or "Cuộc trò chuyện mới")
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "title": session.title}


@router.get("/sessions", tags=["chat"])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Danh sách phiên chat của user hiện tại."""
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "title": s.title,
            "created_at": s.created_at,
            "updated_at": s.updated_at,
        }
        for s in sessions
    ]


@router.delete("/sessions/{session_id}", tags=["chat"])
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Xóa phiên chat của chính user (kèm tin nhắn)."""
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên trò chuyện")
    db.query(ChatMessage).filter(ChatMessage.session_id == session_id).delete()
    db.delete(session)
    db.commit()
    return {"message": "Đã xóa phiên trò chuyện", "id": session_id}


@router.delete("/messages/{message_id}", tags=["chat"])
def delete_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Xóa một tin nhắn thuộc phiên của chính user."""
    message = db.query(ChatMessage).filter(ChatMessage.id == message_id).first()
    if not message:
        raise HTTPException(status_code=404, detail="Không tìm thấy tin nhắn")
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == message.session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy tin nhắn")
    db.delete(message)
    db.commit()
    return {"message": "Đã xóa tin nhắn", "id": message_id}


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
