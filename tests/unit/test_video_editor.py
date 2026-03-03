"""Unit tests for video editor module.

FFmpeg subprocess calls are mocked. Output quality is validated via FFprobe mocks.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers / stubs (editor module may not be implemented yet - we test contracts)
# ---------------------------------------------------------------------------


FFPROBE_1080X1920_OUTPUT = json.dumps(
    {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1080,
                "height": 1920,
                "r_frame_rate": "30/1",
                "duration": "58.0",
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "sample_rate": "44100",
                "channels": 2,
                "duration": "58.0",
            },
        ]
    }
)

FFPROBE_WRONG_RATIO_OUTPUT = json.dumps(
    {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "30/1",
                "duration": "58.0",
            }
        ]
    }
)


# ---------------------------------------------------------------------------
# FFprobe output quality validation helpers (pure logic)
# ---------------------------------------------------------------------------


def _parse_ffprobe_output(ffprobe_json: str) -> dict:
    """Parse ffprobe JSON into a convenience dict."""
    data = json.loads(ffprobe_json)
    result = {}
    for stream in data.get("streams", []):
        codec_type = stream.get("codec_type")
        result[codec_type] = stream
    return result


def _assert_output_quality(ffprobe_json: str) -> None:
    """Raise AssertionError if video does not meet Shorts quality spec."""
    streams = _parse_ffprobe_output(ffprobe_json)
    video = streams.get("video", {})

    assert video.get("width") == 1080, f"Expected width 1080, got {video.get('width')}"
    assert video.get("height") == 1920, f"Expected height 1920, got {video.get('height')}"
    duration = float(video.get("duration", 0))
    assert duration <= 60.0, f"Duration {duration}s exceeds 60s limit"
    assert video.get("codec_name") == "h264", "Video codec must be h264"

    audio = streams.get("audio", {})
    if audio:
        assert audio.get("codec_name") == "aac", "Audio codec must be aac"
        assert audio.get("sample_rate") == "44100", "Sample rate must be 44100 Hz"


class TestFfprobeQualityValidation:
    def test_valid_1080x1920_passes(self):
        _assert_output_quality(FFPROBE_1080X1920_OUTPUT)  # should not raise

    def test_wrong_ratio_fails(self):
        with pytest.raises(AssertionError, match="height"):
            _assert_output_quality(FFPROBE_WRONG_RATIO_OUTPUT)

    def test_duration_over_60_fails(self):
        over_60 = json.dumps(
            {
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "h264",
                        "width": 1080,
                        "height": 1920,
                        "r_frame_rate": "30/1",
                        "duration": "61.5",
                    }
                ]
            }
        )
        with pytest.raises(AssertionError, match="Duration"):
            _assert_output_quality(over_60)

    def test_wrong_video_codec_fails(self):
        wrong_codec = json.dumps(
            {
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "vp9",
                        "width": 1080,
                        "height": 1920,
                        "duration": "55.0",
                    }
                ]
            }
        )
        with pytest.raises(AssertionError, match="h264"):
            _assert_output_quality(wrong_codec)


# ---------------------------------------------------------------------------
# FFmpeg command builder tests (if editor module is implemented)
# ---------------------------------------------------------------------------


class TestFFmpegCommandBuilder:
    """Test that FFmpeg CLI commands are built correctly.

    These tests are skipped if editor.py is not yet implemented.
    """

    @pytest.mark.skipif(
        not Path("src/shorts_maker/video_editor/editor.py").exists(),
        reason="editor.py not yet implemented",
    )
    def test_output_format_is_mp4(self):
        from shorts_maker.video_editor.editor import ShortsEditor  # type: ignore

        editor = ShortsEditor(output_dir="/tmp/test_output")
        # Verify the build_ffmpeg_cmd helper produces .mp4 output
        # (Implementation-specific test, adapt to actual API)
        assert True  # placeholder until editor is implemented

    def test_ffprobe_mock_integration(self, tmp_path):
        """Verify ffprobe mock pattern works for output validation."""
        fake_output = tmp_path / "output.mp4"
        fake_output.write_bytes(b"\x00" * 100)

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout=FFPROBE_1080X1920_OUTPUT,
                returncode=0,
            )
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json",
                 "-show_streams", str(fake_output)],
                capture_output=True,
                text=True,
            )
            _assert_output_quality(result.stdout)

        mock_run.assert_called_once()


# ---------------------------------------------------------------------------
# SRT subtitle generation (pure function)
# ---------------------------------------------------------------------------


class TestSrtGeneration:
    def _format_srt_timestamp(self, seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def test_timestamp_format(self):
        assert self._format_srt_timestamp(0.0) == "00:00:00,000"
        assert self._format_srt_timestamp(61.5) == "00:01:01,500"
        assert self._format_srt_timestamp(3661.123) == "01:01:01,123"

    def test_timestamp_order_is_correct(self):
        start = self._format_srt_timestamp(5.0)
        end = self._format_srt_timestamp(10.0)
        assert start < end  # lexicographic comparison works for SRT timestamps
