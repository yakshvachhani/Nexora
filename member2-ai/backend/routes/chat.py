"""Ask SmartMoney Chat, Thread History, Owner-Only Deletion, and Saved Answers."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.ai_models import ChatMessage, ChatSession, SavedAnswer
from backend.schemas.ai_schemas import ChatRequest, SaveAnswerRequest, VerifiedUser
from backend.schemas.common import AppError, ok_response
from backend.services.ai_provider import get_provider_status
from backend.services.chat_service import handle_chat_message
from backend.services.service_clients import get_current_user

router = APIRouter(prefix="/chat", tags=["Ask SmartMoney Chat"])


@router.get("/status")
def chat_provider_status():
    """Return active free/configured AI provider info (never exposes API keys)."""
    return ok_response(data=get_provider_status())


@router.post("")
async def send_chat(
    body: ChatRequest,
    authorization: Optional[str] = Header(default=None),
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = await handle_chat_message(
        db,
        user_id=user.id,
        message=body.message,
        language=body.language,
        session_id=body.session_id,
        context_type=body.context_type,
        context_id=body.context_id,
        save_history=body.save_history,
        authorization=authorization,
    )
    return ok_response(
        data=result,
        meta={"source": result["provider"], "is_fallback": result["is_fallback"]},
    )


@router.get("/history")
def list_chat_history(
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(desc(ChatSession.updated_at))
        .limit(40)
        .all()
    )
    return ok_response(
        data=[
            {
                "id": s.id,
                "title": s.title,
                "context_type": s.context_type,
                "context_id": s.context_id,
                "language": s.language,
                "updated_at": s.updated_at.isoformat() + "Z",
            }
            for s in sessions
        ]
    )


@router.get("/sessions/{session_id}")
def get_chat_session(
    session_id: int,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if not session:
        raise AppError("NOT_FOUND", "Chat session not found for this user.", 404)

    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session.id, ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return ok_response(
        data={
            "id": session.id,
            "title": session.title,
            "context_type": session.context_type,
            "context_id": session.context_id,
            "language": session.language,
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "content": m.content,
                    "sources": m.sources_json or [],
                    "provider": m.provider,
                    "created_at": m.created_at.isoformat() + "Z",
                }
                for m in msgs
            ],
        }
    )


@router.delete("/sessions/{session_id}")
def delete_chat_session(
    session_id: int,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if not session:
        raise AppError("NOT_FOUND", "Chat session not found for this user.", 404)
    db.delete(session)
    db.commit()
    return ok_response(data={"deleted_session_id": session_id}, message="Chat thread deleted.")


@router.get("/saved")
def list_saved_answers(
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SavedAnswer)
        .filter(SavedAnswer.user_id == user.id)
        .order_by(desc(SavedAnswer.created_at))
        .all()
    )
    return ok_response(
        data=[
            {
                "id": r.id,
                "message_id": r.message_id,
                "question": r.question,
                "answer": r.answer,
                "sources": r.sources_json or [],
                "language": r.language,
                "created_at": r.created_at.isoformat() + "Z",
            }
            for r in rows
        ]
    )


@router.post("/saved", status_code=201)
def save_answer(
    body: SaveAnswerRequest,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.message_id is not None:
        owned = (
            db.query(ChatMessage)
            .filter(ChatMessage.id == body.message_id, ChatMessage.user_id == user.id)
            .first()
        )
        if not owned:
            raise AppError("NOT_FOUND", "Referenced chat message not found for this user.", 404)
    row = SavedAnswer(
        user_id=user.id,
        message_id=body.message_id,
        question=body.question.strip(),
        answer=body.answer.strip(),
        sources_json=body.sources,
        language=body.language,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return ok_response(data={"id": row.id}, message="Answer saved.")


@router.delete("/saved/{saved_id}")
def delete_saved_answer(
    saved_id: int,
    user: VerifiedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(SavedAnswer)
        .filter(SavedAnswer.id == saved_id, SavedAnswer.user_id == user.id)
        .first()
    )
    if not row:
        raise AppError("NOT_FOUND", "Saved answer not found for this user.", 404)
    db.delete(row)
    db.commit()
    return ok_response(data={"deleted_id": saved_id}, message="Saved answer deleted.")
