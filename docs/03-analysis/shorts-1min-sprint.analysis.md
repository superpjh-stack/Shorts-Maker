# Shorts 1-Minute Sprint - Gap Analysis Report

> **Summary**: Design vs Implementation gap analysis for the 1-minute remix pipeline sprint.
>
> **Author**: gap-detector
> **Created**: 2026-02-28
> **Status**: Approved

---

## Analysis Overview

- **Analysis Target**: Shorts 1-Minute Pipeline (remix_pipeline)
- **Design Document**: `docs/02-design/features/shorts-1min-architecture.design.md`
- **Implementation Paths**:
  - `src/shorts_maker/youtube_searcher/client.py`
  - `src/shorts_maker/video_editor/editor.py`
  - `src/shorts_maker/workflows/pipeline.py`
  - `tests/performance/test_pipeline_speed.py`
  - `tests/performance/timer.py`
- **Analysis Date**: 2026-02-28

---

## Overall Scores

| Category | Score | Status |
|----------|:-----:|:------:|
| Design Match | 82% | Warning |
| Architecture Compliance | 90% | Pass |
| Convention Compliance | 95% | Pass |
| **Overall** | **87%** | **Warning** |

---

## High Priority Checklist Results (7/7 Pass)

| # | Item | Result | Evidence |
|---|------|:------:|----------|
| 1 | `fast_search()` returns `(results, cache_hit)` tuple | Pass | `client.py` line 131-165: returns `tuple[list[VideoMetadata], bool]` |
| 2 | `stream_copy_edit()` uses FFmpeg `-c copy` | Pass | `editor.py` line 166-246: `_ffmpeg_cut_stream_copy()` uses `-c copy`; fallback to `ultrafast` transcode on resolution mismatch |
| 3 | `remix_pipeline()` exists as `@flow` | Pass | `pipeline.py` line 623: `@flow(name="remix-shorts-pipeline")` |
| 4 | 6-step sequence: cache_lookup → fast_search → smart_download → cached_transcribe → quick_script → stream_copy_edit_task | Pass | `pipeline.py` lines 640-803 follow this exact order |
| 5 | Existing `create_shorts()` pipeline unmodified | Pass | `pipeline.py` lines 245-460: original flow intact |
| 6 | SSE events emitted (step_update, shorts_collected, edit_done) | Pass | `pipeline.py` lines 641, 682, 801 |
| 7 | Error handling (cache miss / file-not-found fallback) | Pass | `smart_download` falls back to full download; `cached_transcribe` falls back to Whisper |

---

## Structural Decision: File Consolidation

The design specified **3 new files**. All were consolidated into existing files instead:

| Design (New File) | Actual Location | Functionally Equivalent? |
|---|---|:---:|
| `workflows/cache_probe.py` | `cache_lookup` task in `pipeline.py` lines 475-542 | Yes |
| `workflows/remix_pipeline.py` | `remix_pipeline` flow in `pipeline.py` lines 623-835 | Yes |
| `video_editor/fast_editor.py` | `stream_copy_edit()` in `editor.py` lines 166-246 | Yes |

**Verdict**: Functionally equivalent. All designed logic is present.

---

## Missing Features (Design O, Implementation X)

| # | Item | Design Section | Priority | Description |
|---|------|---------------|----------|-------------|
| 1 | `POST /api/jobs/remix` endpoint | 6.1 | **High** | No remix API route in `jobs.py`. Only `POST /api/jobs` exists |
| 2 | `emit_cache_report()` SSE event | 6.2 | Medium | New event type `cache_report` not in `events.py` |
| 3 | `emit_script_token()` SSE event | 6.2 | Medium | New event type `script_token` for streaming not in `events.py` |
| 4 | `generate_script_streaming()` | 3.4 | Medium | Claude streaming API not implemented |
| 5 | Smart Download Selection (top 5 by view_count, 20s timeout gate) | 2.2 Phase 2 | Medium | Downloads all videos without view_count sorting or timeout |
| 6 | `CacheReport` dataclass | 3.1 | Low | Replaced by simpler tuple return |
| 7 | `MergedData` dataclass with `cache_hit_ratio` | 4.2 | Low | Data merged inline |
| 8 | `download_if_missing()` on `VideoDownloader` | 3.2 | Low | Exists as standalone `smart_download` task |
| 9 | `AssetTag` model + `asset_tags` table | 5.2 | Low | Tag-based asset discovery deferred |
| 10 | Recommended DB indexes | 5.3 | Low | `idx_summaries_video_id`, `idx_videos_local_path` not added |
| 11 | Subtitle overlay in `stream_copy_edit` | 3.3 Step 4-5 | Low | No `drawtext` filter for narration text |

---

## Added Features (Design X, Implementation O)

| # | Item | Location | Description |
|---|------|----------|-------------|
| 1 | `REMIX_STEPS` constant dict | `pipeline.py` line 465-472 | Korean step labels for remix pipeline |
| 2 | Summary caching shortcut | `pipeline.py` line 734-742 | Skips BOTH transcription and summarization when summary cached |

---

## Changed Features (Design ≠ Implementation)

| # | Item | Design | Implementation | Impact |
|---|------|--------|----------------|--------|
| 1 | `remix_pipeline` signature | `remix_shorts(keyword, job_id, auto_upload)` | `remix_pipeline(job_id, keyword)` | Low |
| 2 | Upload handling | Background `asyncio.create_task()` | Always `status="pending"`, no auto-upload | Medium |
| 3 | Edit SLA target | 3-10s (stream copy) | 10-15s (test target) | Low — conservative |
| 4 | `cache_lookup` return | `CacheReport` dataclass | `tuple[list, list, list]` | Low |

---

## Component Detail Scores

| Component | Score |
|-----------|:-----:|
| `fast_search()` | 95% |
| `stream_copy_edit()` | 90% |
| `remix_pipeline()` | 80% |
| Performance Tests | 95% |
| Timer Utility | 100% |

---

## Recommended Actions

### Immediate (Before Merge) — High Priority

1. **Add `POST /api/jobs/remix` endpoint** in `src/shorts_maker/api/routes/jobs.py`
   — Without this, the remix pipeline cannot be triggered from the frontend.

### Short-Term (Next Sprint) — Medium Priority

2. Add `emit_cache_report()` to `events.py`
3. Add subtitle overlay via FFmpeg `drawtext` filter to `stream_copy_edit()`
4. Implement smart download selection (top 5 by `view_count`, 20s timeout gate)
5. Add `auto_upload` parameter to `remix_pipeline` with background task

### Deferred (Low Priority)

6. Extract `CacheReport` / `MergedData` dataclasses
7. Implement `AssetTag` model for cross-job asset reuse
8. Add `generate_script_streaming()` with Claude streaming API
9. Add recommended DB indexes

---

## Match Rate Summary

**Overall: 87% (Warning — Below 90% threshold)**

- Core pipeline functionality: **100%** (7/7 critical items pass ✅)
- Supporting infrastructure (API, SSE, data models): 60%
- Performance test coverage: 95%
- Weighted overall: **87%**

The implementation successfully delivers the core 1-minute pipeline with all critical path components working.
The primary gap is the missing API endpoint (`POST /api/jobs/remix`) which prevents frontend integration.

---

*Generated by gap-detector | 2026-02-28*
