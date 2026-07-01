from __future__ import annotations
import logging

logger = logging.getLogger(__name__)


def fetch_transcript(yt_video_id: str) -> str:
    """Returns the full transcript text for a YouTube video, or '' if unavailable."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        fetched = api.fetch(yt_video_id)
        return " ".join(entry.text for entry in fetched)
    except Exception as e:
        logger.info(f"Transcript unavailable for {yt_video_id}: {e}")
        return ""


def chunk_text(text: str, max_words: int = 350) -> list[str]:
    """Split text into chunks of at most max_words words for sentiment classification."""
    words = text.split()
    return [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]
