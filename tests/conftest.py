"""
Shared pytest fixtures for shorts-maker test suite.

All external APIs (YouTube, Claude, yt-dlp) are mocked by default.
Set TEST_API_MODE=real to use actual APIs (only in staging).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

FIXTURES_DIR = Path(__file__).parent / "fixtures"
YOUTUBE_FIXTURES = FIXTURES_DIR / "youtube"
CLAUDE_FIXTURES = FIXTURES_DIR / "claude"
SUBTITLE_FIXTURES = FIXTURES_DIR / "subtitles"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_fixture(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def api_mode() -> str:
    """Return 'mock' (default) or 'real' for staging runs."""
    return os.getenv("TEST_API_MODE", "mock")


@pytest.fixture(autouse=True)
def _patch_settings(monkeypatch):
    """Override settings to use safe test values (no real API keys)."""
    monkeypatch.setenv("YOUTUBE_API_KEY", "test_youtube_key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test_anthropic_key")
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    monkeypatch.setenv("DOWNLOAD_DIR", "/tmp/test_downloads")
    monkeypatch.setenv("OUTPUT_DIR", "/tmp/test_outputs")


# ---------------------------------------------------------------------------
# YouTube API fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def youtube_search_10_response() -> dict:
    return load_fixture(YOUTUBE_FIXTURES / "search_response_10_shorts.json")


@pytest.fixture
def youtube_search_5_response() -> dict:
    return load_fixture(YOUTUBE_FIXTURES / "search_response_5_shorts.json")


@pytest.fixture
def youtube_search_empty_response() -> dict:
    return load_fixture(YOUTUBE_FIXTURES / "search_response_empty.json")


@pytest.fixture
def youtube_search_error_403() -> dict:
    return load_fixture(YOUTUBE_FIXTURES / "search_error_403.json")


@pytest.fixture
def youtube_video_details_response() -> dict:
    return load_fixture(YOUTUBE_FIXTURES / "video_details_response.json")


@pytest.fixture
def mock_youtube_service(youtube_search_10_response, youtube_video_details_response):
    """Mock Google API client for YouTube (search + video details)."""
    service = MagicMock()

    # search().list().execute()
    search_execute = MagicMock(return_value=youtube_search_10_response)
    service.search.return_value.list.return_value.execute = search_execute

    # videos().list().execute()
    videos_execute = MagicMock(return_value=youtube_video_details_response)
    service.videos.return_value.list.return_value.execute = videos_execute

    return service


@pytest.fixture
def mock_youtube_searcher(mock_youtube_service):
    """YouTubeSearcher with mocked Google API service."""
    with patch("shorts_maker.youtube_searcher.client.build", return_value=mock_youtube_service):
        from shorts_maker.youtube_searcher.client import YouTubeSearcher

        searcher = YouTubeSearcher(api_key="test_key")
        searcher.service = mock_youtube_service
        yield searcher


# ---------------------------------------------------------------------------
# Claude API fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def claude_summary_response() -> dict:
    return load_fixture(CLAUDE_FIXTURES / "summary_response_valid.json")


@pytest.fixture
def claude_malformed_response() -> dict:
    return load_fixture(CLAUDE_FIXTURES / "summary_response_malformed.json")


@pytest.fixture
def claude_script_response() -> dict:
    return load_fixture(CLAUDE_FIXTURES / "integrated_script_valid.json")


def _build_mock_message(fixture: dict) -> MagicMock:
    """Convert a fixture dict to a mock anthropic Message object."""
    msg = MagicMock()
    msg.content = [MagicMock(text=fixture["content"][0]["text"])]
    msg.model = fixture.get("model", "claude-sonnet-4-6")
    msg.stop_reason = fixture.get("stop_reason", "end_turn")
    return msg


@pytest.fixture
def mock_anthropic_client(claude_summary_response):
    """Anthropic client mock that returns valid summary responses."""
    client = MagicMock()
    client.messages.create.return_value = _build_mock_message(claude_summary_response)
    return client


@pytest.fixture
def mock_anthropic_script_client(claude_script_response):
    """Anthropic client mock that returns valid script responses."""
    client = MagicMock()
    client.messages.create.return_value = _build_mock_message(claude_script_response)
    return client


# ---------------------------------------------------------------------------
# Transcript fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_transcript():
    """A populated Transcript object for unit tests."""
    from shorts_maker.video_downloader.subtitle import Transcript, TranscriptSegment

    return Transcript(
        video_id="vid_001",
        language="ko",
        full_text=(
            "2026년 AI 트렌드의 핵심을 정리해드립니다. "
            "멀티모달 AI가 드디어 일상에 들어왔습니다."
        ),
        segments=[
            TranscriptSegment(start=0.0, end=3.5, text="2026년 AI 트렌드의 핵심을 정리해드립니다."),
            TranscriptSegment(start=3.5, end=7.0, text="멀티모달 AI가 드디어 일상에 들어왔습니다."),
        ],
    )


@pytest.fixture
def empty_transcript():
    """An empty Transcript (no audio / silent video)."""
    from shorts_maker.video_downloader.subtitle import Transcript

    return Transcript(video_id="vid_silent", language="unknown", full_text="", segments=[])


# ---------------------------------------------------------------------------
# DownloadResult fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_download_results(tmp_path):
    """Ten fake DownloadResult objects pointing to temp files."""
    from shorts_maker.video_downloader.downloader import DownloadResult

    results = []
    for i in range(10):
        vid = f"vid_{i:03d}"
        p = tmp_path / f"{vid}.mp4"
        p.write_bytes(b"\x00" * 1024)  # dummy content
        results.append(DownloadResult(video_id=vid, file_path=str(p), duration_sec=55.0))
    return results


# ---------------------------------------------------------------------------
# ShortsScript fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_shorts_script():
    """A populated ShortsScript for editor/uploader tests."""
    from shorts_maker.ai_processor.scriptwriter import ShortsScript, TimelineEntry

    return ShortsScript(
        narration="2026년 AI 트렌드 10가지를 60초 안에 정리합니다!",
        timeline=[
            TimelineEntry(
                order=i + 1,
                source_video_index=i,
                clip_start_sec=0.0,
                clip_end_sec=6.0,
                narration_segment=f"섹션 {i + 1} 내레이션",
            )
            for i in range(10)
        ],
        title="2026 AI 트렌드 10가지 총정리 #Shorts",
        description="2026년 가장 핫한 AI 트렌드를 60초 안에 정리했습니다.",
        tags=["AI", "인공지능", "트렌드", "Shorts"],
    )
