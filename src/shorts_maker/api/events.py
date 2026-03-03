"""In-memory SSE event bus for real-time pipeline updates.

Fan-out with event history replay:
- Each job's events are stored in a history buffer.
- Each SSE connection gets its own subscriber queue (fan-out, not drain).
- New connections replay all historical events first, then stream new ones.
- This correctly handles React Strict Mode double-mounts and browser reconnects.

SSE event types (matching frontend types/index.ts):
  step_update   - workflow step progress
  log           - free-form log line
  shorts_collected - search results arrived
  summary_done  - single video summary completed
  edit_done     - video editing finished
  upload_done   - YouTube upload finished
  error         - step-level error
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

# Per-job state
_history: dict[str, list[dict]] = {}               # job_id -> all emitted events (replay buffer)
_subscribers: dict[str, list[asyncio.Queue]] = {}  # job_id -> per-connection queues (fan-out)
_done_jobs: set[str] = set()                       # job_ids whose pipeline has finished


def cleanup(job_id: str) -> None:
    """Remove all state for a finished job (called once all subscribers have left)."""
    _history.pop(job_id, None)
    _subscribers.pop(job_id, None)
    _done_jobs.discard(job_id)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Public emitters (called from pipeline) ──────────────────────────────


def emit_step_update(
    job_id: str,
    step_id: str,
    label: str,
    status: str,
    progress: int | None = None,
    message: str | None = None,
) -> None:
    """Emit a step_update event."""
    event: dict = {
        "type": "step_update",
        "step": {
            "id": step_id,
            "label": label,
            "status": status,
        },
    }
    if progress is not None:
        event["step"]["progress"] = progress
    if message is not None:
        event["step"]["message"] = message
    _enqueue(job_id, event)


def emit_log(job_id: str, message: str) -> None:
    """Emit a log event."""
    _enqueue(job_id, {
        "type": "log",
        "message": message,
        "timestamp": _now(),
    })


def emit_shorts_collected(job_id: str, videos: list[dict]) -> None:
    """Emit shorts_collected with the list of found videos."""
    _enqueue(job_id, {
        "type": "shorts_collected",
        "videos": videos,
    })


def emit_summary_done(job_id: str, video_id: str, summary: str) -> None:
    """Emit summary_done for a single video."""
    _enqueue(job_id, {
        "type": "summary_done",
        "videoId": video_id,
        "summary": summary,
    })


def emit_keywords_done(job_id: str, video_id: str, keywords: list[str]) -> None:
    """Emit keywords_done with extracted topic tags for a single video."""
    _enqueue(job_id, {
        "type": "keywords_done",
        "videoId": video_id,
        "keywords": keywords,
    })


def emit_edit_done(job_id: str, preview_url: str) -> None:
    """Emit edit_done with the preview URL."""
    _enqueue(job_id, {
        "type": "edit_done",
        "previewUrl": preview_url,
    })


def emit_upload_done(job_id: str, youtube_url: str) -> None:
    """Emit upload_done with the YouTube URL."""
    _enqueue(job_id, {
        "type": "upload_done",
        "youtubeUrl": youtube_url,
    })


def emit_error(job_id: str, step: str, message: str) -> None:
    """Emit an error event."""
    _enqueue(job_id, {
        "type": "error",
        "step": step,
        "message": message,
    })


def emit_remix_cache_hit(job_id: str, cached_count: int, total: int) -> None:
    """Emit remix_cache_hit with cache statistics."""
    _enqueue(job_id, {
        "type": "remix_cache_hit",
        "cachedCount": cached_count,
        "totalCount": total,
        "timestamp": _now(),
    })


def emit_remix_progress(job_id: str, phase: str, elapsed_sec: float) -> None:
    """Emit remix_progress with timing data per phase."""
    _enqueue(job_id, {
        "type": "remix_progress",
        "phase": phase,
        "elapsedSec": round(elapsed_sec, 1),
        "timestamp": _now(),
    })


def emit_done(job_id: str) -> None:
    """Signal pipeline completion — closes all active subscriber streams.

    If no subscribers are connected, cleanup is performed immediately
    to prevent unbounded memory growth in _history.
    """
    _enqueue(job_id, None)
    # If no subscribers were connected, cleanup immediately
    if not _subscribers.get(job_id):
        cleanup(job_id)


# ── Stream consumer (used by SSE endpoint) ──────────────────────────────


async def stream_events(job_id: str):
    """Async generator with fan-out and event history replay.

    Algorithm (race-condition-free because asyncio is single-threaded):

    1. Register a personal queue in _subscribers FIRST — any events emitted
       after this point will be delivered to this queue.
    2. Take a snapshot of _history atomically (no await between step 1 & 2,
       so no events can slip through).
    3. Replay the snapshot to the client.
    4. Stream queued events (new events that arrived during/after replay).
    5. On client disconnect the finally block removes the subscriber; cleanup
       runs only after the last subscriber exits AND the job is done.
    """
    # Step 1: Register subscriber before snapshot (critical ordering)
    q: asyncio.Queue = asyncio.Queue()
    subs = _subscribers.setdefault(job_id, [])
    subs.append(q)

    try:
        # Step 2: Atomic snapshot — no await here, pipeline cannot interleave
        history_snapshot = list(_history.get(job_id, []))
        job_already_done = job_id in _done_jobs

        # Step 3: Replay history
        for event in history_snapshot:
            yield {"data": json.dumps(event)}

        # Step 4a: Job was already done before this connection — drain & exit
        if job_already_done:
            while not q.empty():
                extra = q.get_nowait()
                if extra is not None:
                    yield {"data": json.dumps(extra)}
            return

        # Step 4b: Stream new events as they arrive
        while True:
            try:
                event = await asyncio.wait_for(q.get(), timeout=60)
            except asyncio.TimeoutError:
                # Send keepalive comment and continue waiting
                yield {"data": json.dumps({"type": "log", "message": "keepalive", "timestamp": _now()})}
                continue
            if event is None:
                break
            yield {"data": json.dumps(event)}

    finally:
        # Remove this subscriber (runs on disconnect OR normal completion)
        try:
            subs.remove(q)
        except ValueError:
            pass
        # Clean up job state only after the job is done and all subscribers left
        if job_id in _done_jobs and not subs:
            cleanup(job_id)


# ── Internal ────────────────────────────────────────────────────────────


def _enqueue(job_id: str, event: dict | None) -> None:
    """Store event in history and fan-out to all active subscribers."""
    if event is None:
        # Mark job as done and send sentinel to all current subscribers
        _done_jobs.add(job_id)
        for q in list(_subscribers.get(job_id, [])):
            q.put_nowait(None)
        return

    # Append to replay buffer
    _history.setdefault(job_id, []).append(event)

    # Fan-out to all active subscribers
    for q in list(_subscribers.get(job_id, [])):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            logger.warning("SSE queue full for job %s, dropping event", job_id)
