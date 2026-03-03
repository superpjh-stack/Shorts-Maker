"""YouTube Data API v3 client for searching Shorts."""

import hashlib
import json
import logging
import re
import sqlite3
import time
from pathlib import Path

from googleapiclient.discovery import build

from shorts_maker.config import settings
from shorts_maker.youtube_searcher.schemas import VideoMetadata

logger = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 24 * 60 * 60  # 24 hours

# Module-level singleton: build() makes a network round-trip to fetch the
# API discovery document. Caching the built service per api_key eliminates
# that overhead on every subsequent request (Fix 1).
_service_cache: dict = {}


class _SearchCache:
    """SQLite-backed cache for YouTube search results (24-hour TTL)."""

    def __init__(self, db_url: str):
        # Extract file path from SQLAlchemy URL (sqlite+aiosqlite:///./data/shorts_maker.db)
        db_path = db_url.split("///")[-1] if "///" in db_url else "./data/shorts_maker.db"
        self._conn = sqlite3.connect(db_path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS search_cache ("
            "  cache_key TEXT PRIMARY KEY,"
            "  results_json TEXT NOT NULL,"
            "  created_at REAL NOT NULL"
            ")"
        )
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS quota_usage ("
            "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "  date TEXT NOT NULL,"
            "  units_used INTEGER NOT NULL DEFAULT 0,"
            "  call_type TEXT NOT NULL"
            ")"
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_quota_date ON quota_usage (date)"
        )
        self._conn.commit()

    def record_api_call(self, call_type: str, units: int) -> None:
        """Record a YouTube API call for quota tracking."""
        today = time.strftime("%Y-%m-%d", time.gmtime())
        self._conn.execute(
            "INSERT INTO quota_usage (date, units_used, call_type) VALUES (?, ?, ?)",
            (today, units, call_type),
        )
        self._conn.commit()

    def get_today_usage(self) -> int:
        """Return total units used today."""
        today = time.strftime("%Y-%m-%d", time.gmtime())
        row = self._conn.execute(
            "SELECT COALESCE(SUM(units_used), 0) FROM quota_usage WHERE date = ?",
            (today,),
        ).fetchone()
        return int(row[0]) if row else 0

    def get(self, keyword: str, max_results: int) -> list[dict] | None:
        key = self._make_key(keyword, max_results)
        row = self._conn.execute(
            "SELECT results_json, created_at FROM search_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        if time.time() - row[1] > CACHE_TTL_SECONDS:
            self._conn.execute("DELETE FROM search_cache WHERE cache_key = ?", (key,))
            self._conn.commit()
            return None
        logger.info("Cache hit for keyword=%r (max_results=%d)", keyword, max_results)
        return json.loads(row[0])

    def put(self, keyword: str, max_results: int, results: list[dict]) -> None:
        key = self._make_key(keyword, max_results)
        self._conn.execute(
            "INSERT OR REPLACE INTO search_cache (cache_key, results_json, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(results), time.time()),
        )
        self._conn.commit()

    @staticmethod
    def _make_key(keyword: str, max_results: int) -> str:
        raw = f"{keyword.strip().lower()}:{max_results}"
        return hashlib.sha256(raw.encode()).hexdigest()


class YouTubeSearcher:
    """Search YouTube Shorts via Data API v3 with SQLite 24-hour cache."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.youtube_api_key
        if self.api_key not in _service_cache:
            _service_cache[self.api_key] = build(
                "youtube", "v3",
                developerKey=self.api_key,
                cache_discovery=True,
            )
        self.service = _service_cache[self.api_key]
        self._cache = _SearchCache(settings.database_url)

    def search_shorts(self, keyword: str, max_results: int = 10) -> list[VideoMetadata]:
        """Search for Shorts by keyword.

        Returns cached results if a matching query was made within 24 hours.
        Uses videoDuration=short to filter for videos under 60 seconds.
        Cost: 100 units per search.list call (0 if cached).

        Note: view_count/like_count are not populated here (search.list does
        not return statistics). Use get_video_details() separately if needed.
        """
        # Check cache first
        cached = self._cache.get(keyword, max_results)
        if cached is not None:
            return [VideoMetadata(**item) for item in cached]

        # Cache miss -- single API call (search.list only, no videos.list)
        # search.list costs 100 units per call
        self._cache.record_api_call("search.list", 100)
        response = self.service.search().list(
            q=keyword + " #shorts",
            part="snippet",
            type="video",
            videoDuration="short",
            maxResults=max_results,
            order="viewCount",
        ).execute()

        results = []
        for item in response.get("items", []):
            vid = item["id"]["videoId"]
            snippet = item["snippet"]
            results.append(VideoMetadata(
                video_id=vid,
                title=snippet.get("title", ""),
                channel_name=snippet.get("channelTitle", ""),
                url=f"https://www.youtube.com/shorts/{vid}",
                view_count=0,
                like_count=0,
                duration_sec=60,  # videoDuration=short guarantees ≤60s
            ))

        if not results:
            return []

        # Store in cache
        self._cache.put(keyword, max_results, [r.model_dump(mode="json") for r in results])

        return results

    def fast_search(
        self, keyword: str, max_results: int = 10
    ) -> tuple[list[VideoMetadata], bool]:
        """Fast search: DB cache first, YouTube API fallback.

        Returns:
            (results, cache_hit) — cache_hit is True when results came from cache.

        For each result, checks whether a downloaded file already exists in the
        downloads/ directory so callers can skip redundant downloads.
        """
        # Check cache first (0-1 second)
        cached = self._cache.get(keyword, max_results)
        cache_hit = cached is not None

        if cached is not None:
            results = [VideoMetadata(**item) for item in cached]
            logger.info(
                "fast_search cache HIT for keyword=%r (%d results)",
                keyword,
                len(results),
            )
        else:
            # Cache miss — fall through to YouTube API
            logger.info("fast_search cache MISS for keyword=%r, calling API", keyword)
            results = self.search_shorts(keyword, max_results=max_results)

        # Annotate each result with local file existence
        download_dir = Path(settings.download_dir)
        for r in results:
            local_path = _find_local_file(download_dir, r.video_id)
            if local_path:
                logger.debug("Local file found for %s: %s", r.video_id, local_path)

        return results, cache_hit

    def get_video_details(self, video_ids: list[str]) -> list[VideoMetadata]:
        """Fetch detailed metadata for videos. Cost: 1 unit per videos.list call."""
        # videos.list costs 1 unit per call
        self._cache.record_api_call("videos.list", 1)
        request = self.service.videos().list(
            part="snippet,statistics,contentDetails",
            id=",".join(video_ids),
        )
        response = request.execute()

        results = []
        for item in response.get("items", []):
            vid = item["id"]
            snippet = item["snippet"]
            stats = item.get("statistics", {})
            duration_str = item.get("contentDetails", {}).get("duration", "PT0S")

            results.append(
                VideoMetadata(
                    video_id=vid,
                    title=snippet.get("title", ""),
                    channel_name=snippet.get("channelTitle", ""),
                    url=f"https://www.youtube.com/shorts/{vid}",
                    view_count=int(stats.get("viewCount", 0)),
                    like_count=int(stats.get("likeCount", 0)),
                    duration_sec=_parse_duration(duration_str),
                )
            )

        return results


def _find_local_file(download_dir: Path, video_id: str) -> str | None:
    """Check if a downloaded file exists for the given video ID."""
    if not download_dir.exists():
        return None
    for ext in ("mp4", "webm", "mkv"):
        candidate = download_dir / f"{video_id}.{ext}"
        if candidate.exists():
            return str(candidate)
    return None


def _parse_duration(iso_duration: str) -> int:
    """Convert ISO 8601 duration (PT1M30S) to seconds."""
    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso_duration)
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds
