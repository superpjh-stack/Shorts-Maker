"""Generate a unified Shorts script from multiple video summaries."""

import json
import logging
from dataclasses import dataclass, field

import anthropic

from shorts_maker.config import settings

logger = logging.getLogger(__name__)

SCRIPT_PROMPT = """You are a YouTube Shorts scriptwriter. Given summaries of {count} trending videos about "{keyword}", create ONE entertaining 60-second Shorts script that combines the best highlights.

Video summaries:
{summaries}

Respond in this exact JSON format (no markdown fences):
{{
  "narration": "The full narration script for the 60-second video",
  "timeline": [
    {{"order": 1, "source_video_index": 0, "clip_start_sec": 0, "clip_end_sec": 5, "narration_segment": "Opening hook text"}},
    {{"order": 2, "source_video_index": 2, "clip_start_sec": 3, "clip_end_sec": 10, "narration_segment": "Next part"}}
  ],
  "title": "Catchy YouTube Shorts title (under 100 chars)",
  "description": "SEO-optimized description with relevant keywords",
  "tags": ["tag1", "tag2", "tag3"]
}}

Rules:
- Total video must be under 60 seconds
- Use clips from at least 5 different source videos
- Each clip should be 3-8 seconds long
- Start with a strong hook in the first 3 seconds
- End with a call to action"""


@dataclass
class TimelineEntry:
    order: int
    source_video_index: int
    clip_start_sec: float
    clip_end_sec: float
    narration_segment: str


@dataclass
class ShortsScript:
    narration: str
    timeline: list[TimelineEntry]
    title: str
    description: str
    tags: list[str] = field(default_factory=list)


class ScriptWriter:
    """Generate a Shorts script from multiple video summaries."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or settings.anthropic_api_key)
        self.model = "claude-sonnet-4-6"

    def generate_script(self, summaries: list[str], keyword: str) -> ShortsScript:
        """Create a unified Shorts script from multiple summaries."""
        numbered = "\n".join(
            f"[Video {i}] {summary}" for i, summary in enumerate(summaries)
        )

        message = self.client.messages.create(
            model=self.model,
            max_tokens=1500,
            messages=[
                {
                    "role": "user",
                    "content": SCRIPT_PROMPT.format(
                        count=len(summaries),
                        keyword=keyword,
                        summaries=numbered,
                    ),
                }
            ],
        )

        raw = message.content[0].text.strip()
        return self._parse_script_response(raw)

    def generate_script_streaming(self, summaries: list[str], keyword: str) -> ShortsScript:
        """Create a Shorts script using streaming response for faster TTFB.

        Uses the Anthropic streaming API to reduce perceived latency.
        Collects the full response then parses JSON.
        """
        numbered = "\n".join(
            f"[Video {i}] {summary}" for i, summary in enumerate(summaries)
        )

        chunks: list[str] = []
        with self.client.messages.stream(
            model=self.model,
            max_tokens=1500,
            messages=[
                {
                    "role": "user",
                    "content": SCRIPT_PROMPT.format(
                        count=len(summaries),
                        keyword=keyword,
                        summaries=numbered,
                    ),
                }
            ],
        ) as stream:
            for text in stream.text_stream:
                chunks.append(text)

        raw = "".join(chunks).strip()
        return self._parse_script_response(raw, streaming=True)

    def _parse_script_response(self, raw: str, *, streaming: bool = False) -> ShortsScript:
        """Parse Claude JSON response into ShortsScript with fallback error handling."""
        label = "streaming" if streaming else "sync"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.error(
                "Script JSON parse failed (%s): %s\nRaw response (first 500 chars): %s",
                label, exc, raw[:500],
            )
            raise ScriptGenerationError(
                f"Claude returned invalid JSON for script generation: {exc}"
            ) from exc

        try:
            timeline = [
                TimelineEntry(
                    order=entry["order"],
                    source_video_index=entry["source_video_index"],
                    clip_start_sec=entry["clip_start_sec"],
                    clip_end_sec=entry["clip_end_sec"],
                    narration_segment=entry.get("narration_segment", ""),
                )
                for entry in data["timeline"]
            ]

            script = ShortsScript(
                narration=data["narration"],
                timeline=timeline,
                title=data["title"],
                description=data["description"],
                tags=data.get("tags", []),
            )
        except (KeyError, TypeError) as exc:
            logger.error(
                "Script structure invalid (%s): %s\nParsed data keys: %s",
                label, exc, list(data.keys()) if isinstance(data, dict) else type(data),
            )
            raise ScriptGenerationError(
                f"Claude response missing required fields for script: {exc}"
            ) from exc

        logger.info("Generated script (%s): %s", label, script.title)
        return script


class ScriptGenerationError(Exception):
    """Raised when Claude's response cannot be parsed into a valid ShortsScript."""
