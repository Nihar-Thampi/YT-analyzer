import re
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Comment, User, UserSettings, Video
from backend.schemas import VideoAddRequest, VideoDetail, VideoOut
from backend.services import youtube_api, selenium_scraper
from backend.services.analysis_pipeline import run_analysis

router = APIRouter(prefix="/videos", tags=["videos"])


def _extract_video_id(url: str) -> str:
    patterns = [
        r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})",
        r"^([A-Za-z0-9_-]{11})$",
    ]
    for p in patterns:
        m = re.search(p, url)
        if m:
            return m.group(1)
    raise HTTPException(status_code=400, detail="Could not extract a valid YouTube video ID from the provided URL.")


def _resolve_api_key(user_settings: UserSettings) -> str:
    return user_settings.yt_api_key or ""


@router.post("/add", response_model=VideoOut, status_code=201)
def add_video(
    payload: VideoAddRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video_id = _extract_video_id(payload.url)
    settings = db.query(UserSettings).filter(UserSettings.user_id == current_user.id).first()
    if settings is None:
        settings = UserSettings(user_id=current_user.id)
        db.add(settings)
        db.commit()
        db.refresh(settings)

    api_key = _resolve_api_key(settings)

    # Fetch data
    if api_key:
        try:
            video_data, comments_data = youtube_api.fetch_video(video_id, api_key)
        except youtube_api.QuotaExceededError:
            if not settings.use_selenium:
                raise HTTPException(
                    status_code=400,
                    detail="YouTube API quota exceeded and Selenium is disabled. Enable Selenium in Settings or wait for quota reset.",
                )
            video_data, comments_data = selenium_scraper.scrape(video_id)
    elif settings.use_selenium:
        video_data, comments_data = selenium_scraper.scrape(video_id)
    else:
        raise HTTPException(
            status_code=400,
            detail="No YouTube API key configured and Selenium is disabled. Add your API key or enable Selenium in Settings.",
        )

    # Upsert video
    existing = db.query(Video).filter(
        Video.user_id == current_user.id,
        Video.yt_video_id == video_id,
    ).first()
    if existing:
        video = existing
        video.fetched_at = datetime.utcnow()
        db.query(Comment).filter(Comment.video_id == video.id).delete()
    else:
        video = Video(user_id=current_user.id, yt_video_id=video_id)
        db.add(video)

    for k, v in video_data.items():
        setattr(video, k, v)
    db.flush()

    for c in comments_data:
        db.add(Comment(video_id=video.id, **c))

    db.commit()
    db.refresh(video)

    background_tasks.add_task(run_analysis, video.id)

    return video


@router.get("", response_model=list[VideoOut])
def list_videos(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Video).filter(Video.user_id == current_user.id).order_by(Video.fetched_at.desc()).all()


@router.get("/{video_id}", response_model=VideoDetail)
def get_video(
    video_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.query(Video).filter(Video.id == video_id, Video.user_id == current_user.id).first()
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video
