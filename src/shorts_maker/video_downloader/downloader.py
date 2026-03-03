"""yt-dlp based video downloader."""

import logging
from dataclasses import dataclass
from pathlib import Path

import yt_dlp

from shorts_maker.config import settings

logger = logging.getLogger(__name__)


@dataclass
class DownloadResult:
    video_id: str
    file_path: str
    duration_sec: float


class VideoDownloader:
    """Download YouTube videos using yt-dlp."""

    def __init__(self, output_dir: str | None = None):
        self.output_dir = output_dir or settings.download_dir
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

    def download(self, video_url: str) -> DownloadResult:
        """Download a single video (max 720p, max 60s).

        Returns the local file path and metadata.
        """
        ydl_opts = {
            "format": "bestvideo[height<=720]+bestaudio/best[height<=720]",
            "outtmpl": f"{self.output_dir}/%(id)s.%(ext)s",
            "merge_output_format": "mp4",
            "quiet": True,
            "no_warnings": True,
            "match_filter": yt_dlp.utils.match_filter_func("duration < 61"),
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(video_url, download=True)
            if info is None:
                raise RuntimeError(f"Failed to download: {video_url}")

            video_id = info["id"]
            ext = info.get("ext", "mp4")
            file_path = f"{self.output_dir}/{video_id}.{ext}"
            duration = info.get("duration", 0)

            logger.info("Downloaded %s (%.1fs) -> %s", video_id, duration, file_path)
            return DownloadResult(
                video_id=video_id,
                file_path=file_path,
                duration_sec=duration,
            )

    def download_if_missing(self, video_url: str, video_id: str) -> DownloadResult:
        """Download only if the file doesn't already exist locally.

        Checks for existing files with common extensions (mp4, webm, mkv).
        Returns immediately if a local file is found.
        """
        for ext in ("mp4", "webm", "mkv"):
            candidate = Path(self.output_dir) / f"{video_id}.{ext}"
            if candidate.exists():
                logger.info("download_if_missing: reusing %s", candidate)
                return DownloadResult(
                    video_id=video_id,
                    file_path=str(candidate),
                    duration_sec=60,  # approximate; exact duration not known without probe
                )
        return self.download(video_url)

    def download_batch(self, video_urls: list[str]) -> list[DownloadResult]:
        """Download multiple videos sequentially."""
        results = []
        for url in video_urls:
            try:
                result = self.download(url)
                results.append(result)
            except Exception:
                logger.exception("Failed to download %s", url)
        return results
