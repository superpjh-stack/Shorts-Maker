"""Tests for SQLAlchemy models."""

import pytest
from sqlalchemy import select

from shorts_maker.models import Job, Script, Summary, Upload, Video


@pytest.mark.asyncio
async def test_create_job(db_session):
    job = Job(keyword="funny cats")
    db_session.add(job)
    await db_session.commit()

    result = await db_session.execute(select(Job))
    saved = result.scalar_one()
    assert saved.keyword == "funny cats"
    assert saved.status == "pending"
    assert saved.id is not None


@pytest.mark.asyncio
async def test_job_video_relationship(db_session):
    job = Job(keyword="test")
    db_session.add(job)
    await db_session.commit()

    video = Video(
        id="abc123",
        job_id=job.id,
        title="Test Video",
        url="https://youtube.com/shorts/abc123",
    )
    db_session.add(video)
    await db_session.commit()

    result = await db_session.execute(select(Job).where(Job.id == job.id))
    saved_job = result.scalar_one()
    assert len(saved_job.videos) == 1
    assert saved_job.videos[0].title == "Test Video"


@pytest.mark.asyncio
async def test_cascade_delete(db_session):
    job = Job(keyword="test")
    db_session.add(job)
    await db_session.commit()

    video = Video(id="v1", job_id=job.id, title="Vid", url="https://example.com")
    summary = Summary(video_id="v1", job_id=job.id, summary="Test summary")
    db_session.add_all([video, summary])
    await db_session.commit()

    await db_session.delete(job)
    await db_session.commit()

    result = await db_session.execute(select(Video))
    assert result.scalars().all() == []

    result = await db_session.execute(select(Summary))
    assert result.scalars().all() == []
