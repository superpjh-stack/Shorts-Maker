"""Video, summary, and script query endpoints."""

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shorts_maker.api.deps import get_db
from shorts_maker.models import Job, Script, Summary, Video

router = APIRouter(prefix="/api/jobs/{job_id}", tags=["videos"])


class VideoResponse(BaseModel):
    id: str
    title: str
    channel_name: str | None
    url: str
    view_count: int | None
    like_count: int | None
    duration_sec: int | None
    local_path: str | None
    downloaded_at: datetime | None


class SummaryResponse(BaseModel):
    id: str
    video_id: str
    transcript: str | None
    summary: str | None


class ScriptResponse(BaseModel):
    id: str
    narration: str
    timeline: list[dict]
    title: str | None
    description: str | None
    tags: list[str]


async def _ensure_job_exists(job_id: str, db: AsyncSession) -> None:
    result = await db.execute(select(Job).where(Job.id == job_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Job not found")


@router.get("/videos", response_model=list[VideoResponse])
async def list_videos(job_id: str, db: AsyncSession = Depends(get_db)):
    """List all videos found for a job."""
    await _ensure_job_exists(job_id, db)
    result = await db.execute(select(Video).where(Video.job_id == job_id))
    return [
        VideoResponse(
            id=v.id,
            title=v.title,
            channel_name=v.channel_name,
            url=v.url,
            view_count=v.view_count,
            like_count=v.like_count,
            duration_sec=v.duration_sec,
            local_path=v.local_path,
            downloaded_at=v.downloaded_at,
        )
        for v in result.scalars().all()
    ]


@router.get("/summaries", response_model=list[SummaryResponse])
async def list_summaries(job_id: str, db: AsyncSession = Depends(get_db)):
    """List all AI summaries for a job."""
    await _ensure_job_exists(job_id, db)
    result = await db.execute(select(Summary).where(Summary.job_id == job_id))
    return [
        SummaryResponse(
            id=s.id,
            video_id=s.video_id,
            transcript=s.transcript,
            summary=s.summary,
        )
        for s in result.scalars().all()
    ]


@router.get("/script", response_model=ScriptResponse)
async def get_script(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get the generated script for a job."""
    await _ensure_job_exists(job_id, db)
    result = await db.execute(select(Script).where(Script.job_id == job_id))
    script = result.scalar_one_or_none()
    if not script:
        raise HTTPException(status_code=404, detail="Script not generated yet")

    return ScriptResponse(
        id=script.id,
        narration=script.narration,
        timeline=json.loads(script.timeline),
        title=script.title,
        description=script.description,
        tags=json.loads(script.tags) if script.tags else [],
    )
