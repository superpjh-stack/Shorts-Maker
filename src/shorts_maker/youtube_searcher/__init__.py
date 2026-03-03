"""YouTube Data API v3 search module."""

from shorts_maker.youtube_searcher.client import YouTubeSearcher
from shorts_maker.youtube_searcher.schemas import VideoMetadata

__all__ = ["YouTubeSearcher", "VideoMetadata"]
