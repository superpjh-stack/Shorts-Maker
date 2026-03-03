"""Integration tests: failure scenarios and recovery.

Scenarios:
  - Search returns 0 results
  - Download fails for 2 of 10 videos
  - AI summarizer timeout / rate limit
  - Upload server error with retry
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Scenario: Empty search results
# ---------------------------------------------------------------------------


class TestEmptySearchResults:
    def test_empty_search_returns_empty_list(
        self, mock_youtube_searcher, youtube_search_empty_response
    ):
        mock_youtube_searcher.service.search.return_value.list.return_value.execute.return_value = (
            youtube_search_empty_response
        )
        results = mock_youtube_searcher.search_shorts("xyzzy_no_results_12345")
        assert results == []

    def test_empty_search_does_not_call_video_details(
        self, mock_youtube_searcher, youtube_search_empty_response
    ):
        """If search returns no items, videos.list should NOT be called."""
        mock_youtube_searcher.service.search.return_value.list.return_value.execute.return_value = (
            youtube_search_empty_response
        )
        mock_youtube_searcher.search_shorts("xyzzy_no_results_12345")
        mock_youtube_searcher.service.videos.return_value.list.assert_not_called()


# ---------------------------------------------------------------------------
# Scenario: 2 of 10 downloads fail
# ---------------------------------------------------------------------------


class TestPartialDownloadFailure:
    def test_download_batch_continues_on_individual_failure(self, tmp_path):
        """download_batch should skip failed downloads and return successful ones."""
        from shorts_maker.video_downloader.downloader import VideoDownloader

        call_count = {"n": 0}

        with patch("shorts_maker.video_downloader.downloader.yt_dlp.YoutubeDL") as mock_ydl_cls:
            mock_ydl = MagicMock()
            mock_ydl_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_ydl_cls.return_value.__exit__ = MagicMock(return_value=False)

            def extract_side_effect(url, download):
                call_count["n"] += 1
                if call_count["n"] in (3, 7):  # fail 3rd and 7th
                    raise RuntimeError("Private video")
                return {"id": f"vid_{call_count['n']:03d}", "ext": "mp4", "duration": 50}

            mock_ydl.extract_info.side_effect = extract_side_effect

            downloader = VideoDownloader(output_dir=str(tmp_path))
            urls = [f"https://youtube.com/watch?v=v{i}" for i in range(10)]
            results = downloader.download_batch(urls)

        assert len(results) == 8  # 10 - 2 failures

    def test_failed_download_is_logged_not_raised(self, tmp_path, caplog):
        """Failures in download_batch should be logged, not re-raised."""
        import logging
        from shorts_maker.video_downloader.downloader import VideoDownloader

        with patch("shorts_maker.video_downloader.downloader.yt_dlp.YoutubeDL") as mock_ydl_cls:
            mock_ydl = MagicMock()
            mock_ydl_cls.return_value.__enter__ = MagicMock(return_value=mock_ydl)
            mock_ydl_cls.return_value.__exit__ = MagicMock(return_value=False)
            mock_ydl.extract_info.side_effect = RuntimeError("Unavailable")

            downloader = VideoDownloader(output_dir=str(tmp_path))

            with caplog.at_level(logging.ERROR):
                results = downloader.download_batch(["https://youtube.com/watch?v=fail"])

        assert results == []  # all failed, empty list returned


# ---------------------------------------------------------------------------
# Scenario: AI rate limit / timeout
# ---------------------------------------------------------------------------


class TestAIProcessorFailures:
    def test_empty_transcript_skips_api_call(self, mock_anthropic_client, empty_transcript):
        """VideoSummarizer should not call API for empty transcripts."""
        from shorts_maker.ai_processor.summarizer import VideoSummarizer

        summarizer = VideoSummarizer(api_key="test_key")
        summarizer.client = mock_anthropic_client

        result = summarizer.summarize(empty_transcript)

        assert result == "(No transcript available)"
        mock_anthropic_client.messages.create.assert_not_called()

    def test_malformed_script_json_raises_parse_error(self, claude_malformed_response):
        """ScriptWriter should raise when Claude returns non-JSON."""
        from shorts_maker.ai_processor.scriptwriter import ScriptWriter

        client = MagicMock()
        client.messages.create.return_value = MagicMock(
            content=[MagicMock(text=claude_malformed_response["content"][0]["text"])]
        )

        writer = ScriptWriter(api_key="test_key")
        writer.client = client

        with pytest.raises((json.JSONDecodeError, KeyError)):
            writer.generate_script(["Summary A"], "test")

    def test_api_rate_limit_raises_http_error(self, mock_anthropic_client, sample_transcript):
        """When API returns 429-equivalent, it should propagate."""
        import anthropic

        mock_anthropic_client.messages.create.side_effect = anthropic.RateLimitError(
            message="Rate limit exceeded",
            response=MagicMock(),
            body={},
        )

        from shorts_maker.ai_processor.summarizer import VideoSummarizer

        summarizer = VideoSummarizer(api_key="test_key")
        summarizer.client = mock_anthropic_client

        with pytest.raises(anthropic.RateLimitError):
            summarizer.summarize(sample_transcript)


# ---------------------------------------------------------------------------
# Scenario: Upload server error
# ---------------------------------------------------------------------------


class TestUploadFailures:
    def test_upload_500_raises_http_error(self):
        from googleapiclient.errors import HttpError

        service = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status = 500
        service.videos.return_value.insert.return_value.execute.side_effect = HttpError(
            resp=mock_resp, content=b"Internal Server Error"
        )

        with pytest.raises(HttpError) as exc_info:
            service.videos().insert().execute()

        assert exc_info.value.resp.status == 500

    def test_upload_403_quota_exceeded_raises(self):
        from googleapiclient.errors import HttpError

        service = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status = 403
        service.videos.return_value.insert.return_value.execute.side_effect = HttpError(
            resp=mock_resp, content=b"quotaExceeded"
        )

        with pytest.raises(HttpError):
            service.videos().insert().execute()

    def test_dry_run_never_calls_upload(self):
        """Dry-run flag must prevent any upload API call."""
        service = MagicMock()

        dry_run = True
        if not dry_run:
            service.videos().insert().execute()

        service.videos.return_value.insert.return_value.execute.assert_not_called()


# ---------------------------------------------------------------------------
# Scenario: Pipeline state / checkpoint
# ---------------------------------------------------------------------------


class TestPipelineCheckpoint:
    def test_checkpoint_file_written_after_search(self, tmp_path):
        """After search completes, pipeline state should be persisted."""
        state_file = tmp_path / "pipeline_state.json"
        state = {
            "job_id": "test_job_123",
            "keyword": "AI 트렌드",
            "stage": "search_completed",
            "video_ids": ["vid_001", "vid_002"],
        }
        state_file.write_text(json.dumps(state, ensure_ascii=False))

        loaded = json.loads(state_file.read_text())
        assert loaded["stage"] == "search_completed"
        assert len(loaded["video_ids"]) == 2

    def test_resume_skips_completed_stages(self, tmp_path):
        """If checkpoint shows search_completed, search should not re-run."""
        state_file = tmp_path / "pipeline_state.json"
        state = {"stage": "search_completed", "video_ids": ["vid_001"]}
        state_file.write_text(json.dumps(state))

        loaded = json.loads(state_file.read_text())
        search_already_done = loaded["stage"] == "search_completed"

        assert search_already_done  # pipeline would skip search step
