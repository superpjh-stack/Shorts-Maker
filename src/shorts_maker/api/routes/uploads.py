"""Upload management endpoints."""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shorts_maker.api.deps import get_db
from shorts_maker.models import Job, Script, Upload

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/jobs/{job_id}/upload", tags=["uploads"])


class UploadResponse(BaseModel):
    id: str
    job_id: str
    youtube_id: str | None
    output_path: str
    thumbnail_path: str | None
    status: str
    privacy_status: str | None
    published_at: datetime | None


class PrivacyUpdateRequest(BaseModel):
    privacy_status: str  # "public" or "unlisted"


@router.get("", response_model=UploadResponse)
async def get_upload(job_id: str, db: AsyncSession = Depends(get_db)):
    """Get upload status for a job."""
    result = await db.execute(select(Upload).where(Upload.job_id == job_id))
    upload = result.scalar_one_or_none()
    if not upload:
        raise HTTPException(status_code=404, detail="No upload found for this job")

    return UploadResponse(
        id=upload.id,
        job_id=upload.job_id,
        youtube_id=upload.youtube_id,
        output_path=upload.output_path,
        thumbnail_path=upload.thumbnail_path,
        status=upload.status,
        privacy_status=upload.privacy_status,
        published_at=upload.published_at,
    )


class TriggerUploadRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    visibility: str = "private"


@router.post("", status_code=202, response_model=UploadResponse)
async def trigger_upload(
    job_id: str,
    req: TriggerUploadRequest = TriggerUploadRequest(),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger upload for a completed job."""
    from pathlib import Path

    from shorts_maker.config import settings

    result = await db.execute(select(Upload).where(Upload.job_id == job_id))
    upload = result.scalar_one_or_none()

    # Upload 레코드가 없으면 job 존재 확인 후 자동 생성
    if not upload:
        job_result = await db.execute(select(Job).where(Job.id == job_id))
        job = job_result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        output_path = str(Path(settings.output_dir) / f"{job_id}.mp4")
        upload = Upload(job_id=job_id, output_path=output_path, status="pending")
        db.add(upload)
        await db.commit()
        await db.refresh(upload)

    if upload.status not in ("pending", "failed"):
        raise HTTPException(status_code=400, detail=f"Cannot upload: status is {upload.status}")

    # Get script for metadata
    script_result = await db.execute(select(Script).where(Script.job_id == job_id))
    script = script_result.scalar_one_or_none()

    # script가 없어도 req에 title이 있으면 업로드 가능
    if not script and not req.title:
        raise HTTPException(status_code=400, detail="Script not generated yet and no title provided")

    # 영상 파일 존재 확인
    if not Path(upload.output_path).exists():
        raise HTTPException(
            status_code=422,
            detail=f"편집된 영상 파일이 없습니다: {upload.output_path}. "
                   "시뮬레이션 모드에서는 실제 영상이 생성되지 않아 YouTube 업로드를 할 수 없습니다.",
        )

    import json

    from shorts_maker.uploader.upload import UploadMetadata, YouTubeUploader

    # 프론트엔드에서 받은 값 우선, 없으면 script에서 가져옴
    script_tags = json.loads(script.tags) if script and script.tags else []
    metadata = UploadMetadata(
        title=req.title or (script.title if script else None) or "Shorts",
        description=req.description or (script.description if script else None) or "",
        tags=req.tags if req.tags is not None else script_tags,
        privacy_status=req.visibility,
    )

    try:
        uploader = YouTubeUploader()
        up_result = uploader.upload(upload.output_path, metadata)

        upload.youtube_id = up_result.youtube_id
        upload.status = "uploaded"
        upload.privacy_status = up_result.privacy_status
        await db.commit()
        await db.refresh(upload)
    except Exception as exc:
        upload.status = "failed"
        await db.commit()
        raise HTTPException(status_code=500, detail=str(exc))

    return UploadResponse(
        id=upload.id,
        job_id=upload.job_id,
        youtube_id=upload.youtube_id,
        output_path=upload.output_path,
        thumbnail_path=upload.thumbnail_path,
        status=upload.status,
        privacy_status=upload.privacy_status,
        published_at=upload.published_at,
    )


@router.patch("", response_model=UploadResponse)
async def update_privacy(
    job_id: str,
    req: PrivacyUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Change the privacy status of an uploaded video (private -> public)."""
    if req.privacy_status not in ("public", "unlisted", "private"):
        raise HTTPException(status_code=400, detail="Invalid privacy status")

    result = await db.execute(select(Upload).where(Upload.job_id == job_id))
    upload = result.scalar_one_or_none()
    if not upload:
        raise HTTPException(status_code=404, detail="No upload found")

    if not upload.youtube_id:
        raise HTTPException(status_code=400, detail="Video not uploaded to YouTube yet")

    from shorts_maker.uploader.upload import YouTubeUploader

    uploader = YouTubeUploader()
    uploader.set_privacy(upload.youtube_id, req.privacy_status)

    upload.privacy_status = req.privacy_status
    if req.privacy_status == "public":
        upload.status = "published"
        upload.published_at = datetime.utcnow()
    await db.commit()
    await db.refresh(upload)

    return UploadResponse(
        id=upload.id,
        job_id=upload.job_id,
        youtube_id=upload.youtube_id,
        output_path=upload.output_path,
        thumbnail_path=upload.thumbnail_path,
        status=upload.status,
        privacy_status=upload.privacy_status,
        published_at=upload.published_at,
    )
