"""YouTube video upload via Data API v3."""

import logging
from dataclasses import dataclass, field
from datetime import datetime

from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from shorts_maker.uploader.auth import YouTubeAuth

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


@dataclass
class UploadMetadata:
    title: str
    description: str
    tags: list[str] = field(default_factory=list)
    category_id: str = "22"  # People & Blogs
    privacy_status: str = "private"  # Always start private
    made_for_kids: bool = False


@dataclass
class UploadResult:
    youtube_id: str
    url: str
    privacy_status: str


class YouTubeUploader:
    """Upload videos to YouTube."""

    def __init__(self, auth: YouTubeAuth | None = None):
        self.auth = auth or YouTubeAuth()

    def upload(self, video_path: str, metadata: UploadMetadata) -> UploadResult:
        """Upload a video file to YouTube.

        Default privacy is 'private' -- requires manual review before publishing.
        """
        creds = self.auth.get_credentials()
        service = build("youtube", "v3", credentials=creds)

        body = {
            "snippet": {
                "title": metadata.title[:100],
                "description": metadata.description[:5000],
                "tags": metadata.tags[:30],
                "categoryId": metadata.category_id,
            },
            "status": {
                "privacyStatus": metadata.privacy_status,
                "selfDeclaredMadeForKids": metadata.made_for_kids,
            },
        }

        media = MediaFileUpload(
            video_path,
            mimetype="video/mp4",
            resumable=True,
            chunksize=256 * 1024,
        )

        request = service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        response = None
        retries = 0
        while response is None:
            try:
                _, response = request.next_chunk()
            except Exception:
                retries += 1
                if retries > MAX_RETRIES:
                    raise
                logger.warning("Upload chunk failed, retry %d/%d", retries, MAX_RETRIES)

        youtube_id = response["id"]
        logger.info("Uploaded: https://youtu.be/%s (status=%s)", youtube_id, metadata.privacy_status)

        return UploadResult(
            youtube_id=youtube_id,
            url=f"https://youtu.be/{youtube_id}",
            privacy_status=metadata.privacy_status,
        )

    def set_privacy(self, youtube_id: str, privacy_status: str) -> None:
        """Change a video's privacy status (e.g., private -> public)."""
        creds = self.auth.get_credentials()
        service = build("youtube", "v3", credentials=creds)

        service.videos().update(
            part="status",
            body={
                "id": youtube_id,
                "status": {"privacyStatus": privacy_status},
            },
        ).execute()
        logger.info("Updated %s privacy to %s", youtube_id, privacy_status)

    def schedule_publish(self, youtube_id: str, publish_at: datetime) -> None:
        """Schedule a private video to publish at a specific time."""
        creds = self.auth.get_credentials()
        service = build("youtube", "v3", credentials=creds)

        service.videos().update(
            part="status",
            body={
                "id": youtube_id,
                "status": {
                    "privacyStatus": "private",
                    "publishAt": publish_at.isoformat(),
                },
            },
        ).execute()
        logger.info("Scheduled %s for %s", youtube_id, publish_at.isoformat())
