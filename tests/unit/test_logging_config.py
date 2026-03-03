"""Unit tests for structured JSON logging configuration."""

from __future__ import annotations

import json
import logging

import pytest


class TestJsonFormatter:
    def _get_formatter(self):
        from shorts_maker.logging_config import JsonFormatter

        return JsonFormatter()

    def _make_record(self, level: str, message: str, **extra) -> logging.LogRecord:
        record = logging.LogRecord(
            name="test.module",
            level=getattr(logging, level),
            pathname="",
            lineno=0,
            msg=message,
            args=(),
            exc_info=None,
        )
        for k, v in extra.items():
            setattr(record, k, v)
        return record

    def test_output_is_valid_json(self):
        formatter = self._get_formatter()
        record = self._make_record("INFO", "test message")
        output = formatter.format(record)
        data = json.loads(output)  # should not raise
        assert isinstance(data, dict)

    def test_required_fields_present(self):
        formatter = self._get_formatter()
        record = self._make_record("INFO", "hello")
        data = json.loads(formatter.format(record))

        assert "timestamp" in data
        assert "level" in data
        assert "module" in data
        assert "message" in data

    def test_level_is_string(self):
        formatter = self._get_formatter()
        record = self._make_record("WARNING", "warn msg")
        data = json.loads(formatter.format(record))
        assert data["level"] == "WARNING"

    def test_structured_extra_fields_included(self):
        formatter = self._get_formatter()
        record = self._make_record(
            "INFO", "search done",
            event="search_completed",
            keyword="AI 트렌드",
            result_count=10,
            quota_used=100,
        )
        data = json.loads(formatter.format(record))

        assert data["event"] == "search_completed"
        assert data["keyword"] == "AI 트렌드"
        assert data["result_count"] == 10
        assert data["quota_used"] == 100

    def test_output_is_single_line(self):
        formatter = self._get_formatter()
        record = self._make_record("INFO", "single line test")
        output = formatter.format(record)
        assert "\n" not in output

    def test_korean_characters_preserved(self):
        formatter = self._get_formatter()
        record = self._make_record("INFO", "한국어 메시지 테스트")
        data = json.loads(formatter.format(record))
        assert data["message"] == "한국어 메시지 테스트"

    def test_unknown_extra_fields_not_included(self):
        """Only known structured fields should appear in JSON."""
        formatter = self._get_formatter()
        record = self._make_record("INFO", "msg", unknown_field="should_not_appear")
        data = json.loads(formatter.format(record))
        assert "unknown_field" not in data


class TestSetupLogging:
    def test_setup_logging_sets_root_handler(self):
        from shorts_maker.logging_config import JsonFormatter, setup_logging

        setup_logging("DEBUG")

        root = logging.getLogger()
        assert len(root.handlers) >= 1
        assert any(isinstance(h.formatter, JsonFormatter) for h in root.handlers)

    def test_get_logger_returns_named_logger(self):
        from shorts_maker.logging_config import get_logger

        logger = get_logger("shorts_maker.test")
        assert logger.name == "shorts_maker.test"
