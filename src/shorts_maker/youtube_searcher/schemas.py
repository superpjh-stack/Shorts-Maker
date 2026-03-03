"""Pydantic schemas for YouTube search results."""

from datetime import datetime

from pydantic import BaseModel


class VideoMetadata(BaseModel):
    video_id: str
    title: str
    channel_name: str
    url: str
    view_count: int = 0
    like_count: int = 0
    duration_sec: int = 0
    published_at: datetime | None = None
