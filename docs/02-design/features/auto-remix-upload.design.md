# Design: auto-remix-upload

## 1. 아키텍처 다이어그램

```
[KeywordInput] ──onSubmit(params)──> [page.tsx]
                                         │
                                    useCreateJob()
                                         │
                                    apiClient.createRemixJob()
                                         │
                            POST /api/jobs/remix
                            { keyword, auto_upload }
                                         │
                                    [jobs.py]
                                  RemixJobRequest
                                         │
                              _run_remix_pipeline()
                                         │
                              [remix_pipeline.py]
                              Steps 1-6 (기존) + Step 7 (신규)
                                         │
                                    auto_upload=True?
                                   /              \
                                 Yes               No
                                  │                 │
                          YouTubeUploader       Upload(status="pending")
                          .upload()             (기존 동작 유지)
                                  │
                          Upload(status="uploaded",
                                 youtube_url=...)
                                  │
                          emit_upload_done(youtube_url)
                                         │
                                    ↓ SSE ↓
                                         │
                              [EventSource] ← [events.py]
                                         │
                              [job-store.ts]
                              youtubeUrl 저장
                                         │
                              [InlineProgressPanel]
                              YouTube URL 링크 표시
```

---

## 2. 현재 코드 분석 결과

### 이미 구현된 것 (변경 불필요)

| 모듈 | 상태 | 상세 |
|------|------|------|
| `Upload` 모델 (`models.py:95-109`) | 완전 | `youtube_id`, `output_path`, `status`, `privacy_status` 컬럼 모두 존재. 단, `youtube_url` 컬럼은 **없음** (youtube_id로 URL 조합 가능) |
| `emit_upload_done` (`events.py:113-118`) | 완전 | `emit_upload_done(job_id, youtube_url)` 시그니처 구현 완료 |
| `YouTubeUploader` (`uploader/upload.py`) | 완전 | `upload(video_path, UploadMetadata) -> UploadResult` 구현 완료. resumable upload, 3회 재시도 |
| `YouTubeAuth` (`uploader/auth.py`) | 완전 | OAuth2 인증 + 토큰 자동 갱신 |
| SSE `upload_done` 프론트엔드 타입 (`types/index.ts:37`) | 완전 | `{ type: "upload_done"; youtubeUrl: string }` 정의됨 |
| `job-store.ts` upload_done 핸들러 (`:53-55`) | 완전 | `youtubeUrl`을 JobData에 저장하는 reducer 구현됨 |
| `DEFAULT_STEPS` (`types/index.ts:112-118`) | 완전 | `"upload"` step 이미 포함됨 |

### 변경 필요한 것

| 모듈 | 변경 유형 | 상세 |
|------|---------|------|
| `remix_pipeline.py` | **수정** | Step 7 upload 로직 추가 |
| `jobs.py` | **수정** | `RemixJobRequest`에 `auto_upload` 필드 추가 |
| `models.py` | **수정** | `Upload`에 `youtube_url` 컬럼 추가 |
| `keyword-input.tsx` | **수정** | "자동 업로드" 체크박스 추가 |
| `types/index.ts` | **수정** | `JobParams`에 `autoUpload` 추가 |
| `api-client.ts` | **수정** | `createRemixJob` 메서드 추가 또는 기존 수정 |
| `use-create-job.ts` | **수정** | remix 엔드포인트 호출로 변경 |
| `inline-progress-panel.tsx` | **수정** | `youtubeUrl` 표시 UI 추가 |
| `page.tsx` | **수정** | `autoUpload` 파라미터 전달 |

---

## 3. 백엔드 변경 상세

### 3.1 `models.py` -- Upload 모델에 `youtube_url` 컬럼 추가

현재 `Upload` 모델(`models.py:95-109`)에는 `youtube_id`는 있으나 `youtube_url`은 없다.
Plan의 수용 기준에 "Upload DB 레코드에 `youtube_url` 정상 저장"이 명시되어 있으므로 추가한다.

```python
# models.py Upload 클래스 (Line 95-109)
# 추가할 컬럼:
youtube_url: Mapped[str | None] = mapped_column(Text)  # youtube_id 다음에 추가
```

변경 후 Upload 모델:
```python
class Upload(Base):
    __tablename__ = "uploads"
    __table_args__ = (Index("idx_uploads_job_id", "job_id"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    job_id: Mapped[str] = mapped_column(Text, ForeignKey("jobs.id"), nullable=False, unique=True)
    youtube_id: Mapped[str | None] = mapped_column(Text)
    youtube_url: Mapped[str | None] = mapped_column(Text)      # 신규
    output_path: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_path: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    privacy_status: Mapped[str] = mapped_column(Text, default="private")
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    job: Mapped["Job"] = relationship(back_populates="upload")
```

**주의**: SQLite이므로 마이그레이션 없이 테이블 재생성 또는 `ALTER TABLE uploads ADD COLUMN youtube_url TEXT;` 실행 필요. 개발 환경이므로 DB 재생성이 간단.

### 3.2 `remix_pipeline.py` -- Step 7 upload 추가

#### 3.2.1 REMIX_STEPS 확장 (Line 38-45)

```python
REMIX_STEPS = {
    "cache_lookup": "캐시 조회",
    "search": "빠른 검색",
    "download": "스마트 다운로드",
    "transcribe": "자막 추출",
    "script": "스크립트 생성",
    "edit": "빠른 편집",
    "upload": "YouTube 업로드",   # 신규
}
```

#### 3.2.2 함수 시그니처 변경 (Line 266)

```python
# Before:
@flow(name="remix-shorts-pipeline", log_prints=True)
async def remix_pipeline(job_id: str, keyword: str) -> dict:

# After:
@flow(name="remix-shorts-pipeline", log_prints=True)
async def remix_pipeline(job_id: str, keyword: str, auto_upload: bool = False) -> dict:
```

#### 3.2.3 import 추가 (Line 18-26)

```python
from shorts_maker.api.events import (
    emit_done,
    emit_edit_done,
    emit_error,
    emit_log,
    emit_shorts_collected,
    emit_step_update,
    emit_summary_done,
    emit_upload_done,       # 신규 추가
)
```

**참고**: `emit_upload_done`은 현재 import되어 있지 않다 (Line 18-26 확인). 추가 필요.

#### 3.2.4 Step 7 구현 (Line 496 이후, `await session.commit()` 다음)

기존 코드 (Line 488-496):
```python
# Save as pending upload (no upload in remix -- fire-and-forget later)
async with async_session() as session:
    obj = Upload(
        job_id=job_id,
        output_path=edit_data["output_path"],
        status="pending",
    )
    session.add(obj)
    await session.commit()
```

변경 후:
```python
# ── Step 7 (conditional): YouTube Upload ─────────────────────
if auto_upload:
    emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "running", progress=0)
    emit_log(job_id, "YouTube 업로드 시작...")
    await _update_job_status(job_id, "uploading")

    try:
        from shorts_maker.uploader.upload import UploadMetadata, YouTubeUploader

        uploader = YouTubeUploader()
        metadata = UploadMetadata(
            title=script_data["title"],
            description=script_data["description"],
            tags=script_data["tags"],
            privacy_status="private",
        )

        # upload()는 동기 함수 -> asyncio.to_thread로 래핑
        upload_result = await asyncio.to_thread(
            uploader.upload, edit_data["output_path"], metadata
        )

        # DB 업데이트: uploaded 상태 + youtube 정보
        async with async_session() as session:
            obj = Upload(
                job_id=job_id,
                output_path=edit_data["output_path"],
                youtube_id=upload_result.youtube_id,
                youtube_url=upload_result.url,
                status="uploaded",
                privacy_status=upload_result.privacy_status,
            )
            session.add(obj)
            await session.commit()

        emit_upload_done(job_id, upload_result.url)
        emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "done")
        emit_log(job_id, f"YouTube 업로드 완료: {upload_result.url}")

    except Exception as upload_exc:
        logger.warning("Upload failed for job %s: %s", job_id, upload_exc)

        # 업로드 실패해도 파이프라인은 성공 처리 (영상은 이미 편집 완료)
        async with async_session() as session:
            obj = Upload(
                job_id=job_id,
                output_path=edit_data["output_path"],
                status="failed",
            )
            session.add(obj)
            await session.commit()

        emit_error(job_id, "upload", str(upload_exc))
        emit_step_update(job_id, "upload", REMIX_STEPS["upload"], "error")
        emit_log(
            job_id,
            f"업로드 실패. 수동 업로드: /api/jobs/{job_id}/preview"
        )
else:
    # auto_upload=False: 기존 동작 유지 (pending 저장만)
    async with async_session() as session:
        obj = Upload(
            job_id=job_id,
            output_path=edit_data["output_path"],
            status="pending",
        )
        session.add(obj)
        await session.commit()
```

**핵심 설계 결정**:
- `YouTubeUploader.upload()`는 동기 함수 (Google API client 사용) -> `asyncio.to_thread()`로 래핑하여 이벤트루프 블로킹 방지
- 업로드 실패 시 `status="failed"` 저장 + `emit_error` 발행하되 **파이프라인은 중단하지 않음** (영상은 이미 편집 완료 상태이므로)
- 업로드 실패 시 preview URL로 수동 업로드 안내

#### 3.2.5 반환값에 youtube_url 추가

```python
return {
    "job_id": job_id,
    "status": "completed",
    "output_path": edit_data["output_path"],
    "youtube_url": upload_result.url if auto_upload else None,  # 신규
    "videos_found": len(video_dicts),
    "videos_downloaded": len(downloads),
    "summaries_generated": len(summaries),
    "cache_hit": cache_hit,
}
```

### 3.3 `jobs.py` -- RemixJobRequest 확장

#### 3.3.1 RemixJobRequest 변경 (Line 31-32)

```python
# Before:
class RemixJobRequest(BaseModel):
    keyword: str

# After:
class RemixJobRequest(BaseModel):
    keyword: str
    auto_upload: bool = False
```

#### 3.3.2 _run_remix_pipeline 변경 (Line 106-113)

```python
# Before:
async def _run_remix_pipeline(job_id: str, keyword: str) -> None:
    from shorts_maker.workflows.remix_pipeline import remix_pipeline
    try:
        await remix_pipeline(job_id=job_id, keyword=keyword)
    except Exception:
        logger.exception("Remix pipeline failed for job %s", job_id)

# After:
async def _run_remix_pipeline(job_id: str, keyword: str, auto_upload: bool = False) -> None:
    from shorts_maker.workflows.remix_pipeline import remix_pipeline
    try:
        await remix_pipeline(job_id=job_id, keyword=keyword, auto_upload=auto_upload)
    except Exception:
        logger.exception("Remix pipeline failed for job %s", job_id)
```

#### 3.3.3 create_remix_job 핸들러 변경 (Line 94)

```python
# Before:
asyncio.create_task(_run_remix_pipeline(job.id, req.keyword))

# After:
asyncio.create_task(_run_remix_pipeline(job.id, req.keyword, req.auto_upload))
```

---

## 4. 프론트엔드 변경 상세

### 4.1 `types/index.ts` -- JobParams 확장

```typescript
// Before (Line 53-60):
export interface JobParams {
  keyword: string;
  videoCount: number;
  language: string;
  maxDuration: number;
  sortBy: "relevance" | "date" | "viewCount";
  publishedWithin: "" | "week" | "month" | "year";
}

// After:
export interface JobParams {
  keyword: string;
  videoCount: number;
  language: string;
  maxDuration: number;
  sortBy: "relevance" | "date" | "viewCount";
  publishedWithin: "" | "week" | "month" | "year";
  autoUpload?: boolean;   // 신규 - 기본값 false
}
```

### 4.2 `api-client.ts` -- createRemixJob 메서드 추가

현재 `createJob`은 `POST /api/jobs` (시뮬레이션 파이프라인)을 호출한다.
auto-upload 기능은 remix 파이프라인에 추가되므로 `createRemixJob` 메서드를 추가한다.

```typescript
// api-client.ts에 추가 (apiClient 객체 내)
createRemixJob(params: JobParams): Promise<CreateJobResponse> {
  return request<CreateJobResponse>("/api/jobs/remix", {
    method: "POST",
    body: JSON.stringify({
      keyword: params.keyword,
      auto_upload: params.autoUpload ?? false,
    }),
  });
},
```

### 4.3 `keyword-input.tsx` -- 자동 업로드 체크박스 추가

#### 4.3.1 Zod schema 확장 (Line 19-26)

```typescript
const schema = z.object({
  keyword: z.string().min(1, "키워드를 입력해 주세요"),
  videoCount: z.number().int().min(1).max(20),
  language: z.string().min(1),
  maxDuration: z.number().int().min(15).max(180),
  sortBy: z.enum(["relevance", "date", "viewCount"]),
  publishedWithin: z.enum(["", "week", "month", "year"]),
  autoUpload: z.boolean(),   // 신규
});
```

#### 4.3.2 defaultValues 확장 (Line 47-54)

```typescript
defaultValues: {
  keyword: "",
  videoCount: 10,
  language: "ko",
  maxDuration: 60,
  sortBy: "date",
  publishedWithin: "month",
  autoUpload: false,   // 신규
},
```

#### 4.3.3 import 추가

```typescript
import { Checkbox } from "@/components/ui/checkbox";
import { Upload } from "lucide-react";  // 아이콘
```

#### 4.3.4 UI 추가 위치: Example chips 아래, 고급 옵션 토글 위 (Line 104-105 사이)

```tsx
{/* Auto Upload Toggle */}
<div className="flex items-center gap-2">
  <Checkbox
    id="autoUpload"
    checked={watch("autoUpload")}
    onCheckedChange={(checked) => setValue("autoUpload", checked === true)}
    disabled={isLoading}
  />
  <Label htmlFor="autoUpload" className="text-sm flex items-center gap-1.5 cursor-pointer">
    <Upload className="h-3.5 w-3.5" />
    편집 완료 후 YouTube에 자동 업로드 (private)
  </Label>
</div>
```

**주의**: `watch`를 useForm에서 추가로 destructure해야 함:
```typescript
const {
  register,
  handleSubmit,
  setValue,
  watch,   // 추가
  formState: { errors },
} = useForm<FormValues>({ ... });
```

### 4.4 `use-create-job.ts` -- remix 엔드포인트 호출

```typescript
// Before:
mutationFn: (params: JobParams) => apiClient.createJob(params),

// After:
mutationFn: (params: JobParams) => apiClient.createRemixJob(params),
```

**참고**: 기존 `createJob` (시뮬레이션)에서 `createRemixJob` (실제 파이프라인)으로 전환.
시뮬레이션 모드가 필요하면 환경변수로 분기하거나 별도 훅 유지 가능하나, Plan 기준으로 remix 파이프라인이 메인 플로우이므로 직접 전환한다.

### 4.5 `inline-progress-panel.tsx` -- YouTube URL 표시

현재 `InlineProgressPanel`은 `allDone` 시 "편집 영상 확인하기" 링크만 표시한다 (Line 30-38).
`youtubeUrl`이 있으면 YouTube 링크도 함께 표시해야 한다.

```tsx
// job-store에서 youtubeUrl도 가져오기:
const { steps, logs, youtubeUrl } = useJobStore((s) => s.getJob(jobId));

// allDone 블록 내 (Line 30-39)를 아래로 교체:
{allDone && (
  <div className="flex flex-col gap-3">
    {youtubeUrl && (
      <div className="rounded-xl border border-green-200 bg-green-50 dark:border-green-800 dark:bg-green-950 p-4 text-sm space-y-2">
        <p className="font-medium text-green-800 dark:text-green-200">
          YouTube 업로드 완료
        </p>
        <a
          href={youtubeUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="text-brand-from hover:underline break-all"
        >
          {youtubeUrl}
        </a>
      </div>
    )}
    <div className="flex justify-end">
      <Button asChild size="lg">
        <Link href={`/job/${jobId}/preview`}>
          편집 영상 확인하기
          <ArrowRight className="h-4 w-4" />
        </Link>
      </Button>
    </div>
  </div>
)}
```

### 4.6 `page.tsx` -- 변경 없음

현재 `page.tsx`는 `createJob`에 `JobParams`를 그대로 전달하므로 (`<KeywordInput onSubmit={createJob} />`), `autoUpload` 필드가 `JobParams`에 추가되면 자동으로 전달된다. 별도 수정 불필요.

---

## 5. SSE 이벤트 플로우

### auto_upload=true 시 이벤트 시퀀스

```
Timeline ──────────────────────────────────────────────────────>

Pipeline                          SSE Events
────────                          ──────────
Step 1: cache_probe        →  step_update(cache_lookup, running)
                           →  step_update(cache_lookup, done)

Step 2: fast_search        →  step_update(search, running)
                           →  shorts_collected(videos[])
                           →  step_update(search, done)

Step 3: smart_download     →  step_update(download, running)
                           →  step_update(download, done)

Step 4: transcribe+summary →  step_update(transcribe, running)
                           →  summary_done(videoId, summary) x N
                           →  step_update(transcribe, done)

Step 5: generate_script    →  step_update(script, running)
                           →  step_update(script, done)

Step 6: fast_edit          →  step_update(edit, running)
                           →  edit_done(previewUrl)
                           →  step_update(edit, done)

Step 7: upload (NEW)       →  step_update(upload, running)     ← 신규
                           →  upload_done(youtubeUrl)           ← 신규
                           →  step_update(upload, done)         ← 신규

                           →  done (sentinel, closes SSE)
```

### auto_upload=false 시 (기존 동작)

Step 7 이벤트가 발행되지 않음. upload step은 프론트엔드 `DEFAULT_STEPS`에 포함되어 있으므로 `"pending"` 상태로 남아 있게 됨.

### 업로드 실패 시

```
Step 7: upload (failed)    →  step_update(upload, running)
                           →  error("upload", errorMessage)
                           →  step_update(upload, error)
                           →  log("업로드 실패. 수동 업로드: /api/jobs/{id}/preview")
```

---

## 6. REMIX_STEPS vs DEFAULT_STEPS 매핑

현재 프론트엔드 `DEFAULT_STEPS`의 step id와 백엔드 `REMIX_STEPS`의 key가 **일치하지 않는 부분**이 있다:

| Frontend StepId | Frontend Label | Backend REMIX_STEPS key | Backend Label |
|----------------|----------------|------------------------|---------------|
| `search` | 검색 | `cache_lookup` + `search` | 캐시 조회 + 빠른 검색 |
| `download` | 다운로드 | `download` | 스마트 다운로드 |
| `summarize` | AI 요약 | `transcribe` | 자막 추출 |
| `edit` | 편집 | `edit` | 빠른 편집 |
| `upload` | 업로드 | `upload` (신규) | YouTube 업로드 |

백엔드가 `step_update`를 보낼 때 step id가 `cache_lookup`, `transcribe` 등을 사용하는데, 프론트엔드 `DEFAULT_STEPS`에는 이 id가 없다. 이 불일치는 **기존 이슈**이며, 이번 기능 범위 밖이다. `upload` step id는 양쪽 모두 일치하므로 이번 기능에서는 문제없다.

---

## 7. 구현 순서 (Do 단계 가이드)

### Phase 1: 백엔드 (의존성 순서)

1. **`models.py`** -- `Upload`에 `youtube_url` 컬럼 추가
   - DB 재생성 필요 (개발 환경): `rm data/shorts_maker.db` 후 재시작
2. **`remix_pipeline.py`** -- 3가지 변경:
   - `emit_upload_done` import 추가
   - `REMIX_STEPS`에 `"upload"` 추가
   - 함수 시그니처에 `auto_upload=False` 추가
   - Step 7 upload 로직 구현
3. **`jobs.py`** -- 2가지 변경:
   - `RemixJobRequest`에 `auto_upload: bool = False` 추가
   - `_run_remix_pipeline` 시그니처 + 호출부에 `auto_upload` 전달

### Phase 2: 프론트엔드 (의존성 순서)

4. **`types/index.ts`** -- `JobParams`에 `autoUpload?: boolean` 추가
5. **`api-client.ts`** -- `createRemixJob` 메서드 추가
6. **`use-create-job.ts`** -- `createRemixJob` 호출로 변경
7. **`keyword-input.tsx`** -- Zod schema + 체크박스 UI 추가
8. **`inline-progress-panel.tsx`** -- `youtubeUrl` 표시 UI 추가

### Phase 3: 테스트

9. 단위 테스트: `remix_pipeline` Step 7 (mock YouTubeUploader)
10. 통합 테스트: `auto_upload=true/false` 양쪽 시나리오

---

## 8. 수용 기준 (기술 상세)

| # | 기준 | 검증 방법 |
|---|------|---------|
| AC-1 | `auto_upload=true`로 remix job 생성 시 YouTube에 private으로 업로드됨 | `Upload.status == "uploaded"` AND `Upload.youtube_url IS NOT NULL` AND `Upload.privacy_status == "private"` |
| AC-2 | SSE로 `step_update(upload, running)` -> `upload_done(youtubeUrl)` -> `step_update(upload, done)` 이벤트 순서 발행 | SSE 이벤트 로그 확인 |
| AC-3 | 프론트엔드에 YouTube URL이 클릭 가능한 링크로 표시됨 | `InlineProgressPanel`에서 `youtubeUrl`이 `<a>` 태그로 렌더링 |
| AC-4 | 캐시 히트 시 전체 파이프라인 3분 내 완료 | 로그 타임스탬프 확인 (upload 단계 30-60s 포함) |
| AC-5 | 업로드 실패 시 `Upload.status == "failed"` + `emit_error("upload", ...)` + preview URL 안내 | 에러 시나리오 테스트 (invalid credentials) |
| AC-6 | `auto_upload=false` (기본값) 시 기존 동작과 완전 동일 | `Upload.status == "pending"`, upload step 이벤트 미발행 |
| AC-7 | `Upload` 레코드에 `youtube_id`, `youtube_url`, `status`, `privacy_status` 정상 저장 | DB 쿼리로 확인 |

---

## 9. 리스크 및 고려사항

### OAuth2 초기 인증
- 최초 실행 시 브라우저 OAuth2 인증 플로우가 필요 (`YouTubeAuth.get_credentials()` -> `flow.run_local_server()`)
- 서버 환경에서는 미리 토큰을 생성해두어야 함
- 토큰 만료 시 자동 갱신됨 (`creds.refresh(Request())`)

### 업로드 시간
- 60초 Shorts 기준 약 20-50MB -> 30-60초 소요 예상
- `asyncio.to_thread()`로 래핑하므로 이벤트루프 블로킹 없음

### 에러 격리
- 업로드 실패는 파이프라인 전체 실패로 이어지지 않음
- 편집된 영상은 로컬에 보존되므로 수동 업로드 가능

### 하위 호환
- `auto_upload` 기본값이 `False`이므로 기존 API 호출은 동작 변경 없음
- `RemixJobRequest`에 `auto_upload` 없이 요청해도 Pydantic default로 `False` 적용

---

## 10. 변경 파일 요약

| 파일 | 변경 라인 수 (예상) | 핵심 변경 |
|------|-----------------|---------|
| `src/shorts_maker/models.py` | +1 | `youtube_url` 컬럼 추가 |
| `src/shorts_maker/workflows/remix_pipeline.py` | +45 | Step 7 upload 로직, import, REMIX_STEPS |
| `src/shorts_maker/api/routes/jobs.py` | +4 | `auto_upload` 파라미터 전파 |
| `src/frontend/types/index.ts` | +1 | `autoUpload` 필드 |
| `src/frontend/lib/api-client.ts` | +8 | `createRemixJob` 메서드 |
| `src/frontend/hooks/use-create-job.ts` | +1 (수정) | remix 엔드포인트 호출 |
| `src/frontend/components/keyword-input.tsx` | +15 | 체크박스 UI + schema |
| `src/frontend/components/inline-progress-panel.tsx` | +15 | YouTube URL 표시 |
