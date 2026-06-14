from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Analytics, User, Video
from backend.schemas import AnalyticsOut
from backend.services.analysis_pipeline import run_analysis

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _get_owned_video(video_id: int, user: User, db: Session) -> Video:
    video = db.query(Video).filter(Video.id == video_id, Video.user_id == user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


@router.get("/{video_id}", response_model=AnalyticsOut)
def get_analytics(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)
    analytics = db.query(Analytics).filter(Analytics.video_id == video_id).first()
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics not computed yet. Try refreshing.")
    return analytics


@router.post("/{video_id}/refresh", status_code=202)
def refresh_analytics(
    video_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _get_owned_video(video_id, current_user, db)
    background_tasks.add_task(run_analysis, video_id)
    return {"detail": "Analysis queued"}
