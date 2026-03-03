"""DB cache probe for reusing downloaded videos and generated summaries.

Queries Job, Video (including tags column), and Summary tables to find
reusable assets from previous completed jobs.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shorts_maker.models import Job, Summary, Video

logger = logging.getLogger(__name__)


@dataclass
class CachedAsset:
    """A reusable video asset with optional transcript and summary."""

    video_id: str
    title: str
    channel_name: str
    url: str
    file_path: str
    view_count: int = 0
    like_count: int = 0
    duration_sec: int = 60
    transcript: str | None = None
    summary: str | None = None


@dataclass
class ProbeResult:
    """Result of a cache probe."""

    assets: list[CachedAsset] = field(default_factory=list)
    keyword: str = ""

    @property
    def has_assets(self) -> bool:
        return len(self.assets) > 0

    @property
    def video_ids_with_summaries(self) -> set[str]:
        return {a.video_id for a in self.assets if a.summary is not None}

    @property
    def video_ids_with_transcripts(self) -> set[str]:
        return {a.video_id for a in self.assets if a.transcript is not None}

    def transcript_map(self) -> dict[str, str]:
        """Return {video_id: transcript_text} for cached transcripts."""
        return {
            a.video_id: a.transcript
            for a in self.assets
            if a.transcript is not None
        }

    def summary_map(self) -> dict[str, str]:
        """Return {video_id: summary_text} for cached summaries."""
        return {
            a.video_id: a.summary
            for a in self.assets
            if a.summary is not None
        }


class CacheProbe:
    """Probe DB for reusable assets from previous jobs.

    Search strategies (in priority order):
    1. Exact keyword match on Job.keyword (most relevant)
    2. Tag-based match on Video.tags JSON array (keyword similarity)
    3. Title substring match on Video.title (fallback)
    """

    async def probe(
        self,
        keyword: str,
        session: AsyncSession,
        max_results: int = 20,
    ) -> ProbeResult:
        """Search for reusable assets matching the keyword.

        Args:
            keyword: Search keyword to match.
            session: Async database session.
            max_results: Maximum number of assets to return.

        Returns:
            ProbeResult with matched assets.
        """
        result = ProbeResult(keyword=keyword)
        seen_ids: set[str] = set()

        # Strategy 1: Exact keyword match via completed Jobs
        exact_assets = await self._probe_by_keyword(keyword, session, max_results)
        for asset in exact_assets:
            if asset.video_id not in seen_ids:
                result.assets.append(asset)
                seen_ids.add(asset.video_id)

        # Strategy 2: Tag-based match on Video.tags (only if we need more)
        tag_assets: list[CachedAsset] = []
        remaining = max_results - len(result.assets)
        if remaining > 0:
            tag_assets = await self._probe_by_tags(keyword, session, remaining)
            for asset in tag_assets:
                if asset.video_id not in seen_ids:
                    result.assets.append(asset)
                    seen_ids.add(asset.video_id)

        # Strategy 3: Title substring match (only if we need more)
        remaining = max_results - len(result.assets)
        if remaining > 0:
            title_assets = await self._probe_by_title(keyword, session, remaining)
            for asset in title_assets:
                if asset.video_id not in seen_ids:
                    result.assets.append(asset)
                    seen_ids.add(asset.video_id)

        logger.info(
            "cache_probe: keyword=%r found %d assets (exact=%d, tags=%d, title=%d)",
            keyword,
            len(result.assets),
            len(exact_assets),
            len(tag_assets),
            len(result.assets) - len(exact_assets) - len(tag_assets),
        )
        return result

    async def _probe_by_keyword(
        self, keyword: str, session: AsyncSession, limit: int
    ) -> list[CachedAsset]:
        """Find videos from completed jobs with matching keyword."""
        job_result = await session.execute(
            select(Job).where(Job.keyword == keyword, Job.status == "completed")
        )
        past_jobs = job_result.scalars().all()
        assets: list[CachedAsset] = []

        for job in past_jobs:
            vid_result = await session.execute(
                select(Video).where(
                    Video.job_id == job.id,
                    Video.local_path.isnot(None),
                )
            )
            for video in vid_result.scalars().all():
                if video.local_path and Path(video.local_path).exists():
                    asset = await self._to_asset(video, session)
                    if asset:
                        assets.append(asset)
                        if len(assets) >= limit:
                            return assets
        return assets

    async def _probe_by_tags(
        self, keyword: str, session: AsyncSession, limit: int
    ) -> list[CachedAsset]:
        """Find videos tagged with the keyword via Video.tags JSON array.

        Video.tags stores a JSON array like '["keyword1", "keyword2"]'.
        SQLite's LIKE with the keyword inside the JSON string is sufficient
        for exact keyword matching within the array.
        """
        result = await session.execute(
            select(Video).where(
                Video.tags.contains(keyword),
                Video.local_path.isnot(None),
            )
        )
        assets: list[CachedAsset] = []
        for video in result.scalars().all():
            if video.local_path and Path(video.local_path).exists():
                asset = await self._to_asset(video, session)
                if asset:
                    assets.append(asset)
                    if len(assets) >= limit:
                        return assets
        return assets

    async def _probe_by_title(
        self, keyword: str, session: AsyncSession, limit: int
    ) -> list[CachedAsset]:
        """Find videos whose title contains the keyword."""
        result = await session.execute(
            select(Video).where(
                Video.title.contains(keyword),
                Video.local_path.isnot(None),
            )
        )
        assets: list[CachedAsset] = []
        for video in result.scalars().all():
            if video.local_path and Path(video.local_path).exists():
                asset = await self._to_asset(video, session)
                if asset:
                    assets.append(asset)
                    if len(assets) >= limit:
                        return assets
        return assets

    async def _to_asset(
        self, video: Video, session: AsyncSession
    ) -> CachedAsset | None:
        """Convert a Video ORM row to a CachedAsset."""
        if not video.local_path:
            return None

        sum_result = await session.execute(
            select(Summary).where(Summary.video_id == video.id)
        )
        summary_row = sum_result.scalar_one_or_none()

        return CachedAsset(
            video_id=video.id,
            title=video.title,
            channel_name=video.channel_name or "",
            url=video.url,
            file_path=video.local_path,
            view_count=video.view_count or 0,
            like_count=video.like_count or 0,
            duration_sec=video.duration_sec or 60,
            transcript=summary_row.transcript if summary_row else None,
            summary=summary_row.summary if summary_row else None,
        )
