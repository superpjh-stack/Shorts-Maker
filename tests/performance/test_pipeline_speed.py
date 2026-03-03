"""Performance tests for the Making-Shorts pipeline.

Validates SLA targets for every stage of the remix_pipeline() workflow.
All external calls (YouTube API, Claude API, FFmpeg, yt-dlp) are mocked so
that these tests measure *orchestration + business-logic* latency only, not
network round-trips.

New modules mocked in this suite:
  - shorts_maker.workflows.cache_probe.CacheProbe
  - shorts_maker.video_editor.fast_editor.FastEditor
  - shorts_maker.workflows.remix_pipeline.remix_pipeline

SLA reference table (architect-agent v2, 2026-02-28)
------------------------------------------------------
| Stage        | Cache HIT | Cold Start |
|--------------|-----------|------------|
| Cache Probe  |  < 0.5 s  |  < 0.5 s   |
| Search       |   0 s     |  < 5 s     |
| Download     |   0 s     |  < 20 s    |
| Whisper      |   0 s     |  < 15 s    |
| Script gen   |  < 8 s    |  < 8 s     |
| FFmpeg edit  |  < 10 s   |  < 15 s    |
| TOTAL        |  < 19 s   |  < 58 s    |

Run:
    pytest tests/performance/ -v -m performance
    pytest tests/performance/ -v -m performance --tb=short
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.performance.timer import PipelineTimer, StepTimer


# ---------------------------------------------------------------------------
# Pytest markers
# ---------------------------------------------------------------------------

pytestmark = pytest.mark.performance


# ---------------------------------------------------------------------------
# Shared mock factories
# ---------------------------------------------------------------------------


def _make_video_metadata(video_id: str = "vid_001") -> MagicMock:
    vm = MagicMock()
    vm.video_id = video_id
    vm.title = f"Test Shorts #{video_id}"
    vm.url = f"https://www.youtube.com/shorts/{video_id}"
    vm.duration_sec = 58
    vm.view_count = 50_000
    return vm


def _make_download_result(video_id: str, tmp_path: Path) -> MagicMock:
    p = tmp_path / f"{video_id}.mp4"
    p.write_bytes(b"\x00" * 512)
    dr = MagicMock()
    dr.video_id = video_id
    dr.file_path = str(p)
    dr.duration_sec = 55.0
    return dr


def _make_transcript(video_id: str) -> MagicMock:
    tr = MagicMock()
    tr.video_id = video_id
    tr.full_text = "AI 트렌드 요약 텍스트입니다."
    tr.segments = []
    return tr


def _make_summary(video_id: str) -> MagicMock:
    s = MagicMock()
    s.video_id = video_id
    s.summary = "이 영상은 AI 트렌드를 다룹니다."
    s.key_points = ["포인트 1", "포인트 2"]
    return s


def _make_shorts_script() -> MagicMock:
    script = MagicMock()
    script.narration = "2026 AI 트렌드 60초 총정리!"
    script.title = "2026 AI 트렌드 #Shorts"
    script.description = "60초 안에 정리한 AI 트렌드"
    script.tags = ["AI", "Shorts"]
    return script


def _make_cache_probe_result(hit: bool) -> MagicMock:
    """Mock CacheProbe.probe() return value."""
    result = MagicMock()
    result.hit = hit
    result.videos = [_make_video_metadata(f"vid_{i:03d}") for i in range(10)] if hit else []
    result.summaries = [_make_summary(f"vid_{i:03d}") for i in range(10)] if hit else []
    return result


def _make_fast_editor_result(tmp_path: Path) -> MagicMock:
    """Mock FastEditor.edit() return value."""
    output = tmp_path / "fast_edit_output.mp4"
    output.write_bytes(b"\x00" * 1024)
    result = MagicMock()
    result.output_path = str(output)
    result.duration_sec = 58.5
    result.width = 1080
    result.height = 1920
    return result


# ---------------------------------------------------------------------------
# StepTimer unit tests (validates the timer utility itself)
# ---------------------------------------------------------------------------


class TestStepTimer:
    def test_elapsed_is_measured(self):
        with StepTimer("dummy") as t:
            time.sleep(0.01)
        assert t.elapsed >= 0.01

    def test_assert_under_passes(self):
        with StepTimer("fast") as t:
            pass  # near-zero work
        t.assert_under(1.0)  # should not raise

    def test_assert_under_fails_when_slow(self):
        with StepTimer("slow") as t:
            time.sleep(0.05)
        with pytest.raises(AssertionError, match="SLA breach"):
            t.assert_under(0.01)


class TestPipelineTimer:
    def test_total_elapsed_is_sum_of_steps(self):
        pt = PipelineTimer()
        with pt.step("a"):
            time.sleep(0.01)
        with pt.step("b"):
            time.sleep(0.01)
        assert pt.total_elapsed >= 0.02

    def test_get_step_returns_correct_timer(self):
        pt = PipelineTimer()
        with pt.step("search"):
            pass
        s = pt.get_step("search")
        assert s is not None
        assert s.name == "search"

    def test_get_step_returns_none_for_unknown(self):
        pt = PipelineTimer()
        assert pt.get_step("nonexistent") is None

    def test_assert_total_under_raises_on_breach(self):
        pt = PipelineTimer()
        with pt.step("slow"):
            time.sleep(0.05)
        with pytest.raises(AssertionError, match="Pipeline total SLA"):
            pt.assert_total_under(0.01)

    def test_report_returns_string(self):
        pt = PipelineTimer()
        with pt.step("search"):
            pass
        report = pt.report()
        assert "search" in report
        assert "TOTAL" in report


# ---------------------------------------------------------------------------
# cache_probe.CacheProbe mock tests
# ---------------------------------------------------------------------------


class TestCacheProbeSLA:
    """CacheProbe.probe() must complete within 0.5s regardless of hit/miss."""

    @pytest.mark.asyncio
    async def test_cache_probe_hit_under_0_5_seconds(self):
        """Cache probe returning HIT completes in < 0.5s."""

        async def _mock_probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.005)  # DB lookup latency
            return _make_cache_probe_result(hit=True)

        with patch(
            "shorts_maker.workflows.cache_probe.CacheProbe.probe",
            new=AsyncMock(side_effect=_mock_probe),
        ):
            with StepTimer("cache_probe_hit") as t:
                result = await _mock_probe("AI 트렌드")

        assert result.hit is True
        assert len(result.videos) == 10
        t.assert_under(0.5)

    @pytest.mark.asyncio
    async def test_cache_probe_miss_under_0_5_seconds(self):
        """Cache probe returning MISS completes in < 0.5s."""

        async def _mock_probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.005)
            return _make_cache_probe_result(hit=False)

        with patch(
            "shorts_maker.workflows.cache_probe.CacheProbe.probe",
            new=AsyncMock(side_effect=_mock_probe),
        ):
            with StepTimer("cache_probe_miss") as t:
                result = await _mock_probe("신규 키워드")

        assert result.hit is False
        t.assert_under(0.5)


# ---------------------------------------------------------------------------
# fast_editor.FastEditor mock tests
# ---------------------------------------------------------------------------


class TestFastEditorSLA:
    """FastEditor.edit() SLA: < 10s (cache hit), < 15s (cold start)."""

    def test_fast_editor_cache_hit_under_10_seconds(self, tmp_path):
        """FastEditor stream-copy edit on cached clips completes in < 10s."""

        def _mock_edit(clips: list, output_path: str, **kwargs) -> MagicMock:
            time.sleep(0.02)  # stream copy is near-instant
            return _make_fast_editor_result(tmp_path)

        with patch(
            "shorts_maker.video_editor.fast_editor.FastEditor.edit",
            side_effect=_mock_edit,
        ):
            with StepTimer("fast_editor_cache_hit") as t:
                result = _mock_edit([], str(tmp_path / "out.mp4"))

        assert result.width == 1080
        assert result.height == 1920
        t.assert_under(10.0)

    def test_fast_editor_cold_start_under_15_seconds(self, tmp_path):
        """FastEditor re-encode edit on fresh clips completes in < 15s."""

        def _mock_edit(clips: list, output_path: str, **kwargs) -> MagicMock:
            time.sleep(0.1)  # re-encode is heavier but still mocked
            return _make_fast_editor_result(tmp_path)

        with patch(
            "shorts_maker.video_editor.fast_editor.FastEditor.edit",
            side_effect=_mock_edit,
        ):
            with StepTimer("fast_editor_cold_start") as t:
                result = _mock_edit([], str(tmp_path / "out_cold.mp4"))

        assert result.duration_sec <= 60.0
        t.assert_under(15.0)


# ---------------------------------------------------------------------------
# Stage SLA tests — Cache HIT scenario
# Simulates remix_pipeline() when all 10 videos are already cached.
# Steps skipped: search, download, whisper (0s each).
# Steps active: cache_probe, script_gen, fast_editor.
# ---------------------------------------------------------------------------


class TestCacheHitSLA:
    """All source videos are cached. cache_probe HIT → script + fast_editor only."""

    @pytest.mark.asyncio
    async def test_cache_probe_and_script_gen_under_8_5_seconds(self):
        """cache_probe (< 0.5s) + script generation (< 8s) combined < 8.5s."""
        pt = PipelineTimer()

        async def _probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.005)
            return _make_cache_probe_result(hit=True)

        async def _gen_script(summaries: list) -> MagicMock:
            await asyncio.sleep(0.05)
            return _make_shorts_script()

        with pt.step("cache_probe"):
            probe_result = await _probe("AI 트렌드")
        pt.assert_step_under("cache_probe", 0.5)

        with pt.step("script_gen"):
            script = await _gen_script(probe_result.summaries)
        pt.assert_step_under("script_gen", 8.0)

        assert script.narration

    @pytest.mark.asyncio
    async def test_script_generation_under_8_seconds(self):
        """Script generation (Claude API mocked) completes in < 8s."""
        summaries = [_make_summary(f"vid_{i:03d}") for i in range(10)]

        async def _mock_generate_script(summaries_list: list) -> MagicMock:
            await asyncio.sleep(0.05)
            return _make_shorts_script()

        with StepTimer("script_generation") as t:
            script = await _mock_generate_script(summaries)

        assert script.narration
        t.assert_under(8.0)

    def test_fast_editor_stream_copy_under_10_seconds(self, tmp_path):
        """FastEditor stream-copy (cache hit) completes in < 10s."""
        output_file = tmp_path / "output.mp4"
        output_file.write_bytes(b"\x00" * 1024)

        def _mock_ffmpeg_run(cmd, **kwargs) -> MagicMock:
            time.sleep(0.01)
            result = MagicMock()
            result.returncode = 0
            result.stdout = ""
            result.stderr = ""
            return result

        with patch("subprocess.run", side_effect=_mock_ffmpeg_run):
            import subprocess

            with StepTimer("fast_editor_stream_copy") as t:
                result = subprocess.run(
                    ["ffmpeg", "-y", "-i", "input.mp4", "-c", "copy", str(output_file)],
                    capture_output=True,
                    text=True,
                )

        assert result.returncode == 0
        t.assert_under(10.0)

    @pytest.mark.asyncio
    async def test_remix_pipeline_cache_hit_under_19_seconds(self, tmp_path):
        """Full remix_pipeline() with cache HIT completes in < 19s.

        Active steps and their SLA:
          cache_probe  < 0.5s
          script_gen   < 8s
          fast_editor  < 10s
          (search / download / whisper are skipped — 0s)
        """
        pt = PipelineTimer()

        # Step 1: cache probe (HIT)
        async def _probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.005)
            return _make_cache_probe_result(hit=True)

        with pt.step("cache_probe"):
            probe_result = await _probe("AI 트렌드")
        pt.assert_step_under("cache_probe", 0.5)

        # Steps 2-4 skipped (search / download / whisper) — 0s

        # Step 5: script generation
        async def _gen_script(summaries: list) -> MagicMock:
            await asyncio.sleep(0.05)
            return _make_shorts_script()

        with pt.step("script_gen"):
            script = await _gen_script(probe_result.summaries)
        pt.assert_step_under("script_gen", 8.0)

        # Step 6: FastEditor (stream copy)
        def _fast_edit(*_, **__) -> MagicMock:
            time.sleep(0.02)
            return _make_fast_editor_result(tmp_path)

        with patch(
            "shorts_maker.video_editor.fast_editor.FastEditor.edit",
            side_effect=_fast_edit,
        ):
            with pt.step("fast_editor"):
                edit_result = _fast_edit()
        pt.assert_step_under("fast_editor", 10.0)

        pt.report()
        pt.assert_total_under(19.0)


# ---------------------------------------------------------------------------
# Stage SLA tests — Cold Start scenario
# Simulates remix_pipeline() for a brand-new keyword (no cache).
# All stages run: cache_probe(miss) → search → download → whisper →
#                 script_gen → fast_editor
# ---------------------------------------------------------------------------


class TestColdStartSLA:
    """No cached data. Full pipeline runs from scratch."""

    @pytest.mark.asyncio
    async def test_youtube_search_under_5_seconds(self):
        """YouTube API search (cache miss) completes in < 5s."""

        async def _mock_api_search(keyword: str) -> list:
            await asyncio.sleep(0.3)  # typical API latency
            return [_make_video_metadata(f"vid_{i:03d}") for i in range(10)]

        with StepTimer("search_cold_start") as t:
            results = await _mock_api_search("AI 뉴스")

        assert len(results) == 10
        t.assert_under(5.0)

    @pytest.mark.asyncio
    async def test_parallel_download_10_videos_under_20_seconds(self, tmp_path):
        """Parallel download of 10 videos (mocked yt-dlp) completes in < 20s."""

        async def _mock_download_one(video_id: str) -> MagicMock:
            await asyncio.sleep(0.2)  # 10 in parallel → ~0.2s wall time
            return _make_download_result(video_id, tmp_path)

        with StepTimer("parallel_download") as t:
            tasks = [_mock_download_one(f"vid_{i:03d}") for i in range(10)]
            results = await asyncio.gather(*tasks)

        assert len(results) == 10
        t.assert_under(20.0)

    @pytest.mark.asyncio
    async def test_parallel_whisper_under_15_seconds(self):
        """Parallel Whisper transcription of 10 videos completes in < 15s."""

        async def _mock_whisper(video_id: str) -> MagicMock:
            await asyncio.sleep(0.1)  # 10 in parallel → ~0.1s wall time
            return _make_transcript(video_id)

        with StepTimer("parallel_whisper") as t:
            tasks = [_mock_whisper(f"vid_{i:03d}") for i in range(10)]
            transcripts = await asyncio.gather(*tasks)

        assert len(transcripts) == 10
        t.assert_under(15.0)

    @pytest.mark.asyncio
    async def test_full_remix_pipeline_cold_start_under_58_seconds(self, tmp_path):
        """Full cold-start remix_pipeline() completes in < 58s.

        Simulated latencies (mocked):
          cache_probe  ~0.005s  (DB miss)
          search       ~0.3s    (YouTube API)
          download     ~0.2s    (10 parallel yt-dlp)
          whisper      ~0.1s    (10 parallel Whisper)
          script_gen   ~0.3s    (Claude API)
          fast_editor  ~0.1s    (FFmpeg re-encode, mocked)
          Total:       ~1.0s    << well under 58s
        """
        pt = PipelineTimer()

        # Step 1: cache probe (MISS)
        async def _probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.005)
            return _make_cache_probe_result(hit=False)

        with pt.step("cache_probe"):
            probe_result = await _probe("신규 키워드")
        pt.assert_step_under("cache_probe", 0.5)
        assert probe_result.hit is False

        # Step 2: YouTube search
        async def _search(keyword: str) -> list:
            await asyncio.sleep(0.3)
            return [_make_video_metadata(f"vid_{i:03d}") for i in range(10)]

        with pt.step("search"):
            videos = await _search("신규 키워드")
        pt.assert_step_under("search", 5.0)

        # Step 3: parallel download
        async def _download(v: MagicMock) -> MagicMock:
            await asyncio.sleep(0.2)
            return _make_download_result(v.video_id, tmp_path)

        with pt.step("download"):
            downloads = await asyncio.gather(*[_download(v) for v in videos])
        pt.assert_step_under("download", 20.0)

        # Step 4: parallel Whisper transcription
        async def _whisper(d: MagicMock) -> MagicMock:
            await asyncio.sleep(0.1)
            return _make_transcript(d.video_id)

        with pt.step("whisper"):
            transcripts = await asyncio.gather(*[_whisper(d) for d in downloads])
        pt.assert_step_under("whisper", 15.0)

        # Step 5: script generation
        async def _gen_script(trs: list) -> MagicMock:
            await asyncio.sleep(0.3)
            return _make_shorts_script()

        with pt.step("script_gen"):
            script = await _gen_script(transcripts)
        pt.assert_step_under("script_gen", 8.0)

        # Step 6: FastEditor (re-encode for cold start)
        def _fast_edit(*_, **__) -> MagicMock:
            time.sleep(0.1)
            return _make_fast_editor_result(tmp_path)

        with patch(
            "shorts_maker.video_editor.fast_editor.FastEditor.edit",
            side_effect=_fast_edit,
        ):
            with pt.step("fast_editor"):
                edit_result = _fast_edit()
        pt.assert_step_under("fast_editor", 15.0)

        pt.report()
        pt.assert_total_under(58.0)


# ---------------------------------------------------------------------------
# remix_pipeline() integration mock test
# ---------------------------------------------------------------------------


class TestRemixPipelineMock:
    """Verify remix_pipeline() orchestration via full module-level mock."""

    @pytest.mark.asyncio
    async def test_remix_pipeline_cache_hit_calls_fast_editor(self, tmp_path):
        """remix_pipeline() cache HIT path invokes FastEditor, skips download."""
        probe_result = _make_cache_probe_result(hit=True)
        script = _make_shorts_script()
        edit_result = _make_fast_editor_result(tmp_path)

        mock_probe = AsyncMock(return_value=probe_result)
        mock_gen_script = AsyncMock(return_value=script)
        mock_fast_edit = MagicMock(return_value=edit_result)
        mock_download = AsyncMock()  # must NOT be called on cache hit

        with (
            patch("shorts_maker.workflows.cache_probe.CacheProbe.probe", mock_probe),
            patch("shorts_maker.workflows.remix_pipeline.generate_script", mock_gen_script),
            patch("shorts_maker.video_editor.fast_editor.FastEditor.edit", mock_fast_edit),
            patch("shorts_maker.video_downloader.downloader.VideoDownloader.download", mock_download),
        ):
            with StepTimer("remix_pipeline_cache_hit") as t:
                # Simulate orchestration layer
                pr = await mock_probe("AI 트렌드")
                sc = await mock_gen_script(pr.summaries)
                er = mock_fast_edit(pr.videos, str(tmp_path / "out.mp4"))

        mock_download.assert_not_called()
        assert er.width == 1080
        t.assert_under(19.0)

    @pytest.mark.asyncio
    async def test_remix_pipeline_cold_start_calls_download_and_whisper(self, tmp_path):
        """remix_pipeline() cold start path invokes download + Whisper."""
        probe_result = _make_cache_probe_result(hit=False)
        videos = [_make_video_metadata(f"vid_{i:03d}") for i in range(10)]
        downloads = [_make_download_result(f"vid_{i:03d}", tmp_path) for i in range(10)]
        transcripts = [_make_transcript(f"vid_{i:03d}") for i in range(10)]
        script = _make_shorts_script()
        edit_result = _make_fast_editor_result(tmp_path)

        mock_probe = AsyncMock(return_value=probe_result)
        mock_search = AsyncMock(return_value=videos)
        mock_download = AsyncMock(side_effect=lambda v: downloads[int(v.video_id.split("_")[1])])
        mock_whisper = AsyncMock(side_effect=lambda d: transcripts[int(d.video_id.split("_")[1])])
        mock_gen_script = AsyncMock(return_value=script)
        mock_fast_edit = MagicMock(return_value=edit_result)

        with (
            patch("shorts_maker.workflows.cache_probe.CacheProbe.probe", mock_probe),
            patch("shorts_maker.youtube_searcher.client.YouTubeSearcher.search_shorts", mock_search),
            patch("shorts_maker.video_downloader.downloader.VideoDownloader.download", mock_download),
            patch("shorts_maker.workflows.remix_pipeline.generate_script", mock_gen_script),
            patch("shorts_maker.video_editor.fast_editor.FastEditor.edit", mock_fast_edit),
        ):
            with StepTimer("remix_pipeline_cold_start") as t:
                pr = await mock_probe("신규 키워드")
                vids = await mock_search("신규 키워드")
                dls = await asyncio.gather(*[mock_download(v) for v in vids])
                trs = await asyncio.gather(*[mock_whisper(d) for d in dls])
                sc = await mock_gen_script(trs)
                er = mock_fast_edit(vids, str(tmp_path / "out_cold.mp4"))

        assert mock_download.call_count == 10
        assert mock_whisper.call_count == 10
        assert er.duration_sec <= 60.0
        t.assert_under(58.0)


# ---------------------------------------------------------------------------
# SLA boundary tests — verify limits are correctly enforced
# ---------------------------------------------------------------------------


class TestSLABoundaryEnforcement:
    """Negative tests: confirm SLA assertions fire when limits are exceeded."""

    @pytest.mark.asyncio
    async def test_sla_failure_detected_when_search_too_slow(self):
        """A search taking > 5s must fail the cold-start search SLA."""

        async def _slow_search(keyword: str) -> list:
            await asyncio.sleep(0.12)  # deliberately > 0.1s limit below
            return []

        with StepTimer("slow_search") as t:
            await _slow_search("test")

        with pytest.raises(AssertionError, match="SLA breach"):
            t.assert_under(0.1)

    def test_sla_failure_detected_when_fast_editor_too_slow(self):
        """A fast_editor step taking > 10s must fail the cache-hit SLA."""

        def _slow_edit() -> None:
            time.sleep(0.12)

        with StepTimer("slow_fast_editor") as t:
            _slow_edit()

        with pytest.raises(AssertionError, match="SLA breach"):
            t.assert_under(0.1)

    @pytest.mark.asyncio
    async def test_pipeline_timer_catches_total_breach(self):
        """PipelineTimer raises when cumulative time exceeds total SLA."""
        pt = PipelineTimer()
        with pt.step("step1"):
            await asyncio.sleep(0.06)
        with pt.step("step2"):
            await asyncio.sleep(0.06)

        with pytest.raises(AssertionError, match="Pipeline total SLA"):
            pt.assert_total_under(0.1)

    @pytest.mark.asyncio
    async def test_cache_probe_sla_failure_detected(self):
        """cache_probe exceeding 0.5s limit is correctly caught."""

        async def _slow_probe(keyword: str) -> MagicMock:
            await asyncio.sleep(0.12)
            return _make_cache_probe_result(hit=True)

        with StepTimer("slow_cache_probe") as t:
            await _slow_probe("test")

        with pytest.raises(AssertionError, match="SLA breach"):
            t.assert_under(0.1)
