import logging
import re
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from googleapiclient.errors import HttpError
from sqlalchemy.orm import Session

from backend.auth import get_current_user
from backend.database import get_db
from backend.models import Analytics, Comment, User, Video
from backend.routes.common import get_or_create_settings, get_owned_video
from backend.schemas import VideoAddRequest, VideoDetail, VideoOut
from backend.services import rag, selenium_scraper, youtube_api
from backend.services.analysis_pipeline import claim, is_running, release, run_analysis

logger = logging.getLogger(__name__)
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


def _scrape(video_id: str) -> tuple[dict, list[dict]]:
    try:
        return selenium_scraper.scrape(video_id)
    except ValueError as exc:
        if str(exc).startswith("No video found"):
            raise HTTPException(status_code=404, detail="No video found for that ID.")
        raise HTTPException(status_code=502, detail=f"Scraping failed: {exc}")
    except Exception as exc:  # Selenium/WebDriver errors (timeouts, missing Chrome, blocked page)
        logger.exception("Selenium scrape failed for %s", video_id)
        raise HTTPException(status_code=502, detail=f"Scraping failed: {type(exc).__name__}")


def _fetch_from_api(video_id: str, api_key: str, use_selenium: bool) -> tuple[dict, list[dict]]:
    try:
        return youtube_api.fetch_video(video_id, api_key)
    except youtube_api.QuotaExceededError:
        if not use_selenium:
            raise HTTPException(
                status_code=400,
                detail="YouTube API quota exceeded and Selenium is disabled. Enable Selenium in Settings or wait for quota reset.",
            )
        return _scrape(video_id)
    except ValueError as exc:
        if str(exc).startswith("No video found"):
            raise HTTPException(status_code=404, detail="No video found for that ID.")
        raise
    except HttpError as exc:
        status = getattr(exc.resp, "status", 0)
        logger.warning("YouTube API error for %s: %s", video_id, exc)
        if status == 404:
            raise HTTPException(status_code=404, detail="No video found for that ID.")
        if 400 <= status < 500:
            raise HTTPException(status_code=400, detail="YouTube API rejected the request. Check your API key and the video ID.")
        raise HTTPException(status_code=502, detail="YouTube API is unavailable. Try again later.")


@router.post("/add", response_model=VideoOut, status_code=201)
def add_video(
    payload: VideoAddRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video_id = _extract_video_id(payload.url)
    settings = get_or_create_settings(current_user, db)
    api_key = settings.yt_api_key or ""

    existing = db.query(Video).filter(
        Video.user_id == current_user.id,
        Video.yt_video_id == video_id,
    ).first()
    # Refuse before fetching or touching comments if an analysis for this video is in flight
    if existing and is_running(existing.id):
        raise HTTPException(status_code=409, detail="An analysis is already running for this video")

    # Fetch data
    if api_key:
        video_data, comments_data = _fetch_from_api(video_id, api_key, settings.use_selenium)
    elif settings.use_selenium:
        video_data, comments_data = _scrape(video_id)
    else:
        raise HTTPException(
            status_code=400,
            detail="No YouTube API key configured and Selenium is disabled. Add your API key or enable Selenium in Settings.",
        )

    # Upsert video
    if existing:
        if not claim(existing.id):
            raise HTTPException(status_code=409, detail="An analysis is already running for this video")
        video = existing
        video.fetched_at = datetime.now(timezone.utc)
        db.query(Comment).filter(Comment.video_id == video.id).delete()
        # The old index was built from the replaced comments, so it must not be served any more
        analytics = db.query(Analytics).filter(Analytics.video_id == video.id).first()
        if analytics:
            analytics.faiss_index_path = None
        claimed = True
    else:
        video = Video(user_id=current_user.id, yt_video_id=video_id)
        db.add(video)
        claimed = False

    try:
        for k, v in video_data.items():
            setattr(video, k, v)
        db.flush()
        if not claimed and not claim(video.id):
            raise HTTPException(status_code=409, detail="An analysis is already running for this video")
        claimed = True
        for c in comments_data:
            db.add(Comment(video_id=video.id, **c))
        db.commit()
        if existing:
            rag.delete_index(video.id)
    except BaseException:
        db.rollback()
        if claimed:
            release(video.id)
        raise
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
    return get_owned_video(video_id, current_user, db)
