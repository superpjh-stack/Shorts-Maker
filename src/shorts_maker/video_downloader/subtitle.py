"""Whisper-based subtitle/transcript extraction."""

import logging
from dataclasses import dataclass, field

import whisper

from shorts_maker.config import settings

logger = logging.getLogger(__name__)

# Module-level Whisper model singleton.
# Loading Whisper takes 2-5 seconds; caching it here avoids reloading on
# every SubtitleExtractor instance (especially in Prefect parallel tasks).
_whisper_models: dict[str, whisper.Whisper] = {}


def _get_whisper_model(model_size: str) -> whisper.Whisper:
    """Return a cached Whisper model, loading it once on first call."""
    if model_size not in _whisper_models:
        logger.info("Loading Whisper model (singleton): %s", model_size)
        _whisper_models[model_size] = whisper.load_model(model_size)
    return _whisper_models[model_size]


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass
class Transcript:
    video_id: str
    language: str
    full_text: str
    segments: list[TranscriptSegment] = field(default_factory=list)


class SubtitleExtractor:
    """Extract transcripts from video files using OpenAI Whisper."""

    def __init__(self, model_size: str | None = None):
        self.model_size = model_size or settings.whisper_model_size
        self._model = None

    @property
    def model(self) -> whisper.Whisper:
        if self._model is None:
            self._model = _get_whisper_model(self.model_size)
        return self._model

    def extract(self, video_path: str, video_id: str = "") -> Transcript:
        """Transcribe audio from a video file."""
        logger.info("Transcribing: %s", video_path)
        result = self.model.transcribe(video_path, verbose=False)

        segments = [
            TranscriptSegment(
                start=seg["start"],
                end=seg["end"],
                text=seg["text"].strip(),
            )
            for seg in result.get("segments", [])
        ]

        return Transcript(
            video_id=video_id,
            language=result.get("language", "unknown"),
            full_text=result.get("text", "").strip(),
            segments=segments,
        )
