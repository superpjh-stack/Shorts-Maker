# Plan: auto-remix-upload

## 개요

Making-Shorts의 remix 파이프라인에 YouTube 자동 업로드 기능을 추가한다.
현재 편집 완료 후 `Upload(status="pending")`으로만 저장되고 실제 업로드가 수행되지 않는 갭을 해소하여,
키워드 입력 → 영상 생성 → YouTube 업로드까지 하나의 흐름으로 완성한다.

---

## 현재 상태 분석

### remix_pipeline 기존 단계 (6단계)

| 단계 | Task | 설명 |
|------|------|------|
| 1 | `cache_probe_task` | DB에서 기존 transcript/summary 재활용 |
| 2 | `fast_search` | YouTube API 검색 (24h 캐시 히트 시 skip) |
| 3 | `smart_download` | 이미 다운로드된 파일 재사용, 최대 5개 병렬 |
| 4 | `cached_transcribe` + `summarize_video` | Whisper 자막 추출 + Claude API 요약 (병렬) |
| 5 | `generate_script_streaming` | Claude API 스크립트 생성 (streaming) |
| 6 | `fast_edit_task` | FFmpeg stream copy 편집 (9:16, ~60s) |

### Upload 미구현 갭

`remix_pipeline.py` Step 6 완료 후 (라인 489-496):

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

- `Upload` 레코드를 `status="pending"`으로만 저장하고 실제 YouTube 업로드를 수행하지 않음
- `YouTubeUploader` 클래스(`uploader/upload.py`)는 완전히 구현되어 있으나 파이프라인에서 호출되지 않음
- API(`jobs.py`)의 `RemixJobRequest`에 `auto_upload` 파라미터 없음
- 프론트엔드(`page.tsx`)의 `KeywordInput`에 업로드 옵션 UI 없음
- SSE 이벤트 중 `upload_done`은 정의되어 있으나 remix pipeline에서 발행하지 않음

### 업로더 모듈 현황 (`uploader/upload.py`)

`YouTubeUploader.upload()` 메서드 완전 구현:
- OAuth2 인증 (`YouTubeAuth`)
- resumable upload (256KB 청크)
- MAX_RETRIES = 3 재시도 로직
- 기본 `privacy_status = "private"`
- `UploadResult` 반환: `youtube_id`, `url`, `privacy_status`

---

## 목표

- 키워드 입력 + "자동 업로드" 옵션 선택 시 5분 내 YouTube까지 완료
- 캐시 히트 시 2-3분 목표
- DB에 저장된 기존 summaries 재활용 (기존 remix 로직 유지)
- YouTube 자동 업로드 기본값: private
- 업로드 진행상황 SSE로 실시간 표시
- `auto_upload=false`(기본) 시 기존 동작 유지 (하위 호환)

---

## 사용자 스토리

**AS A** 콘텐츠 크리에이터,
**WHEN** 키워드를 입력하고 "자동 업로드" 옵션을 선택한 뒤 제출하면,
**THEN** 5분 내에 편집된 Shorts 영상이 내 YouTube 채널에 private으로 업로드되고,
화면에 YouTube URL이 표시된다.

**AS A** 사용자,
**WHEN** 업로드 중 오류가 발생하면,
**THEN** 에러 메시지와 함께 수동 업로드 안내(preview URL)를 받는다.

---

## 변경 범위

### 백엔드

#### 1. `remix_pipeline.py` — Step 7 추가

- 함수 시그니처 변경: `remix_pipeline(job_id, keyword, auto_upload=False)`
- `REMIX_STEPS`에 `"upload": "YouTube 업로드"` 항목 추가
- Step 6 완료 후 `auto_upload=True`이면 Step 7 실행:
  - `emit_step_update(job_id, "upload", ..., "running")`
  - `YouTubeUploader().upload(output_path, metadata)` 호출
  - `Upload` 레코드 `status="uploaded"`, `youtube_url` 저장
  - `emit_upload_done(job_id, youtube_url)` 발행
  - `emit_step_update(job_id, "upload", ..., "done")`
- `auto_upload=False`이면 기존 동작 유지 (`status="pending"`)
- 업로드 실패 시 `status="failed"` 저장, `emit_error` 발행 후 계속 진행 (파이프라인 중단 없음)

#### 2. `api/routes/jobs.py` — `RemixJobRequest` 확장

```python
class RemixJobRequest(BaseModel):
    keyword: str
    auto_upload: bool = False
```

- `_run_remix_pipeline(job_id, keyword, auto_upload)` 시그니처 변경
- `remix_pipeline` 호출 시 `auto_upload` 전달

#### 3. `models.py` — `Upload` 모델 확인

- `youtube_url` 컬럼 존재 여부 확인 및 없으면 추가
- `status` Enum 값에 `"uploaded"`, `"failed"` 포함 확인

#### 4. `api/events.py` — `emit_upload_done` 확인

- `upload_done` 이벤트 이미 정의되어 있으나 실제 호출 코드 추가 필요

### 프론트엔드

#### 1. `hooks/use-create-job.ts` (또는 관련 타입 파일)

```typescript
interface RemixJobParams {
  keyword: string;
  autoUpload?: boolean;  // 추가
}
```

#### 2. `components/keyword-input.tsx`

- "자동 업로드" 체크박스/토글 UI 추가
- `onSubmit(keyword, { autoUpload })` 형태로 콜백 변경

#### 3. 진행 단계 표시 컴포넌트

- `InlineProgressPanel` 또는 step indicator에 "업로드" 단계 추가
- `upload_done` SSE 이벤트 수신 시 YouTube URL 링크 표시

#### 4. `page.tsx`

- `KeywordInput`의 `onSubmit` 핸들러에서 `autoUpload` 값 전달

---

## 타임라인 추정 (5분 목표)

| 단계 | 캐시 히트 | 콜드 스타트 |
|------|---------|------------|
| 캐시 조회 | 0-2s | 0-2s |
| 검색 | 0s (캐시) | 5-15s |
| 다운로드 | 0s (캐시) | 0-20s |
| 자막+요약 | 0s (캐시) | 10-30s |
| 스크립트 | 5-10s | 5-10s |
| 편집 | 10-15s | 10-15s |
| **업로드** | 30-60s | 30-60s |
| **합계** | **~1.5분** | **~2.5분** |

업로드 시간은 영상 파일 크기 및 네트워크 환경에 따라 달라질 수 있음.
60초 Shorts 기준 약 20-50MB 예상 → 일반 가정용 인터넷에서 30-60초 내 완료 가능.

---

## 수용 기준 (Acceptance Criteria)

- [ ] "자동 업로드" 옵션 선택 시 편집 완료 후 자동으로 YouTube 업로드
- [ ] 업로드 진행상황 SSE로 실시간 표시 (`step_update` + `upload_done` 이벤트)
- [ ] 업로드 완료 시 YouTube URL 반환 및 프론트엔드에 링크로 표시
- [ ] 캐시 히트 시 3분 내 전체 완료 (업로드 포함)
- [ ] 업로드 실패 시 에러 처리 + preview URL로 수동 업로드 안내
- [ ] 기본값: private 업로드 (`privacy_status="private"`)
- [ ] `auto_upload=false`(기본값) 시 기존 remix 동작과 완전 동일 (하위 호환)
- [ ] Upload DB 레코드에 `youtube_url`, 최종 `status` 정상 저장

---

## 의존성 및 전제 조건

- `YOUTUBE_CLIENT_SECRETS_PATH` 환경변수 설정 필요 (OAuth2 인증)
- 초기 실행 시 브라우저 OAuth2 인증 흐름 1회 필요 (이후 토큰 자동 갱신)
- `YouTubeAuth` 및 `YouTubeUploader` 모듈 이미 구현 완료
- `emit_upload_done` SSE 이벤트 이미 프론트엔드 타입에 정의되어 있을 것으로 예상 (확인 필요)

---

## 관련 파일

| 파일 | 변경 유형 |
|------|---------|
| `src/shorts_maker/workflows/remix_pipeline.py` | 수정 (Step 7 추가) |
| `src/shorts_maker/api/routes/jobs.py` | 수정 (파라미터 추가) |
| `src/shorts_maker/models.py` | 확인/수정 (youtube_url 컬럼) |
| `src/shorts_maker/api/events.py` | 확인 (emit_upload_done) |
| `src/frontend/src/components/keyword-input.tsx` | 수정 (토글 UI) |
| `src/frontend/src/hooks/use-create-job.ts` | 수정 (파라미터 타입) |
| `src/frontend/src/components/inline-progress-panel.tsx` | 수정 (업로드 단계 표시) |
| `src/frontend/src/app/page.tsx` | 수정 (autoUpload 전달) |
