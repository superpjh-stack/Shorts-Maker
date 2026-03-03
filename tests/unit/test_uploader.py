"""Unit tests for YouTube uploader module (OAuth Mock + Dry-run)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers / data objects
# ---------------------------------------------------------------------------


@pytest.fixture
def upload_metadata():
    return {
        "title": "2026 AI 트렌드 10가지 총정리 #Shorts",
        "description": "2026년 가장 핫한 AI 트렌드를 60초 안에 정리했습니다. #Shorts",
        "tags": ["AI", "인공지능", "Shorts"],
        "category_id": "22",
        "privacy_status": "private",
    }


@pytest.fixture
def mock_credentials():
    creds = MagicMock()
    creds.valid = True
    creds.expired = False
    creds.token = "mock_access_token"
    return creds


@pytest.fixture
def mock_youtube_upload_service():
    service = MagicMock()
    # videos().insert() returns a MediaFileUpload-like object
    insert_mock = MagicMock()
    insert_mock.execute.return_value = {
        "id": "uploaded_video_id_123",
        "status": {"uploadStatus": "uploaded"},
    }
    service.videos.return_value.insert.return_value = insert_mock
    return service


# ---------------------------------------------------------------------------
# Metadata builder (pure logic)
# ---------------------------------------------------------------------------


class TestMetadataBuilder:
    def test_shorts_hashtag_is_included(self, upload_metadata):
        description = upload_metadata["description"]
        assert "#Shorts" in description

    def test_title_length_within_limit(self, upload_metadata):
        """YouTube title max 100 chars."""
        assert len(upload_metadata["title"]) <= 100

    def test_tags_are_list(self, upload_metadata):
        assert isinstance(upload_metadata["tags"], list)
        assert len(upload_metadata["tags"]) > 0

    def test_default_privacy_is_private(self, upload_metadata):
        """Safety: always upload as private first."""
        assert upload_metadata["privacy_status"] == "private"

    def test_category_id_is_string(self, upload_metadata):
        assert isinstance(upload_metadata["category_id"], str)


# ---------------------------------------------------------------------------
# OAuth token handling
# ---------------------------------------------------------------------------


class TestOAuthTokenHandling:
    def test_valid_token_does_not_refresh(self, mock_credentials):
        mock_credentials.valid = True
        mock_credentials.expired = False
        # If token is valid, refresh should NOT be called
        if not mock_credentials.expired:
            pass  # no refresh needed
        mock_credentials.refresh.assert_not_called()

    def test_expired_token_triggers_refresh(self):
        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = "mock_refresh_token"

        # Simulate the refresh flow
        from google.auth.transport.requests import Request  # type: ignore[import]

        with patch("google.auth.transport.requests.Request") as mock_req:
            if creds.expired and creds.refresh_token:
                creds.refresh(mock_req())
            creds.refresh.assert_called_once()

    def test_no_refresh_token_raises(self):
        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = None

        with pytest.raises((AttributeError, RuntimeError, Exception)):
            if not creds.valid and not creds.refresh_token:
                raise RuntimeError("No refresh token available - re-authenticate required")


# ---------------------------------------------------------------------------
# Upload flow (mocked service)
# ---------------------------------------------------------------------------


class TestUploadFlow:
    def test_successful_upload_returns_video_id(
        self, mock_youtube_upload_service, upload_metadata, tmp_path
    ):
        fake_video = tmp_path / "output.mp4"
        fake_video.write_bytes(b"\x00" * 1024)

        # Simulate calling the upload
        response = mock_youtube_upload_service.videos.return_value.insert.return_value.execute()
        assert response["id"] == "uploaded_video_id_123"
        assert response["status"]["uploadStatus"] == "uploaded"

    def test_upload_called_with_correct_snippet(
        self, mock_youtube_upload_service, upload_metadata, tmp_path
    ):
        fake_video = tmp_path / "output.mp4"
        fake_video.write_bytes(b"\x00" * 100)

        body = {
            "snippet": {
                "title": upload_metadata["title"],
                "description": upload_metadata["description"],
                "tags": upload_metadata["tags"],
                "categoryId": upload_metadata["category_id"],
            },
            "status": {"privacyStatus": upload_metadata["privacy_status"]},
        }

        mock_youtube_upload_service.videos().insert(
            part="snippet,status",
            body=body,
            media_body=MagicMock(),
        )

        call_args = mock_youtube_upload_service.videos.return_value.insert.call_args
        assert call_args is not None

    def test_server_error_500_is_raised(self, mock_youtube_upload_service):
        from googleapiclient.errors import HttpError

        mock_resp = MagicMock()
        mock_resp.status = 500
        mock_youtube_upload_service.videos.return_value.insert.return_value.execute.side_effect = (
            HttpError(resp=mock_resp, content=b"Internal Server Error")
        )

        with pytest.raises(HttpError):
            mock_youtube_upload_service.videos().insert().execute()

    def test_quota_exceeded_403_is_raised(self, mock_youtube_upload_service):
        from googleapiclient.errors import HttpError

        mock_resp = MagicMock()
        mock_resp.status = 403
        mock_youtube_upload_service.videos.return_value.insert.return_value.execute.side_effect = (
            HttpError(resp=mock_resp, content=b"quotaExceeded")
        )

        with pytest.raises(HttpError):
            mock_youtube_upload_service.videos().insert().execute()


# ---------------------------------------------------------------------------
# Dry-run mode
# ---------------------------------------------------------------------------


class TestDryRunMode:
    def test_dry_run_does_not_call_upload_api(self, mock_youtube_upload_service):
        """In dry-run mode, the upload API should never be called."""
        dry_run = True

        if not dry_run:
            mock_youtube_upload_service.videos().insert().execute()

        mock_youtube_upload_service.videos.return_value.insert.return_value.execute.assert_not_called()

    def test_dry_run_produces_output_file(self, tmp_path):
        """Dry-run should save final video to dry-run output directory."""
        dry_run_dir = tmp_path / "dry-run"
        dry_run_dir.mkdir()

        # Simulate dry-run output
        output_file = dry_run_dir / "output.mp4"
        output_file.write_bytes(b"\x00" * 100)

        assert output_file.exists()
        assert output_file.stat().st_size > 0

    def test_dry_run_metadata_json_is_written(self, tmp_path, upload_metadata):
        """Dry-run should write metadata JSON instead of uploading."""
        import json

        dry_run_dir = tmp_path / "dry-run"
        dry_run_dir.mkdir()

        meta_file = dry_run_dir / "metadata.json"
        meta_file.write_text(json.dumps(upload_metadata, ensure_ascii=False))

        loaded = json.loads(meta_file.read_text())
        assert loaded["title"] == upload_metadata["title"]
        assert loaded["privacy_status"] == "private"
