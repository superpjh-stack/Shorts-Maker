"""Unit tests for AI processor module (Claude API - fully mocked)."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# VideoSummarizer
# ---------------------------------------------------------------------------


class TestVideoSummarizer:
    def test_summarize_returns_string(self, mock_anthropic_client, sample_transcript):
        with patch("shorts_maker.ai_processor.summarizer.anthropic.Anthropic", return_value=mock_anthropic_client):
            from shorts_maker.ai_processor.summarizer import VideoSummarizer

            summarizer = VideoSummarizer(api_key="test_key")
            summarizer.client = mock_anthropic_client

            result = summarizer.summarize(sample_transcript)
            assert isinstance(result, str)
            assert len(result) > 0

    def test_empty_transcript_returns_fallback(self, mock_anthropic_client, empty_transcript):
        with patch("shorts_maker.ai_processor.summarizer.anthropic.Anthropic", return_value=mock_anthropic_client):
            from shorts_maker.ai_processor.summarizer import VideoSummarizer

            summarizer = VideoSummarizer(api_key="test_key")
            summarizer.client = mock_anthropic_client

            result = summarizer.summarize(empty_transcript)
            assert result == "(No transcript available)"
            # API should NOT be called for empty transcript
            mock_anthropic_client.messages.create.assert_not_called()

    def test_summarize_calls_api_with_transcript_content(
        self, mock_anthropic_client, sample_transcript
    ):
        from shorts_maker.ai_processor.summarizer import VideoSummarizer

        summarizer = VideoSummarizer(api_key="test_key")
        summarizer.client = mock_anthropic_client

        summarizer.summarize(sample_transcript)

        call_args = mock_anthropic_client.messages.create.call_args
        messages = call_args[1]["messages"]
        assert any(sample_transcript.full_text in msg["content"] for msg in messages)

    def test_summarize_batch_processes_all_transcripts(
        self, mock_anthropic_client, sample_transcript, empty_transcript
    ):
        from shorts_maker.ai_processor.summarizer import VideoSummarizer

        summarizer = VideoSummarizer(api_key="test_key")
        summarizer.client = mock_anthropic_client

        transcripts = [sample_transcript] * 5 + [empty_transcript] * 5
        results = summarizer.summarize_batch(transcripts)

        assert len(results) == 10
        # empty transcripts should not call API
        assert mock_anthropic_client.messages.create.call_count == 5

    def test_summarize_uses_correct_model(self, mock_anthropic_client, sample_transcript):
        from shorts_maker.ai_processor.summarizer import VideoSummarizer

        summarizer = VideoSummarizer(api_key="test_key")
        summarizer.client = mock_anthropic_client

        summarizer.summarize(sample_transcript)

        call_kwargs = mock_anthropic_client.messages.create.call_args[1]
        assert call_kwargs["model"] == "claude-sonnet-4-6"


# ---------------------------------------------------------------------------
# ScriptWriter
# ---------------------------------------------------------------------------


class TestScriptWriter:
    def _make_script_response(self, data: dict) -> MagicMock:
        msg = MagicMock()
        msg.content = [MagicMock(text=json.dumps(data))]
        return msg

    def test_generate_script_returns_shorts_script(self, mock_anthropic_script_client):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter, ShortsScript

        writer = ScriptWriter(api_key="test_key")
        writer.client = mock_anthropic_script_client

        summaries = [f"Summary {i}" for i in range(10)]
        result = writer.generate_script(summaries, "AI 트렌드")

        assert isinstance(result, ShortsScript)
        assert len(result.narration) > 0
        assert isinstance(result.timeline, list)

    def test_generate_script_includes_keyword_in_prompt(self, mock_anthropic_script_client):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter

        writer = ScriptWriter(api_key="test_key")
        writer.client = mock_anthropic_script_client

        writer.generate_script(["Summary A", "Summary B"], "고양이 재미있는 순간")

        call_args = mock_anthropic_script_client.messages.create.call_args
        messages = call_args[1]["messages"]
        prompt_text = messages[0]["content"]
        assert "고양이 재미있는 순간" in prompt_text

    def test_generate_script_raises_on_malformed_json(self, claude_malformed_response):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter

        bad_client = MagicMock()
        bad_client.messages.create.return_value = MagicMock(
            content=[MagicMock(text=claude_malformed_response["content"][0]["text"])]
        )

        writer = ScriptWriter(api_key="test_key")
        writer.client = bad_client

        with pytest.raises((json.JSONDecodeError, KeyError)):
            writer.generate_script(["Summary A"], "test keyword")

    def test_generate_script_timeline_entries_have_required_fields(
        self, mock_anthropic_script_client
    ):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter, TimelineEntry

        writer = ScriptWriter(api_key="test_key")
        writer.client = mock_anthropic_script_client

        result = writer.generate_script(["S1", "S2"], "test")

        for entry in result.timeline:
            assert isinstance(entry, TimelineEntry)
            assert isinstance(entry.order, int)
            assert isinstance(entry.source_video_index, int)
            assert entry.clip_start_sec >= 0
            assert entry.clip_end_sec > entry.clip_start_sec

    def test_generate_script_tags_are_list(self, mock_anthropic_script_client):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter

        writer = ScriptWriter(api_key="test_key")
        writer.client = mock_anthropic_script_client

        result = writer.generate_script(["S1"], "test")
        assert isinstance(result.tags, list)


# ---------------------------------------------------------------------------
# Prompt construction (pure function behavior)
# ---------------------------------------------------------------------------


class TestPromptConstruction:
    def test_summaries_are_numbered_in_prompt(self, mock_anthropic_script_client):
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter

        writer = ScriptWriter(api_key="test_key")
        writer.client = mock_anthropic_script_client

        summaries = ["Alpha summary", "Beta summary", "Gamma summary"]
        writer.generate_script(summaries, "test")

        call_args = mock_anthropic_script_client.messages.create.call_args
        prompt = call_args[1]["messages"][0]["content"]

        assert "[Video 0] Alpha summary" in prompt
        assert "[Video 1] Beta summary" in prompt
        assert "[Video 2] Gamma summary" in prompt
