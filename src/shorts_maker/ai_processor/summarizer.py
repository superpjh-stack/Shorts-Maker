"""Claude API-based video transcript summarizer."""

import json
import logging

import anthropic

from shorts_maker.config import settings
from shorts_maker.video_downloader.subtitle import Transcript

logger = logging.getLogger(__name__)

SUMMARIZE_PROMPT = """You are a YouTube Shorts content analyst.
Given the transcript of a short video, return ONLY a JSON object with:
- "summary": concise summary in 2-3 sentences focusing on key message and hook
- "keywords": array of 3-6 key topic tags (single words or short phrases)

Transcript:
{transcript}

Respond with ONLY valid JSON, no extra text or formatting."""


class SummaryResult:
    """Result of a video summarization."""

    def __init__(self, summary: str, keywords: list[str]):
        self.summary = summary
        self.keywords = keywords


class VideoSummarizer:
    """Summarize video transcripts using Claude API."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key or settings.anthropic_api_key)
        self.model = "claude-sonnet-4-6"

    def summarize(self, transcript: Transcript) -> SummaryResult:
        """Summarize a single transcript. Returns SummaryResult with summary and keywords."""
        if not transcript.full_text.strip():
            return SummaryResult(summary="(No transcript available)", keywords=[])

        message = self.client.messages.create(
            model=self.model,
            max_tokens=400,
            messages=[
                {
                    "role": "user",
                    "content": SUMMARIZE_PROMPT.format(transcript=transcript.full_text),
                }
            ],
        )
        raw = message.content[0].text.strip()

        try:
            parsed = json.loads(raw)
            summary = str(parsed.get("summary", raw))
            keywords = [str(k) for k in parsed.get("keywords", [])]
        except (json.JSONDecodeError, AttributeError):
            # Fallback: treat the whole response as plain summary text
            summary = raw
            keywords = []

        logger.info(
            "Summarized video %s: %s... keywords=%s",
            transcript.video_id, summary[:80], keywords,
        )
        return SummaryResult(summary=summary, keywords=keywords)

    def summarize_batch(self, transcripts: list[Transcript]) -> list[SummaryResult]:
        """Summarize multiple transcripts."""
        return [self.summarize(t) for t in transcripts]
