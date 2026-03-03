"""
QA Log Checker - Zero Script QA via Docker log parsing.

Usage:
    python scripts/qa_log_checker.py [--log-file PATH] [--exit-on-fail]

Reads structured JSON logs (stdout or file) and verifies:
  - All pipeline stages completed
  - No ERROR-level events
  - Performance thresholds met
  - YouTube API quota within safe limits
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Thresholds (must match QA design doc)
# ---------------------------------------------------------------------------

THRESHOLDS = {
    "youtube_quota_max_daily": 8000,
    "download_success_rate_min": 0.80,
    "ai_response_time_max_sec": 30.0,
    "ffmpeg_time_max_sec": 300.0,
    "pipeline_total_time_max_sec": 900.0,  # 15 minutes
}

REQUIRED_STAGES = [
    "search_completed",
    "download_completed",
    "transcription_completed",
    "summarization_completed",
    "script_generated",
    "edit_completed",
    "upload_completed",
]


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


@dataclass
class QAReport:
    passed: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def fail(self, reason: str) -> None:
        self.passed = False
        self.errors.append(reason)

    def warn(self, reason: str) -> None:
        self.warnings.append(reason)


# ---------------------------------------------------------------------------
# Log parsing
# ---------------------------------------------------------------------------


def parse_log_lines(lines: list[str]) -> list[dict]:
    """Parse JSON log lines, skipping non-JSON lines."""
    records = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # non-JSON log lines are ignored
    return records


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def check_no_errors(records: list[dict], report: QAReport) -> None:
    error_records = [r for r in records if r.get("level") == "ERROR"]
    if error_records:
        for r in error_records:
            report.fail(f"ERROR log detected: {r.get('message', '')} [{r.get('module', '')}]")


def check_all_stages_completed(records: list[dict], report: QAReport) -> None:
    completed_stages = {r.get("stage") for r in records if r.get("stage")}
    for stage in REQUIRED_STAGES:
        if stage not in completed_stages:
            report.warn(f"Stage not found in logs: {stage}")


def check_youtube_quota(records: list[dict], report: QAReport) -> None:
    quota_records = [r for r in records if "quota_used" in r]
    if not quota_records:
        return
    total_quota = sum(r.get("quota_used", 0) for r in quota_records)
    report.metrics["youtube_quota_total"] = total_quota
    if total_quota >= THRESHOLDS["youtube_quota_max_daily"]:
        report.warn(
            f"YouTube API quota near limit: {total_quota}/{THRESHOLDS['youtube_quota_max_daily']}"
        )


def check_download_success_rate(records: list[dict], report: QAReport) -> None:
    download_ok = sum(
        1 for r in records if r.get("event") == "download_success"
    )
    download_fail = sum(
        1 for r in records if r.get("event") == "download_failed"
    )
    total = download_ok + download_fail
    if total == 0:
        return

    rate = download_ok / total
    report.metrics["download_success_rate"] = round(rate, 3)

    if rate < THRESHOLDS["download_success_rate_min"]:
        report.fail(
            f"Download success rate too low: {rate:.1%} "
            f"(minimum {THRESHOLDS['download_success_rate_min']:.0%})"
        )


def check_ai_response_times(records: list[dict], report: QAReport) -> None:
    ai_records = [
        r for r in records
        if r.get("module", "").startswith("shorts_maker.ai_processor")
        and "duration_ms" in r
    ]
    if not ai_records:
        return

    slow = [r for r in ai_records if r["duration_ms"] / 1000 > THRESHOLDS["ai_response_time_max_sec"]]
    if slow:
        for r in slow:
            report.warn(
                f"Slow AI response: {r['duration_ms']}ms for {r.get('video_id', 'unknown')}"
            )


def check_pipeline_total_time(records: list[dict], report: QAReport) -> None:
    pipeline_start = next(
        (r for r in records if r.get("event") == "pipeline_started"), None
    )
    pipeline_end = next(
        (r for r in records if r.get("event") in ("pipeline_completed", "upload_completed")),
        None,
    )
    if not (pipeline_start and pipeline_end):
        return

    from datetime import datetime

    try:
        t_start = datetime.fromisoformat(pipeline_start["timestamp"].replace("Z", "+00:00"))
        t_end = datetime.fromisoformat(pipeline_end["timestamp"].replace("Z", "+00:00"))
        elapsed = (t_end - t_start).total_seconds()
        report.metrics["pipeline_total_sec"] = elapsed

        if elapsed > THRESHOLDS["pipeline_total_time_max_sec"]:
            report.fail(
                f"Pipeline exceeded 15-minute target: {elapsed:.0f}s "
                f"(max {THRESHOLDS['pipeline_total_time_max_sec']}s)"
            )
    except (KeyError, ValueError):
        pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def check_pipeline_logs(log_output: str) -> QAReport:
    """Run all QA checks on log output string. Returns a QAReport."""
    lines = log_output.splitlines()
    records = parse_log_lines(lines)
    report = QAReport()

    check_no_errors(records, report)
    check_all_stages_completed(records, report)
    check_youtube_quota(records, report)
    check_download_success_rate(records, report)
    check_ai_response_times(records, report)
    check_pipeline_total_time(records, report)

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="QA Log Checker for shorts-maker pipeline")
    parser.add_argument("--log-file", help="Path to log file (default: stdin)")
    parser.add_argument("--exit-on-fail", action="store_true", help="Exit 1 on QA failure")
    args = parser.parse_args()

    if args.log_file:
        with open(args.log_file, encoding="utf-8") as f:
            log_output = f.read()
    else:
        log_output = sys.stdin.read()

    report = check_pipeline_logs(log_output)

    print(json.dumps(
        {
            "passed": report.passed,
            "errors": report.errors,
            "warnings": report.warnings,
            "metrics": report.metrics,
        },
        ensure_ascii=False,
        indent=2,
    ))

    if not report.passed and args.exit_on_fail:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
