from datetime import datetime
from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


class QuotaExceededError(Exception):
    pass


def fetch_video(video_id: str, api_key: str) -> tuple[dict, list[dict]]:
    try:
        youtube = build("youtube", "v3", developerKey=api_key)

        video_resp = youtube.videos().list(
            part="snippet,statistics",
            id=video_id,
        ).execute()

        if not video_resp.get("items"):
            raise ValueError(f"No video found for ID: {video_id}")

        item = video_resp["items"][0]
        snippet = item["snippet"]
        stats = item.get("statistics", {})

        video_data = {
            "title": snippet.get("title", ""),
            "description": snippet.get("description", ""),
            "channel": snippet.get("channelTitle", ""),
            "thumbnail_url": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
            "view_count": int(stats.get("viewCount", 0)),
            "like_count": int(stats.get("likeCount", 0)),
            "comment_count": int(stats.get("commentCount", 0)),
        }

        comments = _fetch_comments(youtube, video_id)
        return video_data, comments

    except HttpError as e:
        if e.resp.status in (403, 429):
            raise QuotaExceededError(str(e))
        raise


def _fetch_comments(youtube: Any, video_id: str, max_comments: int = 500) -> list[dict]:
    comments = []
    page_token = None

    while len(comments) < max_comments:
        kwargs: dict = dict(
            part="snippet",
            videoId=video_id,
            maxResults=min(100, max_comments - len(comments)),
            textFormat="plainText",
        )
        if page_token:
            kwargs["pageToken"] = page_token

        resp = youtube.commentThreads().list(**kwargs).execute()

        for item in resp.get("items", []):
            top = item["snippet"]["topLevelComment"]["snippet"]
            published = top.get("publishedAt")
            comments.append({
                "yt_comment_id": item["id"],
                "author": top.get("authorDisplayName", ""),
                "text": top.get("textDisplay", ""),
                "like_count": int(top.get("likeCount", 0)),
                "published_at": datetime.fromisoformat(published.replace("Z", "+00:00")) if published else None,
            })

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return comments
