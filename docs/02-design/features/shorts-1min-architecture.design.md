# Shorts 1-Minute Pipeline Architecture Design

> **Goal**: Generate a new Shorts video from existing cached data in under 60 seconds.
> Upload is **excluded** from the 1-minute target -- it runs as a background task after preview delivery.
> **Date**: 2026-02-28
> **Status**: Draft (Rev.2 -- PM feedback incorporated)

---

## 1. Current Architecture Analysis

### 1.1 Existing Pipeline (`workflows/pipeline.py`)

The current `create_shorts` flow executes sequentially with some parallelism:

```
search_youtube (sync, retries=2)
  -> save_videos_to_db
  -> download_video.submit() x10  (parallel via Prefect futures)
     -> as each completes: extract_subtitles.submit()  (streaming)
        -> as each completes: summarize_video.submit()  (streaming)
  -> save_summaries
  -> generate_script (sync Claude call)
  -> save_script
  -> edit_video (sync moviepy/FFmpeg, full re-encode)
  -> upload_to_youtube (optional)
```

### 1.2 Identified Bottlenecks

| Phase | Current Implementation | Estimated Time | Bottleneck |
|-------|----------------------|---------------|------------|
| Search | `YouTubeSearcher.search_shorts()` - API call with 24h SQLite cache | 1-5s (0s if cached) | API round-trip |
| Download | `yt-dlp` per video, 720p, mp4 merge | 5-15s per video (parallel) | Network I/O, 10 concurrent downloads |
| Transcribe | Whisper `base` model per video | 5-20s per video (parallel) | GPU/CPU compute, model loading |
| Summarize | Claude API per video (sequential within batch) | 2-5s per video | API latency x N |
| Script | Single Claude API call | 3-8s | API latency |
| Edit | moviepy `write_videofile` with `libx264 preset=medium` | 15-45s | Full re-encode, CPU intensive |
| **Total** | | **3-8 minutes** | |

### 1.3 Existing Cache/Persistence Points

- **Search cache**: `search_cache` SQLite table, keyed by `sha256(keyword:max_results)`, 24h TTL
- **Video records**: `videos` table stores metadata + `local_path` (set after download)
- **Summaries**: `summaries` table stores `transcript` + `summary` per video
- **Scripts**: `scripts` table stores `narration`, `timeline` (JSON), `title`, `description`, `tags`
- **Downloaded files**: `data/downloads/{video_id}.mp4` persisted on filesystem

### 1.4 Key Observations

1. **Video.id IS the YouTube video_id** -- same video across different jobs shares the same ID but `on_conflict_do_nothing` means the first job "owns" it
2. **Summary is per (video_id, job_id)** -- same video can have multiple summaries across jobs
3. **Downloader always re-downloads** -- no check for existing `data/downloads/{id}.mp4`
4. **Editor always re-encodes** -- `write_videofile` with `libx264 preset=medium` is slow
5. **Whisper model loads lazily** -- but reloads per task if using Prefect task isolation

---

## 2. New Architecture: `remix_pipeline`

### 2.1 Design Principles

1. **Cache-First**: Check DB + filesystem before any external call
2. **Parallel Maximization**: `asyncio.gather()` for I/O-bound, Prefect `.map()` for CPU-bound
3. **FFmpeg Stream Copy**: Avoid re-encoding when possible (`-c copy`) -- **biggest win: 60-120s -> 3-10s**
4. **Selective Whisper**: Skip if transcript exists in DB
5. **Streaming Claude**: Use streaming API for real-time script generation
6. **Upload Decoupled**: Upload is excluded from the 1-minute SLA. Pipeline returns preview URL immediately after edit; upload runs as a fire-and-forget background task
7. **Smart Download Selection**: On cache miss, don't download all 10. Prioritize videos with highest view_count from search results, download top N that complete within time budget, skip the rest

### 2.2 New Flow Diagram

```
remix_pipeline(keyword: str, job_id: str)
│
├── [Phase 0: 0s] Create job record in DB
│
├── [Phase 1: 1-5s] PARALLEL cache_probe + fast_search
│   ├── cache_probe(keyword)
│   │   ├── Query search_cache for keyword
│   │   ├── Query videos table for matching video_ids
│   │   ├── Query summaries table for existing summaries
│   │   └── Check filesystem for downloaded .mp4 files
│   │       Return: CacheReport { hits, misses, available_summaries }
│   │
│   └── fast_youtube_search(keyword)  [ONLY if cache_probe misses]
│       ├── YouTubeSearcher.search_shorts() (existing, has 24h cache)
│       └── save_videos_to_db()
│
├── [Phase 2: 0-20s] smart_download()  [ONLY for missing files]
│   ├── Filter: video_ids where local_path is NULL or file missing
│   ├── SMART SELECTION: Sort by view_count desc, pick top N (default 5)
│   │   └── Rationale: script only needs ~5 source clips for a 60s video.
│   │       Downloading all 10 wastes time. Prioritize highest-engagement.
│   ├── download_video.submit() for selected missing videos (parallel)
│   ├── TIMEOUT GATE: Cancel remaining downloads after 20s elapsed
│   │   └── Use asyncio.wait(timeout=20) -- proceed with whatever finished
│   └── Update videos.local_path in DB
│   NOTE: If all files cached, this phase is 0s
│
├── [Phase 3: 0-15s] cached_transcribe()  [ONLY for missing transcripts]
│   ├── Filter: video_ids where summaries.transcript is NULL
│   ├── extract_subtitles.submit() for ONLY untranscribed videos (parallel)
│   └── Reuse Whisper model instance (singleton, not per-task)
│   NOTE: If all transcripts cached, this phase is 0s
│
├── [Phase 4: 0-10s] smart_summarize()  [ONLY for missing summaries]
│   ├── Filter: video_ids where summaries.summary is NULL
│   ├── summarize_video.submit() for ONLY unsummarized videos (parallel)
│   └── Collect all summaries (cached + new)
│   NOTE: If all summaries cached, this phase is 0s
│
├── [Phase 5: 3-8s] quick_script(summaries, keyword)
│   ├── Use Claude streaming API (anthropic.Anthropic.messages.stream())
│   ├── Emit partial script via SSE as tokens arrive
│   └── save_script() to DB
│
├── [Phase 6: 3-10s] stream_copy_edit(script, video_files)
│   ├── Pre-analyze: ffprobe each clip for codec/resolution (parallel, <1s)
│   ├── Decision tree:
│   │   ├── ALL clips h264 + same resolution → pure stream copy (-c copy)
│   │   │   └── Expected: 1-3s (no decode/encode, just demux/remux)
│   │   ├── MIXED codecs/resolutions → selective transcode
│   │   │   ├── Matching clips: -c copy (instant)
│   │   │   └── Mismatched clips: -preset ultrafast -crf 23 (2-5s each)
│   │   └── ALL mismatched → ultrafast full transcode (5-10s total)
│   ├── Concat via ffmpeg concat demuxer (-f concat -safe 0 -c copy)
│   ├── Subtitle overlay: drawtext filter (single pass, ultrafast)
│   └── Return preview URL immediately → pipeline "done" from user's perspective
│
└── [BACKGROUND, excluded from 1-min SLA] async_upload(job_id)
    ├── Triggered only if auto_upload=True
    ├── Runs as asyncio.create_task() AFTER emit_done()
    ├── User sees preview URL immediately, upload happens behind the scenes
    ├── SSE emits upload_done when complete (user can navigate away)
    └── On failure: marks upload status="failed" in DB, no pipeline retry

Total (cache hit): 8-18s  (excluding upload)
Total (cache miss): 25-53s (excluding upload)
```

### 2.3 Time Budget (Target: <60s, upload excluded)

| Phase | Cache Hit | Cache Miss | Strategy |
|-------|-----------|------------|----------|
| Cache Probe | 0.5s | 0.5s | Single async DB query batch |
| Search | 0s (cached) | 3-5s | Existing 24h SQLite cache |
| Download | 0s (files exist) | 10-20s | Smart selection (top 5 by views), 20s timeout gate |
| Transcribe | 0s (DB has transcript) | 5-15s | Only missing, singleton model |
| Summarize | 0s (DB has summary) | 5-10s | Only missing, parallel Claude |
| Script | 3-8s | 3-8s | Always needed (new script per job) |
| Edit | 1-3s | 3-10s | **FFmpeg stream copy: 10-20x faster than moviepy** |
| **Total** | **5-12s** | **27-53s** | |
| Upload (BG) | *(excluded)* | *(excluded)* | Background task, 20-40s, after preview delivery |

> **Cache miss reality check**: Full cold start (no cache at all) may reach 50-60s.
> The smart download selection (top 5 instead of 10) and 20s timeout gate ensure
> the pipeline completes within budget even in worst case. If download is slow,
> proceed with whatever clips finished downloading.

---

## 3. Detailed Component Design

### 3.1 `CacheProbe` (New Module)

**File**: `src/shorts_maker/workflows/cache_probe.py`

```python
@dataclass
class CacheReport:
    """Result of probing all cache layers."""
    video_ids: list[str]                    # All known video IDs for keyword
    video_dicts: list[dict]                 # Full video metadata
    downloaded_ids: set[str]                # IDs with valid local .mp4
    transcribed_ids: set[str]               # IDs with transcript in DB
    summarized_ids: set[str]                # IDs with summary in DB
    summaries: dict[str, str]               # {video_id: summary_text}
    transcripts: dict[str, str]             # {video_id: transcript_text}
    file_paths: dict[str, str]              # {video_id: local_path}

    @property
    def needs_download(self) -> list[str]:
        return [vid for vid in self.video_ids if vid not in self.downloaded_ids]

    @property
    def needs_transcription(self) -> list[str]:
        return [vid for vid in self.video_ids if vid not in self.transcribed_ids]

    @property
    def needs_summary(self) -> list[str]:
        return [vid for vid in self.video_ids if vid not in self.summarized_ids]

    @property
    def is_fully_cached(self) -> bool:
        return not self.needs_download and not self.needs_transcription and not self.needs_summary
```

**Logic**:
1. Query `search_cache` for keyword -- get video_ids
2. Batch query `videos` table for all matching IDs -- get metadata + local_path
3. Batch query `summaries` table -- get transcript + summary
4. Verify filesystem: `Path(local_path).exists()` for each downloaded file
5. Return `CacheReport` with categorized results

**Key**: This is a single async function using `asyncio.gather()` for DB queries, completing in <500ms.

### 3.2 `smart_download` (Enhanced Downloader)

**Changes to**: `src/shorts_maker/video_downloader/downloader.py`

```python
def download_if_missing(self, video_url: str, video_id: str) -> DownloadResult | None:
    """Download only if file doesn't exist locally."""
    expected_path = Path(self.output_dir) / f"{video_id}.mp4"
    if expected_path.exists() and expected_path.stat().st_size > 0:
        logger.info("Skipping download, file exists: %s", expected_path)
        return DownloadResult(
            video_id=video_id,
            file_path=str(expected_path),
            duration_sec=_get_duration_from_file(expected_path),
        )
    return self.download(video_url)
```

Additions:
- `_get_duration_from_file(path)` -- uses `ffprobe` to get duration without loading full file
- Called by remix_pipeline instead of `download_video`

**Smart Download Selection** (cache miss strategy):

When cache is cold and all 10 videos need downloading, downloading all 10 will
likely exceed the time budget. Instead:

```python
def select_downloads(video_dicts: list[dict], max_count: int = 5) -> list[dict]:
    """Pick top N videos by engagement for download.

    On cache miss, script only needs ~5 source clips for a 60s Shorts.
    Downloading 5 instead of 10 halves the download phase time.
    Sort by view_count desc to prioritize high-engagement content.
    """
    sorted_vids = sorted(video_dicts, key=lambda v: v["view_count"], reverse=True)
    return sorted_vids[:max_count]
```

**Timeout gate** in the pipeline:
```python
# Start all downloads, but proceed after 20s with whatever finished
done, pending = await asyncio.wait(dl_futures, timeout=20)
for p in pending:
    p.cancel()
    emit_log(job_id, f"Skipping slow download (timeout)")
# Proceed with done results only
```

### 3.3 `stream_copy_edit` (FFmpeg-Direct Editor)

**New file**: `src/shorts_maker/video_editor/fast_editor.py`

Replaces moviepy-based editing with direct FFmpeg subprocess calls for maximum speed.

```python
class FastShortsEditor:
    """FFmpeg-based editor using stream copy where possible."""

    def create_shorts_fast(
        self,
        script: ShortsScript,
        video_files: list[str],
        job_id: str,
    ) -> EditResult:
        """
        Strategy:
        1. For each timeline entry, extract clip using ffmpeg -ss/-to
        2. If source matches target format (h264, 9:16): use -c copy
        3. If source needs resize: use -vf scale/crop with ultrafast preset
        4. Concatenate all clips using ffmpeg concat demuxer
        5. Add subtitles using drawtext filter (single final pass)
        """
```

**FFmpeg Command Strategy**:

```bash
# Step 1: Extract clip with stream copy (instant, no re-encode)
ffmpeg -ss {start} -to {end} -i {input} -c copy clip_{n}.mp4

# Step 2: If resize needed, use ultrafast preset
ffmpeg -ss {start} -to {end} -i {input} \
  -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2" \
  -preset ultrafast -crf 23 clip_{n}.mp4

# Step 3: Concat all clips
ffmpeg -f concat -safe 0 -i filelist.txt -c copy output_raw.mp4

# Step 4: Add subtitles (single pass over short video)
ffmpeg -i output_raw.mp4 \
  -vf "drawtext=text='...':fontsize=40:fontcolor=white:borderw=2:..." \
  -preset ultrafast -crf 23 output_final.mp4
```

**Performance Comparison (Biggest Single Optimization)**:

This is the **highest-impact change** in the entire architecture. Current moviepy editing
takes 60-120s for a 60s output video. FFmpeg stream copy reduces this to 3-10s.

| Operation | moviepy (current) | FFmpeg direct (new) | Speedup |
|-----------|-------------------|---------------------|---------|
| Clip extraction | Load full file into RAM, decode all frames | `ffmpeg -ss -to -c copy` (keyframe-accurate seek) | ~50x |
| Resize | Frame-by-frame PIL/numpy in Python | `-vf scale/pad` (native C, optional NVENC) | ~10x |
| Concat | `concatenate_videoclips()` re-decodes all | `-f concat -c copy` (zero-copy demux) | ~100x |
| Subtitle | `TextClip` + `CompositeVideoClip` (per-frame) | `drawtext` filter (single render pass) | ~20x |
| Encoding | `libx264 preset=medium` (full encode) | `-c copy` (no encode) or `preset=ultrafast` | 10-20x |
| **Total** | **60-120s** | **3-10s** | **10-20x** |

**Why stream copy works for Shorts**: YouTube Shorts are all h264/mp4, typically 720p or 1080p vertical.
Since yt-dlp downloads in the same format, most clips are codec-compatible for direct concatenation
without re-encoding. Only edge cases (different resolution/codec) need selective transcode.

**Fallback chain**:
1. Try `-c copy` for all clips (fastest, 1-3s)
2. If concat fails (codec mismatch): probe each clip, transcode only mismatched ones (`-preset ultrafast`, 2-5s each)
3. If all fail: full re-encode with `ultrafast` (5-10s total, still 6-12x faster than current)

### 3.4 `quick_script` (Streaming Script Generation)

**Changes to**: `src/shorts_maker/ai_processor/scriptwriter.py`

```python
def generate_script_streaming(
    self, summaries: list[str], keyword: str, on_token: Callable[[str], None] | None = None
) -> ShortsScript:
    """Generate script with streaming response for real-time SSE."""
    with self.client.messages.stream(
        model=self.model,
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        chunks = []
        for text in stream.text_stream:
            chunks.append(text)
            if on_token:
                on_token(text)
        raw = "".join(chunks)
    return self._parse_script(raw)
```

This allows real-time SSE emission of script tokens to the frontend.

### 3.5 Whisper Singleton

**Changes to**: `src/shorts_maker/video_downloader/subtitle.py`

```python
# Module-level singleton to avoid repeated model loading
_whisper_model_cache: dict[str, Any] = {}

class SubtitleExtractor:
    @property
    def model(self):
        if self.model_size not in _whisper_model_cache:
            logger.info("Loading Whisper model: %s", self.model_size)
            _whisper_model_cache[self.model_size] = whisper.load_model(self.model_size)
        return _whisper_model_cache[self.model_size]
```

This prevents model reload when multiple transcription tasks run in the same process.

---

## 4. New Pipeline Implementation

### 4.1 `remix_pipeline` Flow

**File**: `src/shorts_maker/workflows/remix_pipeline.py`

```python
@flow(name="remix-shorts-pipeline", log_prints=True)
async def remix_shorts(keyword: str, job_id: str, auto_upload: bool = False) -> dict:
    """Fast pipeline: reuse cached data, only process what's missing.

    Target: complete in under 60 seconds for cached keywords.
    """
    settings.ensure_dirs()

    try:
        # ── Phase 1: Parallel cache probe + search ──────────────────
        emit_step_update(job_id, "search", "검색", "running", progress=0)
        await _update_job_status(job_id, "searching")

        # Run cache probe and search in parallel
        cache_report, video_dicts = await asyncio.gather(
            probe_cache(keyword),
            _search_or_use_cache(keyword, job_id),
        )

        # Merge: prefer cache_report data, fill gaps from fresh search
        merged = _merge_cache_and_search(cache_report, video_dicts)
        await save_videos_to_db(merged.video_dicts, job_id)

        emit_shorts_collected(job_id, _format_collected(merged.video_dicts))
        emit_step_update(job_id, "search", "검색", "done")
        emit_log(job_id, f"Found {len(merged.video_dicts)} videos "
                         f"({len(merged.cached_ids)} cached)")

        # ── Phase 2: Smart download (only missing) ──────────────────
        to_download = merged.needs_download
        if to_download:
            emit_step_update(job_id, "download", "다운로드", "running", progress=0)
            emit_log(job_id, f"Downloading {len(to_download)}/{len(merged.video_ids)} "
                             f"missing videos...")
            await _update_job_status(job_id, "downloading")

            dl_futures = [
                download_if_missing.submit(merged.url_for(vid), vid)
                for vid in to_download
            ]
            # ... collect results with progress updates
        else:
            emit_log(job_id, "All videos already downloaded (cache hit)")

        emit_step_update(job_id, "download", "다운로드", "done")

        # ── Phase 3+4: Smart transcribe + summarize (only missing) ──
        to_transcribe = merged.needs_transcription
        to_summarize = merged.needs_summary

        if to_transcribe or to_summarize:
            emit_step_update(job_id, "summarize", "AI 요약", "running", progress=0)
            await _update_job_status(job_id, "processing")

            # Transcribe missing -> Summarize missing (streaming)
            # Same as current pipeline but only for missing items
            # ...
        else:
            emit_log(job_id, "All summaries available (cache hit)")

        # ── Phase 5: Quick script generation ────────────────────────
        emit_step_update(job_id, "summarize", "AI 요약", "running", progress=80)
        all_summaries = merged.get_all_summaries()  # cached + newly generated

        script_data = generate_script_streaming(
            all_summaries, keyword,
            on_token=lambda t: emit_log(job_id, f"[script] {t}"),
        )
        await save_script(script_data, job_id)
        emit_step_update(job_id, "summarize", "AI 요약", "done")

        # ── Phase 6: Fast FFmpeg edit ───────────────────────────────
        emit_step_update(job_id, "edit", "편집", "running", progress=0)
        await _update_job_status(job_id, "editing")

        all_files = merged.get_all_file_paths()
        edit_data = fast_edit_video(script_data, all_files, job_id)

        emit_edit_done(job_id, f"/api/jobs/{job_id}/preview")
        emit_step_update(job_id, "edit", "편집", "done")

        # ── DONE (from user's perspective) ─────────────────────────
        # Pipeline is "complete" once preview URL is available.
        # Upload runs in background, excluded from 1-minute SLA.
        await _update_job_status(job_id, "completed")
        emit_done(job_id)

        # ── Background Upload (fire-and-forget) ────────────────────
        if auto_upload:
            asyncio.create_task(
                _background_upload(job_id, edit_data, script_data)
            )
            # User sees "completed" immediately, upload status tracked separately

        return {
            "job_id": job_id,
            "status": "completed",
            "output_path": edit_data["output_path"],
            "preview_url": f"/api/jobs/{job_id}/preview",
            "cache_hit_ratio": merged.cache_hit_ratio,
            "total_time_sec": elapsed,
            "upload_status": "background" if auto_upload else "pending",
        }
    except Exception as exc:
        # ... same error handling ...


async def _background_upload(job_id: str, edit_data: dict, script_data: dict) -> None:
    """Upload to YouTube in background. Failures don't affect pipeline status."""
    try:
        emit_step_update(job_id, "upload", "업로드", "running", progress=0)
        upload_data = await asyncio.to_thread(
            upload_to_youtube,
            edit_data["output_path"],
            edit_data["thumbnail_path"],
            script_data,
        )
        await save_upload(upload_data, edit_data, job_id)
        emit_upload_done(job_id, upload_data["url"])
        emit_step_update(job_id, "upload", "업로드", "done")
    except Exception as exc:
        logger.exception("Background upload failed for job %s", job_id)
        emit_error(job_id, "upload", str(exc))
        # Mark upload as failed but don't change job status (already "completed")
        async with async_session() as session:
            obj = Upload(job_id=job_id, output_path=edit_data["output_path"],
                         status="failed")
            session.add(obj)
            await session.commit()
```

### 4.2 Cache Merge Strategy

```python
@dataclass
class MergedData:
    """Combines cache probe results with fresh search results."""
    video_ids: list[str]
    video_dicts: list[dict]
    cached_ids: set[str]
    file_paths: dict[str, str]       # video_id -> local path
    summaries: dict[str, str]        # video_id -> summary text
    transcripts: dict[str, str]      # video_id -> transcript text
    urls: dict[str, str]             # video_id -> youtube url

    @property
    def needs_download(self) -> list[str]:
        return [vid for vid in self.video_ids
                if vid not in self.file_paths
                or not Path(self.file_paths[vid]).exists()]

    @property
    def needs_transcription(self) -> list[str]:
        return [vid for vid in self.video_ids
                if vid not in self.transcripts
                and vid not in self.needs_download]  # can't transcribe if not downloaded

    @property
    def needs_summary(self) -> list[str]:
        return [vid for vid in self.video_ids
                if vid not in self.summaries
                and vid not in self.needs_transcription]  # can't summarize without transcript

    @property
    def cache_hit_ratio(self) -> float:
        total = len(self.video_ids) * 3  # download + transcribe + summarize
        hits = (len(self.file_paths) + len(self.transcripts) + len(self.summaries))
        return hits / total if total > 0 else 0.0
```

---

## 5. DB Schema Changes

### 5.1 Existing Schema (Sufficient for Core Cache-First)

The existing schema already supports the basic cache-first strategy:

- `videos.local_path` -- tracks downloaded file location
- `summaries.transcript` -- stores full transcript text
- `summaries.summary` -- stores AI summary text
- `search_cache` -- keyword-based search result cache

### 5.2 New: `asset_tags` Table (for Tag-Based Asset Search)

PM raised the need for an `asset_cache/` module that supports tag-based discovery of existing assets across past jobs. This requires a new join table:

```sql
CREATE TABLE IF NOT EXISTS asset_tags (
    id TEXT PRIMARY KEY,
    video_id TEXT NOT NULL REFERENCES videos(id),
    tag TEXT NOT NULL,           -- e.g. "cooking", "comedy", "dance"
    source TEXT NOT NULL,        -- "keyword" | "ai_generated" | "manual"
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_asset_tags_tag ON asset_tags(tag);
CREATE INDEX idx_asset_tags_video_id ON asset_tags(video_id);
```

**SQLAlchemy model** (added to `models.py`):

```python
class AssetTag(Base):
    __tablename__ = "asset_tags"
    __table_args__ = (
        Index("idx_asset_tags_tag", "tag"),
        Index("idx_asset_tags_video_id", "video_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    video_id: Mapped[str] = mapped_column(Text, ForeignKey("videos.id"), nullable=False)
    tag: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="keyword")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
```

**Tag population strategy**:
- On search: keyword itself becomes a tag for all returned videos (`source="keyword"`)
- On summarize: Claude extracts 3-5 topic tags from transcript (`source="ai_generated"`)
- Future: manual tagging from UI (`source="manual"`)

**Asset selection algorithm** (in `cache_probe.py`):

```python
async def find_reusable_assets(keyword: str, min_matches: int = 5) -> list[str]:
    """Find video_ids tagged with keyword or related tags.

    Priority order:
    1. Exact keyword match in asset_tags
    2. Videos from same search_cache keyword
    3. AI-generated tags matching keyword (fuzzy)

    Returns video_ids sorted by: tag_match_count desc, view_count desc
    """
```

### 5.3 Recommended Index Additions

```sql
-- Speed up cache probe queries
CREATE INDEX IF NOT EXISTS idx_summaries_video_id ON summaries(video_id);
CREATE INDEX IF NOT EXISTS idx_videos_local_path ON videos(local_path) WHERE local_path IS NOT NULL;
```

---

## 6. API Changes

### 6.1 New Endpoint

```
POST /api/jobs/remix
Body: { "keyword": "string", "auto_upload": bool }
```

Creates a job using `remix_shorts` flow instead of `create_shorts`.

### 6.2 SSE Event Additions

| Event | Data | Description |
|-------|------|-------------|
| `cache_report` | `{hit_ratio, cached_count, total_count}` | Emitted after Phase 1 |
| `script_token` | `{token: string}` | Emitted during streaming script generation |

Existing events (`step_update`, `log`, `shorts_collected`, `summary_done`, `edit_done`, `upload_done`, `error`, `done`) remain unchanged.

---

## 7. File Changes Summary

### New Files
| File | Purpose |
|------|---------|
| `src/shorts_maker/workflows/remix_pipeline.py` | New fast pipeline flow with background upload |
| `src/shorts_maker/workflows/cache_probe.py` | Cache probe logic + tag-based asset search |
| `src/shorts_maker/video_editor/fast_editor.py` | FFmpeg-direct editor with stream copy |
| `src/shorts_maker/asset_cache/__init__.py` | Tag-based asset discovery module |
| `src/shorts_maker/asset_cache/tagger.py` | Auto-tag videos from keywords + AI summaries |
| `src/shorts_maker/asset_cache/selector.py` | Smart asset selection algorithm (by tags + view_count) |

### Modified Files
| File | Changes |
|------|---------|
| `src/shorts_maker/models.py` | Add `AssetTag` model for tag-based asset search |
| `src/shorts_maker/video_downloader/downloader.py` | Add `download_if_missing()`, `_get_duration_from_file()` |
| `src/shorts_maker/video_downloader/subtitle.py` | Module-level Whisper model singleton |
| `src/shorts_maker/ai_processor/scriptwriter.py` | Add `generate_script_streaming()` |
| `src/shorts_maker/ai_processor/summarizer.py` | Extract topic tags during summarization |
| `src/shorts_maker/api/routes/jobs.py` | Add `POST /api/jobs/remix` endpoint |
| `src/shorts_maker/api/events.py` | Add `emit_cache_report()`, `emit_script_token()` |

### Unchanged Files
| File | Reason |
|------|--------|
| `src/shorts_maker/config.py` | No new settings needed |
| `src/shorts_maker/database.py` | No changes needed |
| `src/shorts_maker/youtube_searcher/client.py` | Existing 24h cache sufficient |
| `src/shorts_maker/workflows/pipeline.py` | Keep original pipeline as fallback |

---

## 8. Risk Analysis

| Risk | Impact | Mitigation |
|------|--------|------------|
| **Full cache miss exceeds 60s** | SLA breach (80-90s realistic) | Smart download selection (top 5), 20s timeout gate, skip slow downloads |
| FFmpeg stream copy fails on incompatible codecs | Edit fails | Fallback chain: copy -> selective transcode -> full ultrafast |
| Stale cache returns deleted YouTube videos | Download fails | Validate file existence, fallback to fresh search |
| Whisper singleton causes memory issues | OOM in long-running process | Configurable model unload after N minutes idle |
| Claude streaming parse failure | Script generation fails | Buffer full response, fallback to non-streaming parse |
| Concurrent jobs accessing same cache files | File corruption | Use file locks or atomic writes for downloads |
| Background upload fails silently | User unaware | SSE `upload_error` event + DB status="failed", UI shows retry button |
| Asset tag quality low | Poor cross-keyword reuse | Combine keyword tags + AI-generated tags, weight by frequency |

---

## 9. Testing Strategy

### Unit Tests
- `test_cache_probe.py`: Mock DB queries, verify CacheReport classification
- `test_fast_editor.py`: Mock FFmpeg subprocess, verify command construction
- `test_download_if_missing.py`: Test skip logic with existing/missing files

### Integration Tests
- `test_remix_pipeline_cached.py`: Pre-populate DB + files, verify <20s completion
- `test_remix_pipeline_partial.py`: Partial cache, verify only missing items processed
- `test_remix_pipeline_cold.py`: Empty cache, verify <60s completion

### Performance Benchmarks
- Metric: Total wall-clock time from `remix_shorts()` entry to return
- Target: <20s (full cache), <60s (cold start)
- CI gate: Fail if benchmark exceeds 90s

---

## 10. Migration Path

1. **Phase A**: Implement `cache_probe`, `download_if_missing`, Whisper singleton (no pipeline changes)
2. **Phase B**: Implement `FastShortsEditor` with FFmpeg direct calls (biggest impact: 60-120s -> 3-10s)
3. **Phase C**: Implement `remix_pipeline` with background upload, smart download selection, timeout gates
4. **Phase D**: Add `asset_cache/` module -- `AssetTag` model, tagger, selector
5. **Phase E**: Add API endpoint + frontend toggle between original/remix mode
6. **Phase F**: Performance testing + tuning

The original `create_shorts` pipeline remains available as a fallback. Users can choose "Remix" (fast, cache-first) or "Full" (original behavior) from the frontend.
