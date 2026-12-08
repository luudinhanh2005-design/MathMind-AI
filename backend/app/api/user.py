"""API routes for user profile and history."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db
from app.models.user import User
from app.models.chat import ChatSession, ChatMessage
from app.models.practice import PracticeAttempt
from app.schemas.user import (
    UserOut,
    ChatMessageCreate,
    ChatMessageOut,
    ChatSessionOut,
    PracticeAttemptCreate,
    PracticeAttemptOut,
)

router = APIRouter()


@router.get("/me", response_model=UserOut, tags=["user"])
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/chat/sessions", response_model=List[ChatSessionOut], tags=["user"])
def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    return db.query(ChatSession).filter(ChatSession.user_id == current_user.id).all()


@router.get("/chat/sessions/{session_id}/messages", response_model=List[ChatMessageOut], tags=["user"])
def get_chat_messages(
    session_id: int,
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
    return db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at).all()


@router.delete("/chat/sessions/{session_id}", tags=["user"])
def delete_chat_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Xóa một phiên chat và toàn bộ tin nhắn của phiên đó (chỉ chủ sở hữu)."""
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


@router.delete("/chat/messages/{message_id}", tags=["user"])
def delete_chat_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """Xóa một tin nhắn (chỉ khi tin nhắn thuộc phiên của chính user)."""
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


@router.post("/chat/messages", response_model=ChatMessageOut, tags=["user"])
def create_chat_message(
    message_in: ChatMessageCreate,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == message_in.session_id, ChatSession.user_id == current_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên trò chuyện")
    msg = ChatMessage(
        session_id=message_in.session_id,
        role=message_in.role,
        content=message_in.content,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


@router.get("/practice/history", response_model=List[PracticeAttemptOut], tags=["user"])
def list_practice_history(
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    return db.query(PracticeAttempt).filter(PracticeAttempt.user_id == current_user.id).order_by(PracticeAttempt.created_at.desc()).all()
