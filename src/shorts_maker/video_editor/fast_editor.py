"""FFmpeg direct stream copy editor for fast Shorts remixing.

No moviepy dependency -- uses subprocess calls to ffmpeg/ffprobe only.
Target: 10-15 seconds for the edit step.
"""

import json
import logging
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from shorts_maker.ai_processor.scriptwriter import ShortsScript
from shorts_maker.config import settings

logger = logging.getLogger(__name__)

SHORTS_WIDTH = 1080
SHORTS_HEIGHT = 1920
MAX_DURATION = 60


@dataclass
class FastEditResult:
    output_path: str
    duration_sec: float


def stream_copy_edit(
    script: ShortsScript,
    video_files: list[str],
    job_id: str,
    output_dir: str | None = None,
) -> FastEditResult:
    """Fast edit using FFmpeg stream copy (no re-encoding).

    Falls back to selective transcoding only when input resolutions differ.

    Args:
        script: The shorts script with timeline entries.
        video_files: Paths to source video files.
        job_id: Job identifier for output naming.
        output_dir: Override output directory.

    Returns:
        FastEditResult with the final output path and duration.
    """
    out_dir = output_dir or settings.output_dir
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    output_path = f"{out_dir}/{job_id}_remix.mp4"

    # Step 1: Cut individual clips with stream copy
    clip_paths: list[str] = []
    resolutions: set[tuple[int, int]] = set()

    for entry in script.timeline:
        idx = entry.source_video_index
        if idx >= len(video_files):
            logger.warning("stream_copy_edit: source index %d out of range, skipping", idx)
            continue

        src_path = video_files[idx]
        if not Path(src_path).exists():
            logger.warning("stream_copy_edit: file not found %s, skipping", src_path)
            continue

        w, h = _ffprobe_resolution(src_path)
        resolutions.add((w, h))

        clip_path = f"{out_dir}/{job_id}_clip_{entry.order}.mp4"
        _ffmpeg_cut_stream_copy(
            src_path, clip_path, entry.clip_start_sec, entry.clip_end_sec
        )
        if Path(clip_path).exists():
            clip_paths.append(clip_path)

    if not clip_paths:
        raise RuntimeError("stream_copy_edit: no valid clips produced")

    # Step 2: Decide concat strategy
    needs_transcode = len(resolutions) > 1
    if needs_transcode:
        logger.info(
            "Resolution mismatch detected (%s), using transcode concat",
            resolutions,
        )
        _ffmpeg_concat_transcode(clip_paths, output_path)
    else:
        logger.info("Uniform resolution, using stream copy concat")
        _ffmpeg_concat_stream_copy(clip_paths, output_path)

    # Verify duration and trim if needed
    duration = _ffprobe_duration(output_path)
    if duration > MAX_DURATION:
        trimmed = f"{out_dir}/{job_id}_remix_trimmed.mp4"
        _ffmpeg_cut_stream_copy(output_path, trimmed, 0.0, float(MAX_DURATION))
        Path(output_path).unlink(missing_ok=True)
        Path(trimmed).rename(output_path)
        duration = float(MAX_DURATION)

    # Clean up intermediate clips
    for cp in clip_paths:
        Path(cp).unlink(missing_ok=True)

    logger.info("stream_copy_edit done: %s (%.1fs)", output_path, duration)
    return FastEditResult(output_path=output_path, duration_sec=duration)


# ── FFmpeg helpers ────────────────────────────────────────────────────────


def _ffmpeg_cut_stream_copy(
    input_path: str, output_path: str, start: float, end: float
) -> None:
    """Cut a segment using stream copy (no re-encoding)."""
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start:.3f}",
        "-to", f"{end:.3f}",
        "-i", input_path,
        "-c", "copy",
        "-avoid_negative_ts", "make_zero",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        logger.error("ffmpeg cut failed: %s", result.stderr[-500:] if result.stderr else "")
        raise RuntimeError(f"ffmpeg cut failed for {input_path}")


def _ffmpeg_concat_stream_copy(clip_paths: list[str], output_path: str) -> None:
    """Concatenate clips using FFmpeg concat demuxer (stream copy)."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False
    ) as f:
        for cp in clip_paths:
            safe_path = cp.replace("\\", "/")
            f.write(f"file '{safe_path}'\n")
        list_path = f.name

    try:
        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", list_path,
            "-c", "copy",
            output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0:
            logger.error("ffmpeg concat failed: %s", result.stderr[-500:] if result.stderr else "")
            raise RuntimeError("ffmpeg concat stream copy failed")
    finally:
        Path(list_path).unlink(missing_ok=True)


def _ffmpeg_concat_transcode(clip_paths: list[str], output_path: str) -> None:
    """Concatenate clips with transcoding to uniform 9:16 resolution."""
    filter_parts = []
    inputs = []
    for i, cp in enumerate(clip_paths):
        inputs.extend(["-i", cp])
        filter_parts.append(
            f"[{i}:v]scale={SHORTS_WIDTH}:{SHORTS_HEIGHT}:force_original_aspect_ratio=decrease,"
            f"pad={SHORTS_WIDTH}:{SHORTS_HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}]"
        )

    n = len(clip_paths)
    streams = "".join(f"[v{i}][{i}:a]" for i in range(n))
    filter_complex = ";".join(filter_parts) + f";{streams}concat=n={n}:v=1:a=1[outv][outa]"

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        logger.error("ffmpeg transcode concat failed: %s", result.stderr[-500:] if result.stderr else "")
        raise RuntimeError("ffmpeg transcode concat failed")


def _ffprobe_resolution(file_path: str) -> tuple[int, int]:
    """Probe video resolution. Returns (width, height)."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "json",
        file_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        return int(stream["width"]), int(stream["height"])
    except Exception:
        logger.warning("Could not probe resolution for %s, assuming 1080x1920", file_path)
        return SHORTS_WIDTH, SHORTS_HEIGHT


def _ffprobe_duration(file_path: str) -> float:
    """Probe video duration in seconds."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        file_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        data = json.loads(result.stdout)
        return float(data["format"]["duration"])
    except Exception:
        logger.warning("Could not probe duration for %s", file_path)
        return 0.0
