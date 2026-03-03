"""Remix Prefect pipeline: cache-first fast Shorts generation.

Separate from pipeline.py (which is the original full pipeline and fallback).
Target: under 1 minute total (8-19s cache hit, 32-58s cold start).
"""

import asyncio
import json
import logging
import time
from pathlib import Path

from prefect import flow, task
from prefect.futures import as_completed
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from shorts_maker.ai_processor.scriptwriter import ScriptWriter, ShortsScript, TimelineEntry
from shorts_maker.api.events import (
    emit_done,
    emit_edit_done,
    emit_error,
    emit_log,
    emit_remix_cache_hit,
    emit_remix_progress,
    emit_shorts_collected,
    emit_step_update,
    emit_summary_done,
    emit_upload_done,
)
from shorts_maker.asset_cache.cache_probe import CacheProbe
from shorts_maker.config import settings
from shorts_maker.database import async_session
from shorts_maker.models import Script, Summary, Upload, Video
from shorts_maker.video_downloader.downloader import VideoDownloader
from shorts_maker.video_downloader.subtitle import SubtitleExtractor
from shorts_maker.video_editor.fast_editor import FastEditResult, stream_copy_edit
from shorts_maker.workflows.helpers import update_job_status as _update_job_status
from shorts_maker.youtube_searcher.client import YouTubeSearcher, _find_local_file

logger = logging.getLogger(__name__)

REMIX_STEPS = {
    "cache_lookup": "캐시 조회",
    "search": "빠른 검색",
    "download": "스마트 다운로드",
    "transcribe": "자막 추출",
    "script": "스크립트 생성",
    "edit": "빠른 편집",
    "upload": "YouTube 업로드",
}


def select_downloads(video_dicts: list[dict], top_n: int = 5) -> list[dict]:
    """Select top N videos by view_count for downloading.

    From 10 search results, pick the 5 most-viewed to minimize download
    time while keeping the most popular content.
    """
    sorted_videos = sorted(
        video_dicts,
        key=lambda v: v.get("view_count") or 0,
        reverse=True,
    )
    selected = sorted_videos[:top_n]
    logger.info(
        "select_downloads: picked %d/%d videos (top view_count: %s)",
        len(selected),
        len(video_dicts),
        [v.get("view_count", 0) for v in selected],
    )
    return selected


# ── Tasks ─────────────────────────────────────────────────────────────────


@task(name="remix-cache-probe")
async def cache_probe_task(keyword: str) -> dict:
    """Probe DB for reusable assets from previous jobs."""
    probe = CacheProbe()
    async with async_session() as session:
        result = await probe.probe(keyword, session, max_results=20)

    return {
        "transcript_map": result.transcript_map(),
        "summary_map": result.summary_map(),
        "asset_count": len(result.assets),
    }


@task(name="remix-save-videos")
async def save_videos_to_db(
    video_dicts: list[dict], job_id: str, keyword: str = ""
) -> list[str]:
    """Persist search results to the database with keyword tag."""
    async with async_session() as session:
        for v in video_dicts:
            # Build tags: merge existing tags with current keyword
            existing_result = await session.execute(
                select(Video.tags).where(Video.id == v["video_id"])
            )
            existing_tags_raw = existing_result.scalar_one_or_none()
            tags_set: set[str] = set()
            if existing_tags_raw:
                try:
                    tags_set = set(json.loads(existing_tags_raw))
                except (json.JSONDecodeError, TypeError):
                    pass
            if keyword:
                tags_set.add(keyword)

            stmt = sqlite_insert(Video).values(
                id=v["video_id"],
                job_id=job_id,
                title=v["title"],
                channel_name=v["channel_name"],
                url=v["url"],
                view_count=v["view_count"],
                like_count=v["like_count"],
                duration_sec=v["duration_sec"],
                tags=json.dumps(sorted(tags_set)) if tags_set else None,
            ).on_conflict_do_update(
                index_elements=["id"],
                set_={"tags": json.dumps(sorted(tags_set)) if tags_set else None},
            )
            await session.execute(stmt)
        await session.commit()
    return [v["video_id"] for v in video_dicts]


@task(name="remix-smart-download", retries=1, retry_delay_seconds=5)
def smart_download(video_url: str, video_id: str) -> dict:
    """Download only if the file doesn't already exist locally."""
    download_dir = Path(settings.download_dir)
    local = _find_local_file(download_dir, video_id)
    if local:
        logger.info("smart_download: reusing cached file %s", local)
        return {"video_id": video_id, "file_path": local, "duration": 60}

    downloader = VideoDownloader()
    result = downloader.download(video_url)
    return {
        "video_id": result.video_id,
        "file_path": result.file_path,
        "duration": result.duration_sec,
    }


@task(name="remix-cached-transcribe")
def cached_transcribe(
    video_path: str,
    video_id: str,
    cached_transcripts: dict[str, str],
) -> dict:
    """Use cached transcript if available, otherwise run Whisper."""
    if video_id in cached_transcripts:
        logger.info("cached_transcribe: reusing transcript for %s", video_id)
        return {"video_id": video_id, "full_text": cached_transcripts[video_id]}

    extractor = SubtitleExtractor()
    transcript = extractor.extract(video_path, video_id=video_id)
    return {"video_id": video_id, "full_text": transcript.full_text}


@task(name="remix-summarize", retries=2, retry_delay_seconds=5)
def summarize_video(transcript_text: str, video_id: str) -> dict:
    """Summarize a video transcript with Claude."""
    from shorts_maker.ai_processor.summarizer import VideoSummarizer
    from shorts_maker.video_downloader.subtitle import Transcript

    t = Transcript(video_id=video_id, language="", full_text=transcript_text)
    summarizer = VideoSummarizer()
    summary = summarizer.summarize(t)
    return {"video_id": video_id, "summary": summary}


@task(name="remix-generate-script", retries=2, retry_delay_seconds=5)
def generate_script_streaming(summary_texts: list[str], keyword: str) -> dict:
    """Generate a Shorts script with Claude (streaming response)."""
    writer = ScriptWriter()
    script = writer.generate_script_streaming(summary_texts, keyword)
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


@task(name="remix-save-summaries")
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


@task(name="remix-save-script")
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


@task(name="remix-stream-copy-edit")
def fast_edit_task(script_data: dict, video_files: list[str], job_id: str) -> dict:
    """Run FFmpeg stream copy edit as a Prefect task."""
    script = ShortsScript(
        narration=script_data["narration"],
        timeline=[TimelineEntry(**e) for e in script_data["timeline"]],
        title=script_data["title"],
        description=script_data["description"],
        tags=script_data["tags"],
    )
    result = stream_copy_edit(script, video_files, job_id)
    return {
        "output_path": result.output_path,
        "duration": result.duration_sec,
    }


# ── Main Flow ─────────────────────────────────────────────────────────────


@flow(name="remix-shorts-pipeline", log_prints=True)
async def remix_pipeline(job_id: str, keyword: str, auto_upload: bool = False) -> dict:
    """Cache-first remix pipeline for fast Shorts generation.

    Steps:
        1. cache_probe()        -- DB lookup for existing data      (0-2s)
        2. fast_search()        -- cache miss only hits YouTube API (0-15s)
        3. smart_download()     -- skip already-downloaded files    (0-20s, parallel)
        4. cached_transcribe()  -- skip already-transcribed videos  (0-15s, parallel)
           + summarize_video()  -- Claude API parallel              (parallel)
        5. generate_script()    -- Claude streaming script          (5-10s)
        6. stream_copy_edit()   -- FFmpeg stream copy editing       (10-15s)
    """
    settings.ensure_dirs()
    _t0 = time.monotonic()

    try:
        # ── Step 1: Cache Probe ───────────────────────────────────────────
        emit_step_update(job_id, "cache_lookup", REMIX_STEPS["cache_lookup"], "running", progress=0)
        emit_log(job_id, f"Checking cache for '{keyword}'...")
        await _update_job_status(job_id, "searching")

        probe_data = await cache_probe_task(keyword)
        cached_transcript_map: dict[str, str] = probe_data["transcript_map"]
        cached_summary_map: dict[str, str] = probe_data["summary_map"]

        emit_step_update(job_id, "cache_lookup", REMIX_STEPS["cache_lookup"], "done")
        emit_log(
            job_id,
            f"Cache: {probe_data['asset_count']} assets, "
            f"{len(cached_summary_map)} summaries found",
        )
        emit_remix_progress(job_id, "cache_lookup", time.monotonic() - _t0)

        # ── Step 2: Fast Search ───────────────────────────────────────────
        emit_step_update(job_id, "search", REMIX_STEPS["search"], "running", progress=0)
        searcher = YouTubeSearcher()
        results, cache_hit = searcher.fast_search(keyword, max_results=10)
        video_dicts = [r.model_dump() for r in results]

        # Report how many assets were reusable from cache
        total_videos = len(video_dicts)
        cached_count = sum(1 for v in video_dicts if v["video_id"] in cached_summary_map)
        emit_remix_cache_hit(job_id, cached_count=cached_count, total=total_videos)

        await save_videos_to_db(video_dicts, job_id, keyword=keyword)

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
        emit_step_update(job_id, "search", REMIX_STEPS["search"], "done")
        emit_log(job_id, f"Found {total_videos} videos (cache_hit={cache_hit}, cached_summaries={cached_count})")
        emit_remix_progress(job_id, "search", time.monotonic() - _t0)

        # ── Step 3: Smart Download (top 5, 20s timeout gate) ─────────────
        selected = select_downloads(video_dicts, top_n=5)
        total = len(selected)
        emit_step_update(job_id, "download", REMIX_STEPS["download"], "running", progress=0)
        emit_log(job_id, f"Downloading top {total} videos by view count...")
        await _update_job_status(job_id, "downloading")

        # Launch all downloads as asyncio tasks
        dl_tasks: dict[asyncio.Task, dict] = {}
        for v in selected:
            coro = asyncio.to_thread(
                smart_download.fn, v["url"], v["video_id"]
            )
            t = asyncio.create_task(coro)
            dl_tasks[t] = v

        # 20-second timeout gate: take whatever finishes in time
        done, pending = await asyncio.wait(
            dl_tasks.keys(), timeout=20, return_when=asyncio.ALL_COMPLETED
        )

        downloads: list[dict] = []
        for t in done:
            try:
                dl = t.result()
                downloads.append(dl)
            except Exception as exc:
                vid = dl_tasks[t]
                emit_log(job_id, f"Download failed for {vid['video_id']}: {exc}")

        # Cancel still-pending downloads
        if pending:
            emit_log(
                job_id,
                f"Timeout: {len(pending)} downloads still running, "
                f"proceeding with {len(downloads)} ready",
            )
            for t in pending:
                t.cancel()

        emit_step_update(
            job_id, "download", REMIX_STEPS["download"], "running",
            progress=100,
            message=f"{len(downloads)}/{total} 준비 완료",
        )

        if not downloads:
            raise RuntimeError("No videos could be downloaded within 20s timeout")

        emit_step_update(job_id, "download", REMIX_STEPS["download"], "done")
        emit_log(job_id, f"{len(downloads)}/{total} videos ready")
        emit_remix_progress(job_id, "download", time.monotonic() - _t0)

        # ── Step 4: Transcribe + Summarize (parallel) ─────────────────────
        emit_step_update(
            job_id, "transcribe", REMIX_STEPS["transcribe"], "running", progress=0
        )
        emit_log(job_id, "Transcribing and summarizing in parallel...")
        await _update_job_status(job_id, "processing")

        transcripts: list[dict] = []
        summaries: list[dict] = []

        # Separate cached vs needs-processing
        needs_processing: list[dict] = []
        for dl in downloads:
            vid = dl["video_id"]
            if vid in cached_summary_map:
                summaries.append({"video_id": vid, "summary": cached_summary_map[vid]})
                if vid in cached_transcript_map:
                    transcripts.append({"video_id": vid, "full_text": cached_transcript_map[vid]})
                emit_summary_done(job_id, vid, cached_summary_map[vid])
            else:
                needs_processing.append(dl)

        emit_log(
            job_id,
            f"{len(summaries)} cached, {len(needs_processing)} need processing",
        )

        # Submit all transcriptions in parallel
        if needs_processing:
            t_futures_map: dict = {}
            for dl in needs_processing:
                fut = cached_transcribe.submit(
                    dl["file_path"], dl["video_id"], cached_transcript_map
                )
                t_futures_map[fut] = dl

            # As each transcript completes -> submit summarization immediately
            s_futures_map: dict = {}
            t_done = 0
            total_t = len(t_futures_map)
            for t_future in as_completed(list(t_futures_map.keys())):
                dl = t_futures_map[t_future]
                try:
                    t = t_future.result()
                    transcripts.append(t)
                    t_done += 1
                    emit_step_update(
                        job_id, "transcribe", REMIX_STEPS["transcribe"], "running",
                        progress=int(t_done / total_t * 50),
                        message=f"{t_done}/{total_t} 자막 추출",
                    )
                    s_fut = summarize_video.submit(t["full_text"], t["video_id"])
                    s_futures_map[s_fut] = (dl, t)
                except Exception as exc:
                    emit_log(job_id, f"Transcription failed for {dl['video_id']}: {exc}")

            # Collect summaries (all Claude calls running in parallel)
            s_done = 0
            total_s = len(s_futures_map) if s_futures_map else 1
            for s_future in as_completed(list(s_futures_map.keys())):
                dl, t = s_futures_map[s_future]
                try:
                    s = s_future.result()
                    summaries.append(s)
                    s_done += 1
                    emit_summary_done(job_id, s["video_id"], s["summary"])
                    emit_step_update(
                        job_id, "transcribe", REMIX_STEPS["transcribe"], "running",
                        progress=50 + int(s_done / total_s * 50),
                        message=f"{s_done}/{total_s} AI 요약 완료",
                    )
                except Exception as exc:
                    emit_log(job_id, f"Summarization failed for {dl['video_id']}: {exc}")

        emit_step_update(job_id, "transcribe", REMIX_STEPS["transcribe"], "done")

        if not summaries:
            raise RuntimeError("No summaries could be generated or found in cache")

        # Update local_path in DB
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

        # ── Step 5: Script Generation (streaming) ─────────────────────────
        emit_step_update(job_id, "script", REMIX_STEPS["script"], "running", progress=0)
        emit_log(job_id, "Generating script with Claude (streaming)...")

        script_data = generate_script_streaming(summary_texts, keyword)
        await save_script(script_data, job_id)

        emit_step_update(job_id, "script", REMIX_STEPS["script"], "done")
        emit_log(job_id, f"Script: {script_data['title']}")
        emit_remix_progress(job_id, "script", time.monotonic() - _t0)

        # ── Step 6: Stream Copy Edit ──────────────────────────────────────
        emit_step_update(job_id, "edit", REMIX_STEPS["edit"], "running", progress=0)
        emit_log(job_id, "Editing with FFmpeg stream copy (fast)...")
        await _update_job_status(job_id, "editing")

        video_files = [dl["file_path"] for dl in downloads]
        edit_data = fast_edit_task(script_data, video_files, job_id)

        preview_url = f"/api/jobs/{job_id}/preview"
        emit_edit_done(job_id, preview_url)
        emit_step_update(job_id, "edit", REMIX_STEPS["edit"], "done")
        emit_log(job_id, f"Video edited: {edit_data['output_path']}")
        emit_remix_progress(job_id, "edit", time.monotonic() - _t0)

        # ── Step 7 (conditional): YouTube Upload ─────────────────────
        upload_url: str | None = None
        if auto_upload:
            emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "running", progress=0)
            emit_log(job_id, "YouTube 업로드 시작...")
            await _update_job_status(job_id, "uploading")

            try:
                from shorts_maker.uploader.upload import UploadMetadata, YouTubeUploader

                uploader = YouTubeUploader()
                metadata = UploadMetadata(
                    title=script_data["title"],
                    description=script_data["description"],
                    tags=script_data["tags"],
                    privacy_status="private",
                )

                upload_result = await asyncio.to_thread(
                    uploader.upload, edit_data["output_path"], metadata
                )

                async with async_session() as session:
                    obj = Upload(
                        job_id=job_id,
                        output_path=edit_data["output_path"],
                        youtube_id=upload_result.youtube_id,
                        youtube_url=upload_result.url,
                        status="uploaded",
                        privacy_status=upload_result.privacy_status,
                    )
                    session.add(obj)
                    await session.commit()

                upload_url = upload_result.url
                emit_upload_done(job_id, upload_result.url)
                emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "done")
                emit_log(job_id, f"YouTube 업로드 완료: {upload_result.url}")

            except Exception as upload_exc:
                logger.warning("Upload failed for job %s: %s", job_id, upload_exc)

                async with async_session() as session:
                    obj = Upload(
                        job_id=job_id,
                        output_path=edit_data["output_path"],
                        status="failed",
                    )
                    session.add(obj)
                    await session.commit()

                emit_error(job_id, "upload", str(upload_exc))
                emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "error")
                emit_log(job_id, f"업로드 실패. 수동 업로드: /api/jobs/{job_id}/preview")
        else:
            async with async_session() as session:
                obj = Upload(
                    job_id=job_id,
                    output_path=edit_data["output_path"],
                    status="pending",
                )
                session.add(obj)
                await session.commit()

        # ── Done ──────────────────────────────────────────────────────────
        await _update_job_status(job_id, "completed")
        emit_log(job_id, "Remix pipeline completed successfully")
        emit_done(job_id)

        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": edit_data["output_path"],
            "youtube_url": upload_url,
            "videos_found": len(video_dicts),
            "videos_downloaded": len(downloads),
            "summaries_generated": len(summaries),
            "cache_hit": cache_hit,
        }

    except Exception as exc:
        logger.exception("Remix pipeline failed for job %s", job_id)
        await _update_job_status(job_id, "failed", error=str(exc))
        emit_error(job_id, "pipeline", str(exc))
        emit_done(job_id)
        raise
