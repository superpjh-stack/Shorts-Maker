"""Unit tests for qa_log_checker.py (Zero Script QA)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

# Add scripts/ to path for import
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))

from qa_log_checker import (
    QAReport,
    check_all_stages_completed,
    check_download_success_rate,
    check_no_errors,
    check_pipeline_logs,
    check_youtube_quota,
    parse_log_lines,
)


# ---------------------------------------------------------------------------
# parse_log_lines
# ---------------------------------------------------------------------------


class TestParseLogLines:
    def test_parses_valid_json_lines(self):
        lines = [
            '{"level": "INFO", "message": "test"}',
            '{"level": "ERROR", "message": "oops"}',
        ]
        records = parse_log_lines(lines)
        assert len(records) == 2
        assert records[0]["level"] == "INFO"

    def test_skips_non_json_lines(self):
        lines = [
            "plain text line",
            '{"level": "INFO", "message": "valid"}',
            "another plain line",
        ]
        records = parse_log_lines(lines)
        assert len(records) == 1

    def test_empty_input_returns_empty(self):
        assert parse_log_lines([]) == []

    def test_blank_lines_are_skipped(self):
        lines = ["", "   ", '{"level": "DEBUG", "message": "x"}']
        records = parse_log_lines(lines)
        assert len(records) == 1


# ---------------------------------------------------------------------------
# check_no_errors
# ---------------------------------------------------------------------------


class TestCheckNoErrors:
    def test_no_error_records_passes(self):
        records = [
            {"level": "INFO", "message": "search complete"},
            {"level": "DEBUG", "message": "verbose"},
        ]
        report = QAReport()
        check_no_errors(records, report)
        assert report.passed

    def test_error_record_fails(self):
        records = [{"level": "ERROR", "message": "Something broke", "module": "searcher"}]
        report = QAReport()
        check_no_errors(records, report)
        assert not report.passed
        assert len(report.errors) == 1

    def test_multiple_errors_all_captured(self):
        records = [
            {"level": "ERROR", "message": "Error 1", "module": "a"},
            {"level": "ERROR", "message": "Error 2", "module": "b"},
        ]
        report = QAReport()
        check_no_errors(records, report)
        assert len(report.errors) == 2


# ---------------------------------------------------------------------------
# check_all_stages_completed
# ---------------------------------------------------------------------------


class TestCheckAllStagesCompleted:
    def _make_stage_record(self, stage: str) -> dict:
        return {"level": "INFO", "message": f"stage {stage}", "stage": stage}

    def test_all_stages_present_no_warnings(self):
        from qa_log_checker import REQUIRED_STAGES

        records = [self._make_stage_record(s) for s in REQUIRED_STAGES]
        report = QAReport()
        check_all_stages_completed(records, report)
        assert len(report.warnings) == 0

    def test_missing_stage_adds_warning(self):
        records = [self._make_stage_record("search_completed")]
        report = QAReport()
        check_all_stages_completed(records, report)
        # Only 1 of 7 stages present → 6 warnings
        assert len(report.warnings) >= 6

    def test_no_stage_records_warns_all(self):
        records = [{"level": "INFO", "message": "no stages here"}]
        report = QAReport()
        check_all_stages_completed(records, report)
        from qa_log_checker import REQUIRED_STAGES

        assert len(report.warnings) == len(REQUIRED_STAGES)


# ---------------------------------------------------------------------------
# check_youtube_quota
# ---------------------------------------------------------------------------


class TestCheckYoutubeQuota:
    def test_under_limit_no_warning(self):
        records = [{"quota_used": 100}, {"quota_used": 200}]
        report = QAReport()
        check_youtube_quota(records, report)
        assert len(report.warnings) == 0
        assert report.metrics["youtube_quota_total"] == 300

    def test_at_limit_adds_warning(self):
        records = [{"quota_used": 8000}]
        report = QAReport()
        check_youtube_quota(records, report)
        assert len(report.warnings) == 1

    def test_no_quota_records_skips(self):
        records = [{"level": "INFO", "message": "no quota info"}]
        report = QAReport()
        check_youtube_quota(records, report)
        assert "youtube_quota_total" not in report.metrics


# ---------------------------------------------------------------------------
# check_download_success_rate
# ---------------------------------------------------------------------------


class TestCheckDownloadSuccessRate:
    def test_80_percent_passes(self):
        records = (
            [{"event": "download_success"}] * 8
            + [{"event": "download_failed"}] * 2
        )
        report = QAReport()
        check_download_success_rate(records, report)
        assert report.passed
        assert report.metrics["download_success_rate"] == 0.8

    def test_below_80_percent_fails(self):
        records = (
            [{"event": "download_success"}] * 7
            + [{"event": "download_failed"}] * 3
        )
        report = QAReport()
        check_download_success_rate(records, report)
        assert not report.passed

    def test_no_download_records_skips(self):
        records = [{"level": "INFO", "message": "nothing"}]
        report = QAReport()
        check_download_success_rate(records, report)
        assert "download_success_rate" not in report.metrics


# ---------------------------------------------------------------------------
# Full pipeline log check
# ---------------------------------------------------------------------------


class TestCheckPipelineLogs:
    def _make_log_output(self, records: list[dict]) -> str:
        return "\n".join(json.dumps(r) for r in records)

    def test_clean_log_passes(self):
        from qa_log_checker import REQUIRED_STAGES

        records = [
            {"level": "INFO", "message": "pipeline started", "event": "pipeline_started",
             "timestamp": "2026-02-27T12:00:00+00:00"},
            *[{"level": "INFO", "message": f"stage {s}", "stage": s} for s in REQUIRED_STAGES],
            {"level": "INFO", "message": "pipeline done", "event": "pipeline_completed",
             "timestamp": "2026-02-27T12:10:00+00:00"},
        ]
        report = check_pipeline_logs(self._make_log_output(records))
        assert report.passed

    def test_error_log_fails(self):
        records = [{"level": "ERROR", "message": "Fatal error", "module": "uploader"}]
        report = check_pipeline_logs(self._make_log_output(records))
        assert not report.passed

    def test_pipeline_over_15min_fails(self):
        from qa_log_checker import REQUIRED_STAGES

        records = [
            {"level": "INFO", "event": "pipeline_started",
             "timestamp": "2026-02-27T12:00:00+00:00", "message": "start"},
            *[{"level": "INFO", "stage": s, "message": s} for s in REQUIRED_STAGES],
            {"level": "INFO", "event": "pipeline_completed",
             "timestamp": "2026-02-27T12:16:00+00:00", "message": "done"},
        ]
        report = check_pipeline_logs(self._make_log_output(records))
        assert not report.passed
        assert any("15-minute" in e or "900" in e for e in report.errors)
