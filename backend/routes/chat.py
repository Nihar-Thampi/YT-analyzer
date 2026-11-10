from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import chat_title, get_db
from backend.models import Analytics, ChatMessage, ChatSession, User, Video
from backend.schemas import ChatMessageOut, ChatRequest, ChatResponse, ChatSessionOut
from backend.services import rag

router = APIRouter(prefix="/chat", tags=["chat"])


def _get_owned_video(video_id: int, user: User, db: Session) -> Video:
    video = db.query(Video).filter(Video.id == video_id, Video.user_id == user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


def _get_session(video_id: int, session_id: int, db: Session) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.video_id == video_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Chat not found")
    return session


@router.get("/{video_id}/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)
    return (
        db.query(ChatSession)
        .filter(ChatSession.video_id == video_id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
        .all()
    )


@router.get("/{video_id}/sessions/{session_id}/messages", response_model=list[ChatMessageOut])
def get_session_messages(
    video_id: int,
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)
    return _get_session(video_id, session_id, db).messages


@router.delete("/{video_id}/sessions/{session_id}", status_code=204)
def delete_session(
    video_id: int,
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)
    db.delete(_get_session(video_id, session_id, db))
    db.commit()


@router.post("/{video_id}", response_model=ChatResponse)
def chat(
    video_id: int,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)

    analytics = db.query(Analytics).filter(Analytics.video_id == video_id).first()
    if not analytics or not analytics.faiss_index_path:
        raise HTTPException(status_code=400, detail="No index built for this video yet. Wait for analysis to complete.")

    session = _get_session(video_id, payload.session_id, db) if payload.session_id else None
    history = [(m.question, m.answer) for m in session.messages] if session else []

    answer = rag.query(
        video_id,
        payload.message,
        transcript_summary=analytics.transcript_summary or "",
        comment_summary=analytics.summary_text or "",
        history=history,
    )

    # A chat is only created once its first question has an answer, so failed requests leave no empty chats
    if not session:
        session = ChatSession(video_id=video_id, title=chat_title(payload.message))
        db.add(session)
    session.updated_at = datetime.utcnow()
    session.messages.append(ChatMessage(video_id=video_id, question=payload.message, answer=answer))
    db.commit()
    return ChatResponse(answer=answer, session_id=session.id)
