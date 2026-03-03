"""YouTube upload module - OAuth2 auth and video upload."""

from shorts_maker.uploader.auth import YouTubeAuth
from shorts_maker.uploader.upload import UploadMetadata, UploadResult, YouTubeUploader

__all__ = ["YouTubeAuth", "YouTubeUploader", "UploadMetadata", "UploadResult"]
