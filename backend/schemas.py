from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr


# --- Auth ---

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    created_at: datetime
    model_config = {"from_attributes": True}

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# --- Settings ---

class SettingsOut(BaseModel):
    use_selenium: bool
    has_key: bool
    yt_api_key_masked: Optional[str] = None  # e.g. "********wxyz"; the full key is never returned

class SettingsUpdate(BaseModel):
    use_selenium: Optional[bool] = None
    yt_api_key: Optional[str] = None


# --- Videos ---

class VideoAddRequest(BaseModel):
    url: str

class CommentOut(BaseModel):
    id: int
    yt_comment_id: Optional[str]
    author: str
    text: str
    like_count: int
    published_at: Optional[datetime]
    sentiment: Optional[str]
    sentiment_score: Optional[float]
    model_config = {"from_attributes": True}

class VideoOut(BaseModel):
    id: int
    yt_video_id: str
    title: str
    description: str
    channel: str
    thumbnail_url: str
    view_count: int
    like_count: int
    comment_count: int
    fetched_at: datetime
    model_config = {"from_attributes": True}

class VideoDetail(VideoOut):
    comments: list[CommentOut] = []


# --- Analytics ---

class AnalyticsOut(BaseModel):
    positive_pct: float
    negative_pct: float
    neutral_pct: float
    summary_text: str
    recommendations: list[str]
    faiss_index_path: Optional[str] = None
    computed_at: Optional[datetime]
    transcript_summary: str = ""
    transcript_pos_pct: float = 0.0
    transcript_neg_pct: float = 0.0
    transcript_neu_pct: float = 0.0
    contextual_sentiment_text: str = ""
    model_config = {"from_attributes": True}


# --- Chat ---

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[int] = None

class ChatResponse(BaseModel):
    answer: str
    session_id: int

class ChatSessionOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}

class ChatMessageOut(BaseModel):
    id: int
    question: str
    answer: str
    created_at: datetime
    model_config = {"from_attributes": True}
