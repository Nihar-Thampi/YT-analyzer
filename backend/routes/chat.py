from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Analytics, User, Video
from backend.schemas import ChatRequest, ChatResponse
from backend.services import rag

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/{video_id}", response_model=ChatResponse)
def chat(
    video_id: int,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.query(Video).filter(Video.id == video_id, Video.user_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    analytics = db.query(Analytics).filter(Analytics.video_id == video_id).first()
    if not analytics or not analytics.faiss_index_path:
        raise HTTPException(status_code=400, detail="No index built for this video yet. Wait for analysis to complete.")

    answer = rag.query(
        video_id,
        payload.message,
        transcript_summary=analytics.transcript_summary or "",
        comment_summary=analytics.summary_text or "",
    )
    return ChatResponse(answer=answer)
