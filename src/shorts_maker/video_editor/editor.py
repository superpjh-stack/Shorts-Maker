"""FFmpeg/moviepy based video editor for creating Shorts."""

import logging
from dataclasses import dataclass
from pathlib import Path

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    TextClip,
    VideoFileClip,
    concatenate_videoclips,
)
from moviepy.audio import fx as afx

from shorts_maker.ai_processor.scriptwriter import ShortsScript
from shorts_maker.config import settings

logger = logging.getLogger(__name__)

SHORTS_WIDTH = 1080
SHORTS_HEIGHT = 1920
SHORTS_FPS = 30
MAX_DURATION = 60


@dataclass
class EditResult:
    output_path: str
    duration_sec: float
    thumbnail_path: str | None = None


class ShortsEditor:
    """Create YouTube Shorts from clips according to a script timeline."""

    def __init__(self, output_dir: str | None = None):
        self.output_dir = output_dir or settings.output_dir
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

    def create_shorts(
        self,
        script: ShortsScript,
        video_files: list[str],
        job_id: str,
        bgm_path: str | None = None,
    ) -> EditResult:
        """Edit clips into a single Shorts video.

        Steps:
        1. Cut clips per timeline
        2. Resize to 9:16 (1080x1920)
        3. Add subtitle overlay per segment
        4. Mix background music (if provided)
        5. Render final MP4
        """
        clips = []

        for entry in script.timeline:
            idx = entry.source_video_index
            if idx >= len(video_files):
                logger.warning("Source video index %d out of range, skipping", idx)
                continue

            src = VideoFileClip(video_files[idx])
            try:
                start = min(entry.clip_start_sec, src.duration)
                end = min(entry.clip_end_sec, src.duration)
                if end <= start:
                    continue

                clip = src.subclipped(start, end)
                clip = _resize_to_shorts(clip)

                if entry.narration_segment:
                    txt = TextClip(
                        text=entry.narration_segment,
                        font_size=40,
                        color="white",
                        stroke_color="black",
                        stroke_width=2,
                        size=(SHORTS_WIDTH - 80, None),
                        method="caption",
                    )
                    txt = txt.with_duration(clip.duration).with_position(("center", SHORTS_HEIGHT - 300))
                    clip = CompositeVideoClip([clip, txt], size=(SHORTS_WIDTH, SHORTS_HEIGHT))

                clips.append(clip)
            finally:
                src.close()

        if not clips:
            raise RuntimeError("No valid clips produced from timeline")

        final = concatenate_videoclips(clips, method="compose")

        if final.duration > MAX_DURATION:
            final = final.subclipped(0, MAX_DURATION)

        if bgm_path and Path(bgm_path).exists():
            bgm = AudioFileClip(bgm_path).subclipped(0, final.duration)
            bgm = bgm.with_effects([afx.MultiplyVolume(0.15)])
            if final.audio:
                final = final.with_audio(
                    CompositeAudioClip([final.audio, bgm])
                )
            else:
                final = final.with_audio(bgm)

        output_path = f"{self.output_dir}/{job_id}_shorts.mp4"
        final.write_videofile(
            output_path,
            fps=SHORTS_FPS,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            logger=None,
        )

        duration = final.duration
        for c in clips:
            c.close()
        final.close()

        logger.info("Created shorts: %s (%.1fs)", output_path, duration)
        return EditResult(output_path=output_path, duration_sec=duration)

    def generate_thumbnail(self, video_path: str, title: str, job_id: str) -> str:
        """Extract a frame from the video and overlay title text."""
        clip = VideoFileClip(video_path)
        frame_time = min(1.0, clip.duration / 2)

        thumbnail_path = f"{self.output_dir}/{job_id}_thumb.png"
        clip.save_frame(thumbnail_path, t=frame_time)
        clip.close()

        _overlay_text_on_image(thumbnail_path, title)
        logger.info("Generated thumbnail: %s", thumbnail_path)
        return thumbnail_path


def _resize_to_shorts(clip: VideoFileClip) -> VideoFileClip:
    """Resize/crop a clip to 9:16 vertical format."""
    w, h = clip.size
    target_ratio = SHORTS_WIDTH / SHORTS_HEIGHT  # 0.5625

    current_ratio = w / h
    if current_ratio > target_ratio:
        new_w = int(h * target_ratio)
        x_center = w // 2
        clip = clip.cropped(
            x1=x_center - new_w // 2,
            x2=x_center + new_w // 2,
        )
    elif current_ratio < target_ratio:
        new_h = int(w / target_ratio)
        y_center = h // 2
        clip = clip.cropped(
            y1=y_center - new_h // 2,
            y2=y_center + new_h // 2,
        )

    return clip.resized((SHORTS_WIDTH, SHORTS_HEIGHT))


def _overlay_text_on_image(image_path: str, text: str) -> None:
    """Add title text overlay to a thumbnail image."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(image_path)
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 60)
    except OSError:
        font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = (img.width - text_w) // 2
    y = img.height - text_h - 100

    draw.text((x + 2, y + 2), text, fill="black", font=font)
    draw.text((x, y), text, fill="white", font=font)

    img.save(image_path)
