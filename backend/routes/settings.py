from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend import crypto
from backend.auth import get_current_user
from backend.database import get_db
from backend.models import User, UserSettings
from backend.routes.common import get_or_create_settings
from backend.schemas import SettingsOut, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


def _to_out(settings: UserSettings) -> SettingsOut:
    key = settings.yt_api_key
    return SettingsOut(
        use_selenium=bool(settings.use_selenium),
        has_key=bool(key),
        yt_api_key_masked=crypto.mask(key),
    )


@router.get("", response_model=SettingsOut)
def get_settings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _to_out(get_or_create_settings(current_user, db))


@router.put("", response_model=SettingsOut)
def update_settings(
    payload: SettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(current_user, db)
    if payload.use_selenium is not None:
        settings.use_selenium = payload.use_selenium
    if payload.yt_api_key is not None:
        settings.yt_api_key = payload.yt_api_key.strip() or None
    db.commit()
    db.refresh(settings)
    return _to_out(settings)
