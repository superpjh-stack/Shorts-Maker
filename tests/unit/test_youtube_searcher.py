"""Unit tests for YouTube search module.

All YouTube API calls are mocked - no quota consumption.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# _parse_duration (pure function)
# ---------------------------------------------------------------------------


class TestParseDuration:
    def test_seconds_only(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("PT58S") == 58

    def test_minutes_and_seconds(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("PT1M30S") == 90

    def test_hours_minutes_seconds(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("PT1H2M3S") == 3723

    def test_minutes_only(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("PT2M") == 120

    def test_zero_duration(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("PT0S") == 0

    def test_invalid_string(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("invalid") == 0

    def test_empty_string(self):
        from shorts_maker.youtube_searcher.client import _parse_duration

        assert _parse_duration("") == 0


# ---------------------------------------------------------------------------
# VideoMetadata schema
# ---------------------------------------------------------------------------


class TestVideoMetadata:
    def test_valid_metadata(self):
        from shorts_maker.youtube_searcher.schemas import VideoMetadata

        vm = VideoMetadata(
            video_id="abc123",
            title="Test #Shorts",
            channel_name="Test Channel",
            url="https://www.youtube.com/shorts/abc123",
            view_count=1000,
            like_count=100,
            duration_sec=58,
        )
        assert vm.video_id == "abc123"
        assert vm.view_count == 1000

    def test_default_counts_are_zero(self):
        from shorts_maker.youtube_searcher.schemas import VideoMetadata

        vm = VideoMetadata(
            video_id="xyz",
            title="T",
            channel_name="C",
            url="https://www.youtube.com/shorts/xyz",
        )
        assert vm.view_count == 0
        assert vm.like_count == 0
        assert vm.duration_sec == 0

    def test_published_at_optional(self):
        from shorts_maker.youtube_searcher.schemas import VideoMetadata

        vm = VideoMetadata(
            video_id="xyz",
            title="T",
            channel_name="C",
            url="https://www.youtube.com/shorts/xyz",
        )
        assert vm.published_at is None


# ---------------------------------------------------------------------------
# YouTubeSearcher.get_video_details (mocked)
# ---------------------------------------------------------------------------


class TestYouTubeSearcherGetVideoDetails:
    def test_parses_video_details_response(self, mock_youtube_searcher, youtube_video_details_response):
        """get_video_details should parse API response into VideoMetadata list."""
        mock_youtube_searcher.service.videos.return_value.list.return_value.execute.return_value = (
            youtube_video_details_response
        )
        results = mock_youtube_searcher.get_video_details(["vid_001", "vid_002"])

        assert len(results) == 2
        assert results[0].video_id == "vid_001"
        assert results[0].view_count == 125000
        assert results[0].like_count == 8500
        assert results[0].duration_sec == 58  # PT58S
        assert results[0].url == "https://www.youtube.com/shorts/vid_001"

    def test_empty_response_returns_empty_list(self, mock_youtube_searcher):
        mock_youtube_searcher.service.videos.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#videoListResponse",
            "items": [],
        }
        results = mock_youtube_searcher.get_video_details([])
        assert results == []

    def test_missing_statistics_defaults_to_zero(self, mock_youtube_searcher):
        mock_youtube_searcher.service.videos.return_value.list.return_value.execute.return_value = {
            "kind": "youtube#videoListResponse",
            "items": [
                {
                    "id": "vid_no_stats",
                    "snippet": {"title": "No Stats Video", "channelTitle": "Channel"},
                    "contentDetails": {"duration": "PT30S"},
                    # statistics key missing
                }
            ],
        }
        results = mock_youtube_searcher.get_video_details(["vid_no_stats"])
        assert len(results) == 1
        assert results[0].view_count == 0
        assert results[0].like_count == 0


# ---------------------------------------------------------------------------
# YouTubeSearcher.search_shorts (mocked)
# ---------------------------------------------------------------------------


class TestYouTubeSearcherSearchShorts:
    def test_returns_10_results_for_normal_response(
        self, mock_youtube_searcher, youtube_video_details_response
    ):
        """search_shorts should return list of VideoMetadata from details call."""
        # Override the details response with 10 items for the full flow
        ten_items = youtube_video_details_response["items"] * 5  # pad to 10
        ten_response = {**youtube_video_details_response, "items": ten_items[:10]}
        mock_youtube_searcher.service.videos.return_value.list.return_value.execute.return_value = (
            ten_response
        )
        results = mock_youtube_searcher.search_shorts("AI news 2026")
        assert len(results) == 10

    def test_appends_shorts_hashtag_to_query(self, mock_youtube_searcher, youtube_video_details_response):
        """search_shorts should append ' #shorts' to the keyword."""
        mock_youtube_searcher.search_shorts("고양이")

        call_kwargs = mock_youtube_searcher.service.search.return_value.list.call_args[1]
        assert "#shorts" in call_kwargs["q"]
        assert "고양이" in call_kwargs["q"]

    def test_empty_search_result_returns_empty_list(
        self, mock_youtube_searcher, youtube_search_empty_response
    ):
        mock_youtube_searcher.service.search.return_value.list.return_value.execute.return_value = (
            youtube_search_empty_response
        )
        results = mock_youtube_searcher.search_shorts("no results keyword")
        assert results == []

    def test_quota_exceeded_403_raises(self, mock_youtube_searcher, youtube_search_error_403):
        from googleapiclient.errors import HttpError

        mock_resp = MagicMock()
        mock_resp.status = 403
        mock_youtube_searcher.service.search.return_value.list.return_value.execute.side_effect = (
            HttpError(resp=mock_resp, content=b"quotaExceeded")
        )
        with pytest.raises(HttpError):
            mock_youtube_searcher.search_shorts("quota test")

    def test_search_uses_view_count_order(self, mock_youtube_searcher, youtube_video_details_response):
        mock_youtube_searcher.search_shorts("trending")
        call_kwargs = mock_youtube_searcher.service.search.return_value.list.call_args[1]
        assert call_kwargs.get("order") == "viewCount"

    def test_search_filters_short_duration(self, mock_youtube_searcher):
        mock_youtube_searcher.search_shorts("test")
        call_kwargs = mock_youtube_searcher.service.search.return_value.list.call_args[1]
        assert call_kwargs.get("videoDuration") == "short"
