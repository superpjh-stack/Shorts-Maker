"""Job management endpoints."""

import asyncio
import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from shorts_maker.api.deps import get_db
from shorts_maker.models import Job, Script, Summary, Upload, Video

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class CreateJobRequest(BaseModel):
    keyword: str
    video_count: int = 10
    language: str = "ko"
    max_duration: int = 60
    sort_by: str = "date"          # relevance | date | viewCount
    published_within: str = "month"  # "" | week | month | year


class RemixJobRequest(BaseModel):
    keyword: str
    auto_upload: bool = False


class JobResponse(BaseModel):
    id: str
    keyword: str
    status: str
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class JobDetailResponse(JobResponse):
    video_count: int = 0
    summary_count: int = 0
    has_script: bool = False
    has_upload: bool = False


@router.post("", status_code=201, response_model=JobResponse)
async def create_job(req: CreateJobRequest, db: AsyncSession = Depends(get_db)):
    """Create a new shorts-maker job and start the pipeline."""
    job = Job(keyword=req.keyword)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Trigger pipeline in background
    asyncio.create_task(_run_pipeline(job.id, req.keyword))

    return JobResponse(
        id=job.id,
        keyword=job.keyword,
        status=job.status,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


async def _run_pipeline(job_id: str, keyword: str) -> None:
    """Run simulation pipeline (real pipeline requires yt-dlp/Whisper/FFmpeg)."""
    from shorts_maker.workflows.simulation import simulate_pipeline

    try:
        await simulate_pipeline(job_id=job_id, keyword=keyword)
    except Exception:
        logger.exception("Simulation failed for job %s", job_id)


@router.post("/remix", status_code=201, response_model=JobResponse)
async def create_remix_job(req: RemixJobRequest, db: AsyncSession = Depends(get_db)):
    """Create a remix job using the cache-first fast pipeline.

    Uses existing downloaded videos, transcripts, and summaries where possible.
    Target: under 1 minute (8-19s cache hit, 32-58s cold start).
    """
    job = Job(keyword=req.keyword)
    db.add(job)
    await db.commit()
    await db.refresh(job)

    asyncio.create_task(_run_remix_pipeline(job.id, req.keyword, req.auto_upload))

    return JobResponse(
        id=job.id,
        keyword=job.keyword,
        status=job.status,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


async def _run_remix_pipeline(job_id: str, keyword: str, auto_upload: bool = False) -> None:
    """Run the remix pipeline in background."""
    from shorts_maker.workflows.remix_pipeline import remix_pipeline

    try:
        await remix_pipeline(job_id=job_id, keyword=keyword, auto_upload=auto_upload)
    except Exception:
        logger.exception("Remix pipeline failed for job %s", job_id)


@router.get("", response_model=list[JobResponse])
async def list_jobs(
    skip: int = 0,
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List all jobs with pagination, newest first."""
    result = await db.execute(
        select(Job).order_by(Job.created_at.desc()).offset(skip).limit(limit)
    )
    jobs = result.scalars().all()
    return [
        JobResponse(
            id=j.id,
            keyword=j.keyword,
            status=j.status,
            error=j.error,
            created_at=j.created_at,
            updated_at=j.updated_at,
        )
        for j in jobs
    ]


@router.get("/{job_id}", response_model=JobDetailResponse)
async def get_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get job details including counts."""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    video_count = len((await db.execute(select(Video).where(Video.job_id == job_id))).scalars().all())
    summary_count = len((await db.execute(select(Summary).where(Summary.job_id == job_id))).scalars().all())
    has_script = (await db.execute(select(Script).where(Script.job_id == job_id))).scalar_one_or_none() is not None
    has_upload = (await db.execute(select(Upload).where(Upload.job_id == job_id))).scalar_one_or_none() is not None

    return JobDetailResponse(
        id=job.id,
        keyword=job.keyword,
        status=job.status,
        error=job.error,
        created_at=job.created_at,
        updated_at=job.updated_at,
        video_count=video_count,
        summary_count=summary_count,
        has_script=has_script,
        has_upload=has_upload,
    )


@router.delete("/{job_id}", status_code=204)
async def delete_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a job and all related data."""
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    await db.delete(job)
    await db.commit()


@router.get("/{job_id}/events")
async def job_events(job_id: str, db: AsyncSession = Depends(get_db)):
    """SSE endpoint for real-time job status updates (7 event types).

    Event types match frontend SSEEvent union:
      step_update, log, shorts_collected, summary_done,
      edit_done, upload_done, error
    """
    from shorts_maker.api.events import stream_events

    result = await db.execute(select(Job).where(Job.id == job_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Job not found")

    return EventSourceResponse(stream_events(job_id))


@router.get("/{job_id}/preview")
async def preview_video(job_id: str, db: AsyncSession = Depends(get_db)):
    """Serve the edited output video for a job.

    Returns the MP4 file from data/outputs/{job_id}.mp4.
    Returns 404 if the job doesn't exist or the video hasn't been rendered
    (e.g. simulation mode where no real video is produced).
    """
    from pathlib import Path
    from shorts_maker.config import settings

    result = await db.execute(select(Job).where(Job.id == job_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Job not found")

    video_path = Path(settings.output_dir) / f"{job_id}.mp4"
    if not video_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Video not found. In simulation mode no actual video is rendered.",
        )

    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=f"{job_id}.mp4",
    )


# Alias at /jobs/{id}/stream for the Next.js frontend proxy
stream_router = APIRouter(tags=["sse"])


@stream_router.get("/jobs/{job_id}/stream")
async def job_stream(job_id: str, db: AsyncSession = Depends(get_db)):
    """SSE stream endpoint (proxied by Next.js frontend)."""
    from shorts_maker.api.events import stream_events

    result = await db.execute(select(Job).where(Job.id == job_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Job not found")

    return EventSourceResponse(stream_events(job_id))
