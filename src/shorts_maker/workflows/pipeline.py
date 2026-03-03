"""Main Prefect pipeline: keyword -> search -> download -> AI -> edit -> upload."""

import json
import logging

from prefect import flow, task
from prefect.futures import as_completed
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from shorts_maker.ai_processor.scriptwriter import ScriptWriter
from shorts_maker.ai_processor.summarizer import VideoSummarizer
from shorts_maker.api.events import (
    emit_done,
    emit_edit_done,
    emit_error,
    emit_keywords_done,
    emit_log,
    emit_shorts_collected,
    emit_step_update,
    emit_summary_done,
    emit_upload_done,
)
from shorts_maker.config import settings
from shorts_maker.database import async_session
from shorts_maker.models import Script, Summary, Upload, Video
from shorts_maker.uploader.auth import YouTubeAuth
from shorts_maker.uploader.upload import UploadMetadata, YouTubeUploader
from shorts_maker.video_downloader.downloader import VideoDownloader
from shorts_maker.video_downloader.subtitle import SubtitleExtractor
from shorts_maker.video_editor.editor import ShortsEditor
from shorts_maker.workflows.helpers import update_job_status as _update_job_status
from shorts_maker.youtube_searcher.client import YouTubeSearcher

logger = logging.getLogger(__name__)

# Step labels matching frontend DEFAULT_STEPS
STEPS = {
    "search": "검색",
    "download": "다운로드",
    "summarize": "AI 요약",
    "edit": "편집",
    "upload": "업로드",
}


@task(name="search-youtube", retries=2, retry_delay_seconds=10)
def search_youtube(keyword: str, job_id: str) -> list[dict]:
    """Search YouTube for Shorts matching the keyword."""
    searcher = YouTubeSearcher()
    results = searcher.search_shorts(keyword, max_results=10)
    return [r.model_dump() for r in results]


@task(name="save-videos-to-db")
async def save_videos_to_db(video_dicts: list[dict], job_id: str) -> list[str]:
    """Persist search results to the database."""
    async with async_session() as session:
        for v in video_dicts:
            stmt = sqlite_insert(Video).values(
                id=v["video_id"],
                job_id=job_id,
                title=v["title"],
                channel_name=v["channel_name"],
                url=v["url"],
                view_count=v["view_count"],
                like_count=v["like_count"],
                duration_sec=v["duration_sec"],
            ).on_conflict_do_nothing(index_elements=["id"])
            await session.execute(stmt)
        await session.commit()
    return [v["video_id"] for v in video_dicts]


@task(name="download-video", retries=1, retry_delay_seconds=5)
def download_video(video_url: str) -> dict:
    """Download a single video."""
    downloader = VideoDownloader()
    result = downloader.download(video_url)
    return {"video_id": result.video_id, "file_path": result.file_path, "duration": result.duration_sec}


@task(name="extract-subtitles")
def extract_subtitles(video_path: str, video_id: str) -> dict:
    """Extract transcript from a downloaded video."""
    extractor = SubtitleExtractor()
    transcript = extractor.extract(video_path, video_id=video_id)
    return {
        "video_id": video_id,
        "full_text": transcript.full_text,
        "language": transcript.language,
        "segments": [
            {"start": s.start, "end": s.end, "text": s.text}
            for s in transcript.segments
        ],
    }


@task(name="summarize-video", retries=2, retry_delay_seconds=5)
def summarize_video(transcript_text: str, video_id: str) -> dict:
    """Summarize a video transcript with Claude, returning summary + keywords."""
    from shorts_maker.video_downloader.subtitle import Transcript

    t = Transcript(video_id=video_id, language="", full_text=transcript_text)
    summarizer = VideoSummarizer()
    result = summarizer.summarize(t)
    return {"video_id": video_id, "summary": result.summary, "keywords": result.keywords}


@task(name="save-summaries")
async def save_summaries(
    summaries: list[dict], transcripts: list[dict], job_id: str
) -> list[str]:
    """Save summaries and transcripts to the database."""
    transcript_map = {t["video_id"]: t["full_text"] for t in transcripts}
    async with async_session() as session:
        texts = []
        for s in summaries:
            obj = Summary(
                video_id=s["video_id"],
                job_id=job_id,
                transcript=transcript_map.get(s["video_id"], ""),
                summary=s["summary"],
            )
            session.add(obj)
            texts.append(s["summary"])
        await session.commit()
    return texts


@task(name="generate-script", retries=2, retry_delay_seconds=5)
def generate_script(summary_texts: list[str], keyword: str) -> dict:
    """Generate a unified Shorts script."""
    writer = ScriptWriter()
    script = writer.generate_script(summary_texts, keyword)
    return {
        "narration": script.narration,
        "timeline": [
            {
                "order": e.order,
                "source_video_index": e.source_video_index,
                "clip_start_sec": e.clip_start_sec,
                "clip_end_sec": e.clip_end_sec,
                "narration_segment": e.narration_segment,
            }
            for e in script.timeline
        ],
        "title": script.title,
        "description": script.description,
        "tags": script.tags,
    }


@task(name="save-script")
async def save_script(script_data: dict, job_id: str) -> None:
    """Save generated script to the database."""
    async with async_session() as session:
        obj = Script(
            job_id=job_id,
            narration=script_data["narration"],
            timeline=json.dumps(script_data["timeline"]),
            title=script_data["title"],
            description=script_data["description"],
            tags=json.dumps(script_data["tags"]),
        )
        session.add(obj)
        await session.commit()


@task(name="edit-video")
def edit_video(script_data: dict, video_files: list[str], job_id: str) -> dict:
    """Edit clips into a final Shorts video."""
    from shorts_maker.ai_processor.scriptwriter import ShortsScript, TimelineEntry

    script = ShortsScript(
        narration=script_data["narration"],
        timeline=[TimelineEntry(**e) for e in script_data["timeline"]],
        title=script_data["title"],
        description=script_data["description"],
        tags=script_data["tags"],
    )

    editor = ShortsEditor()
    result = editor.create_shorts(script, video_files, job_id)

    thumbnail = editor.generate_thumbnail(result.output_path, script.title, job_id)

    return {
        "output_path": result.output_path,
        "thumbnail_path": thumbnail,
        "duration": result.duration_sec,
    }


@task(name="upload-to-youtube", retries=3, retry_delay_seconds=30)
def upload_to_youtube(
    video_path: str,
    thumbnail_path: str,
    script_data: dict,
) -> dict:
    """Upload the final video to YouTube (as private)."""
    metadata = UploadMetadata(
        title=script_data["title"],
        description=script_data["description"],
        tags=script_data["tags"],
        privacy_status="private",
    )

    uploader = YouTubeUploader()
    result = uploader.upload(video_path, metadata)
    return {
        "youtube_id": result.youtube_id,
        "url": result.url,
        "privacy_status": result.privacy_status,
    }


@task(name="save-upload")
async def save_upload(upload_data: dict, edit_data: dict, job_id: str) -> None:
    """Save upload result to the database."""
    async with async_session() as session:
        obj = Upload(
            job_id=job_id,
            youtube_id=upload_data["youtube_id"],
            output_path=edit_data["output_path"],
            thumbnail_path=edit_data.get("thumbnail_path"),
            status="uploaded",
            privacy_status=upload_data["privacy_status"],
        )
        session.add(obj)
        await session.commit()


@flow(name="shorts-maker-pipeline", log_prints=True)
async def create_shorts(keyword: str, job_id: str, auto_upload: bool = False) -> dict:
    """Main pipeline: keyword -> search -> download -> transcribe -> summarize -> script -> edit -> upload.

    Args:
        keyword: Search term for YouTube Shorts.
        job_id: Database job ID for tracking progress.
        auto_upload: If True, upload to YouTube automatically.
    """
    settings.ensure_dirs()

    try:
        # ── Phase 1: Search ──────────────────────────────────────────────
        emit_step_update(job_id, "search", STEPS["search"], "running", progress=0)
        emit_log(job_id, f"Searching YouTube for '{keyword}'...")
        await _update_job_status(job_id, "searching")

        video_dicts = search_youtube(keyword, job_id)
        await save_videos_to_db(video_dicts, job_id)

        # Emit shorts_collected (matching ShortsVideo schema)
        collected = [
            {
                "id": v["video_id"],
                "title": v["title"],
                "channelName": v["channel_name"],
                "thumbnailUrl": f"https://i.ytimg.com/vi/{v['video_id']}/hqdefault.jpg",
                "viewCount": v["view_count"],
                "likeCount": v["like_count"],
                "url": v["url"],
            }
            for v in video_dicts
        ]
        emit_shorts_collected(job_id, collected)
        emit_step_update(job_id, "search", STEPS["search"], "done")
        emit_log(job_id, f"Found {len(video_dicts)} Shorts videos")

        # ── Phase 2 + 3: Download → Transcribe → Summarize (streaming pipeline) ─
        # All downloads are submitted at once. The moment each download finishes,
        # Whisper transcription starts immediately — no waiting for the rest.
        # Likewise, Claude summarization starts the moment each transcript is ready.
        total = len(video_dicts)
        emit_step_update(job_id, "download", STEPS["download"], "running", progress=0)
        emit_log(job_id, f"Submitting {total} downloads in parallel...")
        await _update_job_status(job_id, "downloading")

        # Submit all downloads at once
        dl_submitted = [download_video.submit(v["url"]) for v in video_dicts]

        # As each download completes → immediately submit transcription
        t_futures: dict = {}  # {transcript_future: dl_result}
        dl_count = 0
        for dl_future in as_completed(dl_submitted):
            try:
                dl = dl_future.result()
            except Exception as exc:
                emit_log(job_id, f"Download failed, skipping: {exc}")
                continue
            dl_count += 1
            emit_step_update(
                job_id, "download", STEPS["download"], "running",
                progress=int(dl_count / total * 100),
                message=f"{dl_count}/{total} 다운로드 완료",
            )
            t_futures[extract_subtitles.submit(dl["file_path"], dl["video_id"])] = dl

        if not t_futures:
            raise RuntimeError("No videos could be downloaded")

        emit_step_update(job_id, "download", STEPS["download"], "done",
            message=f"{dl_count}/{total} downloaded")
        emit_log(job_id, f"Downloaded {dl_count}/{total} — transcription already in progress")

        # As each transcript completes → immediately submit summarization
        emit_step_update(job_id, "summarize", STEPS["summarize"], "running", progress=0)
        emit_log(job_id, "Transcribing with Whisper and summarizing with Claude in parallel...")
        await _update_job_status(job_id, "processing")

        s_futures: dict = {}  # {summary_future: (dl_result, transcript_result)}
        t_count = 0
        for t_future in as_completed(list(t_futures.keys())):
            try:
                t = t_future.result()
            except Exception as exc:
                emit_log(job_id, f"Transcription failed, skipping: {exc}")
                continue
            dl = t_futures[t_future]
            t_count += 1
            emit_step_update(
                job_id, "summarize", STEPS["summarize"], "running",
                progress=int(t_count / dl_count * 40),
                message=f"{t_count}/{dl_count} 자막 추출",
            )
            s_futures[summarize_video.submit(t["full_text"], t["video_id"])] = (dl, t)

        if not s_futures:
            raise RuntimeError("No transcripts could be extracted")

        # Collect summaries as they arrive, emitting each one immediately
        downloads: list[dict] = []
        transcripts: list[dict] = []
        summaries: list[dict] = []
        s_count = 0
        total_s = len(s_futures)
        for s_future in as_completed(list(s_futures.keys())):
            try:
                s = s_future.result()
            except Exception as exc:
                emit_log(job_id, f"Summarization failed, skipping: {exc}")
                continue
            dl, t = s_futures[s_future]
            downloads.append(dl)
            transcripts.append(t)
            summaries.append(s)
            s_count += 1
            emit_summary_done(job_id, s["video_id"], s["summary"])
            if s.get("keywords"):
                emit_keywords_done(job_id, s["video_id"], s["keywords"])
            emit_step_update(
                job_id, "summarize", STEPS["summarize"], "running",
                progress=40 + int(s_count / total_s * 40),
                message=f"{s_count}/{total_s} AI 요약 완료",
            )

        if not summaries:
            raise RuntimeError("No summaries could be generated")

        # Update local_path in DB for all successfully processed videos
        async with async_session() as session:
            for dl in downloads:
                db_result = await session.execute(
                    select(Video).where(Video.id == dl["video_id"])
                )
                video = db_result.scalar_one_or_none()
                if video:
                    video.local_path = dl["file_path"]
            await session.commit()

        summary_texts = await save_summaries(summaries, transcripts, job_id)

        # Phase 3b: Script generation
        emit_step_update(
            job_id, "summarize", STEPS["summarize"], "running", progress=80,
            message="Generating integrated script...",
        )
        emit_log(job_id, "Generating unified Shorts script...")

        script_data = generate_script(summary_texts, keyword)
        await save_script(script_data, job_id)

        emit_step_update(job_id, "summarize", STEPS["summarize"], "done")
        emit_log(job_id, f"Script generated: {script_data['title']}")

        # ── Phase 4: Edit ────────────────────────────────────────────────
        emit_step_update(job_id, "edit", STEPS["edit"], "running", progress=0)
        emit_log(job_id, "Editing video with FFmpeg...")
        await _update_job_status(job_id, "editing")

        video_files = [dl["file_path"] for dl in downloads]
        edit_data = edit_video(script_data, video_files, job_id)

        preview_url = f"/api/jobs/{job_id}/preview"
        emit_edit_done(job_id, preview_url)
        emit_step_update(job_id, "edit", STEPS["edit"], "done")
        emit_log(job_id, f"Video edited: {edit_data['output_path']}")

        # ── Phase 5: Upload (optional) ───────────────────────────────────
        if auto_upload:
            emit_step_update(job_id, "upload", STEPS["upload"], "running", progress=0)
            emit_log(job_id, "Uploading to YouTube...")
            await _update_job_status(job_id, "uploading")

            upload_data = upload_to_youtube(
                edit_data["output_path"],
                edit_data["thumbnail_path"],
                script_data,
            )
            await save_upload(upload_data, edit_data, job_id)

            emit_upload_done(job_id, upload_data["url"])
            emit_step_update(job_id, "upload", STEPS["upload"], "done")
            emit_log(job_id, f"Uploaded: {upload_data['url']}")
        else:
            async with async_session() as session:
                obj = Upload(
                    job_id=job_id,
                    output_path=edit_data["output_path"],
                    thumbnail_path=edit_data.get("thumbnail_path"),
                    status="pending",
                )
                session.add(obj)
                await session.commit()
            emit_step_update(
                job_id, "upload", STEPS["upload"], "pending",
                message="Ready to upload (manual trigger)",
            )
            emit_log(job_id, "Video ready for manual upload")

        # ── Done ─────────────────────────────────────────────────────────
        await _update_job_status(job_id, "completed")
        emit_log(job_id, "Pipeline completed successfully")
        emit_done(job_id)

        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": edit_data["output_path"],
            "videos_found": len(video_dicts),
            "videos_downloaded": len(downloads),
            "summaries_generated": len(summaries),
        }

    except Exception as exc:
        logger.exception("Pipeline failed for job %s", job_id)
        await _update_job_status(job_id, "failed", error=str(exc))
        emit_error(job_id, "pipeline", str(exc))
        emit_done(job_id)
        raise
