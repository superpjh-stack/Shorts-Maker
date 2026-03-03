"""Shared helpers used by both pipeline.py and remix_pipeline.py."""

import logging

from sqlalchemy import select

from shorts_maker.database import async_session
from shorts_maker.models import Job

logger = logging.getLogger(__name__)


async def update_job_status(job_id: str, status: str, error: str | None = None) -> None:
    """Update the status (and optional error) of a Job row in the database."""
    async with async_session() as session:
        result = await session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one()
        job.status = status
        if error:
            job.error = error
        await session.commit()
