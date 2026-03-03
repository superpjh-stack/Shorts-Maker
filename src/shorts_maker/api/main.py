"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shorts_maker.api.deps import get_db
from shorts_maker.api.routes import jobs, uploads, videos
from shorts_maker.config import settings
from shorts_maker.database import init_db
from shorts_maker.logging_config import setup_logging
from shorts_maker.models import Job, Script, Upload

setup_logging(level="DEBUG" if settings.app_env == "development" else "INFO")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    logger.info("Initializing database...")
    await init_db()
    settings.ensure_dirs()
    logger.info("Shorts Maker API ready")
    yield


app = FastAPI(
    title="Shorts Maker API",
    version="0.1.0",
    description="YouTube Shorts automation system",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://localhost:\d+",
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(jobs.router)
app.include_router(jobs.stream_router)  # /jobs/{id}/stream for Next.js proxy
app.include_router(videos.router)
app.include_router(uploads.router)


@app.get("/api/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """Service health check with DB connectivity verification."""
    try:
        await db.execute(select(Job).limit(1))
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
    return {"status": "ok", "version": "0.1.0", "database": db_status}


@app.get("/api/settings/youtube-auth")
async def youtube_auth_status():
    """Check if YouTube OAuth credentials are configured."""
    from shorts_maker.uploader.auth import YouTubeAuth

    auth = YouTubeAuth()
    return {"authenticated": auth.is_authenticated()}


@app.post("/api/settings/youtube-auth")
async def youtube_auth_start():
    """Start YouTube OAuth flow."""
    from shorts_maker.uploader.auth import YouTubeAuth

    auth = YouTubeAuth()
    try:
        auth.get_credentials()
        return {"status": "authenticated"}
    except FileNotFoundError as e:
        return {"status": "error", "detail": str(e)}


@app.get("/api/history")
async def get_history(db: AsyncSession = Depends(get_db)):
    """Get upload history: completed and failed uploads with job/script info."""
    result = await db.execute(
        select(Job, Upload, Script)
        .join(Upload, Upload.job_id == Job.id)
        .outerjoin(Script, Script.job_id == Job.id)
        .order_by(Upload.created_at.desc())
        .limit(50)
    )
    rows = result.all()

    items = []
    for job, upload, script in rows:
        youtube_url = (
            f"https://youtu.be/{upload.youtube_id}" if upload.youtube_id else ""
        )
        title = (script.title if script and script.title else None) or job.keyword
        # Map backend status to frontend-expected values: uploaded->done, failed->error
        _status_map = {"uploaded": "done", "published": "done", "failed": "error"}
        status = _status_map.get(upload.status, "error")
        uploaded_at = upload.published_at or upload.created_at
        items.append(
            {
                "id": upload.id,
                "keyword": job.keyword,
                "title": title,
                "youtubeUrl": youtube_url,
                "thumbnailUrl": "",
                "viewCount": 0,
                "uploadedAt": uploaded_at.isoformat(),
                "status": status,
            }
        )
    return items


@app.get("/api/settings/quota")
async def youtube_quota():
    """Get approximate YouTube API quota usage for today."""
    from shorts_maker.youtube_searcher.client import _SearchCache

    try:
        cache = _SearchCache(settings.database_url)
        used = cache.get_today_usage()
    except Exception:
        used = 0
    return {
        "daily_limit": 10000,
        "estimated_used": used,
        "remaining": max(0, 10000 - used),
    }


def main():
    """Run the API server."""
    import uvicorn

    uvicorn.run(
        "shorts_maker.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=(settings.app_env == "development"),
    )


if __name__ == "__main__":
    main()
