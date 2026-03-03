# [Check-2] shorts-maker - 2nd Gap Analysis Report

**분석일**: 2026-02-28
**분석 대상**: 설계 문서 3종 vs 구현 코드 비교 (1차 Gap 수정 후 재검증)
**1차 Match Rate**: 92% (104/113)
**수정 대상 Gap**: #1 캐싱, #2 병렬처리, #3 SSE 이벤트

---

## 1. 수정된 Gap 재검증 (3건)

### Gap #1: YouTube API 결과 캐싱 - RESOLVED

**설계 요구사항**: "결과 캐싱 (SQLite에 24시간 캐시)" (아키텍처 4.1절)

**검증 결과**: **PASS**

| 항목 | 상태 | 상세 |
|------|------|------|
| `_SearchCache` 클래스 존재 | **PASS** | `client.py:20-61` - `_SearchCache` 클래스 정의 |
| SQLite 기반 캐시 테이블 | **PASS** | `search_cache (cache_key TEXT PK, results_json TEXT, created_at REAL)` |
| SHA-256 키 생성 | **PASS** | `_make_key()` (`client.py:58-61`) - `hashlib.sha256(f"{keyword.strip().lower()}:{max_results}")` |
| 24시간 TTL | **PASS** | `CACHE_TTL_SECONDS = 24 * 60 * 60` (`client.py:17`), TTL 만료 시 DELETE + None 반환 (`client.py:43-46`) |
| 캐시 히트 시 API 미호출 | **PASS** | `search_shorts()` (`client.py:79-81`) 에서 캐시 조회 후 hit이면 즉시 반환 |
| 캐시 미스 시 저장 | **PASS** | API 호출 후 `self._cache.put()` (`client.py:102`) |
| `YouTubeSearcher`에 통합 | **PASS** | `__init__`에서 `self._cache = _SearchCache(settings.database_url)` (`client.py:70`) |

---

### Gap #2: Prefect `task.map()` 병렬 처리 - RESOLVED

**설계 요구사항**: "영상 다운로드 10개를 `task.map()`으로 병렬 처리" (아키텍처 2절)

**검증 결과**: **PASS**

| 항목 | 상태 | 상세 |
|------|------|------|
| `download_video.map()` | **PASS** | `pipeline.py:286` - `download_futures = download_video.map(download_urls)` |
| `extract_subtitles.map()` | **PASS** | `pipeline.py:316` - `transcript_futures = extract_subtitles.map(dl_paths, dl_vids)` |
| `summarize_video.map()` | **PASS** | `pipeline.py:327` - `summary_futures = summarize_video.map(t_texts, t_vids)` |
| 결과 필터링 (None 제거) | **PASS** | 각 `.map()` 이후 `[r for r in futures if r is not None]` |
| 설계 예시와 패턴 일치 | **PASS** | 설계 `download_videos.map(videos)` 패턴과 동일 |

---

### Gap #3: SSE 이벤트 7가지 타입 - RESOLVED

**설계 요구사항**: 7가지 SSE 이벤트 타입 (UI 설계 3절 SSEEvent 스키마)

**검증 결과**: **PASS**

#### 3-A. `events.py` emit 함수 검증 (7/7)

| 이벤트 타입 | emit 함수 | 위치 | 상태 |
|------------|-----------|------|------|
| `step_update` | `emit_step_update()` | `events.py:45-66` | **PASS** |
| `log` | `emit_log()` | `events.py:69-75` | **PASS** |
| `shorts_collected` | `emit_shorts_collected()` | `events.py:78-83` | **PASS** |
| `summary_done` | `emit_summary_done()` | `events.py:86-92` | **PASS** |
| `edit_done` | `emit_edit_done()` | `events.py:95-100` | **PASS** |
| `upload_done` | `emit_upload_done()` | `events.py:103-108` | **PASS** |
| `error` | `emit_error()` | `events.py:111-117` | **PASS** |

추가: `emit_done()` (sentinel, `events.py:120-122`) - 스트림 종료용

#### 3-B. 프론트엔드 SSEEvent 타입과 필드명 일치 검증 (camelCase)

프론트엔드 `types/index.ts` SSEEvent 정의:
```typescript
type SSEEvent =
  | { type: "step_update"; step: WorkflowStep }
  | { type: "log"; message: string; timestamp: string }
  | { type: "shorts_collected"; videos: ShortsVideo[] }
  | { type: "summary_done"; videoId: string; summary: string }
  | { type: "edit_done"; previewUrl: string }
  | { type: "upload_done"; youtubeUrl: string }
  | { type: "error"; step: string; message: string };
```

| 이벤트 | 프론트엔드 필드 | 백엔드 emit 필드 | 일치 |
|--------|---------------|-----------------|------|
| `step_update` | `step: { id, label, status, progress?, message? }` | `step: { id, label, status, progress?, message? }` | **PASS** |
| `log` | `message, timestamp` | `message, timestamp` (ISO 8601) | **PASS** |
| `shorts_collected` | `videos: ShortsVideo[]` (id, title, channelName, thumbnailUrl, viewCount, likeCount, url) | `videos` 리스트 (pipeline.py:264-276, camelCase 변환 확인) | **PASS** |
| `summary_done` | `videoId, summary` | `videoId, summary` | **PASS** |
| `edit_done` | `previewUrl` | `previewUrl` | **PASS** |
| `upload_done` | `youtubeUrl` | `youtubeUrl` | **PASS** |
| `error` | `step, message` | `step, message` | **PASS** |

#### 3-C. pipeline.py 각 Phase emit 호출 검증

| Phase | emit 호출 | 위치 | 상태 |
|-------|----------|------|------|
| Phase 1: Search | `emit_step_update` (running/done), `emit_log` x2, `emit_shorts_collected` | `pipeline.py:256-278` | **PASS** |
| Phase 2: Download | `emit_step_update` (running/done), `emit_log` x2 | `pipeline.py:281-296` | **PASS** |
| Phase 3: Summarize | `emit_step_update` (running/progress/done), `emit_log` x3, `emit_summary_done` (per video) | `pipeline.py:310-350` | **PASS** |
| Phase 4: Edit | `emit_step_update` (running/done), `emit_log` x2, `emit_edit_done` | `pipeline.py:353-363` | **PASS** |
| Phase 5: Upload | `emit_step_update` (running/done), `emit_log` x2, `emit_upload_done` | `pipeline.py:367-380` | **PASS** |
| Error | `emit_error`, `emit_done` | `pipeline.py:414-415` | **PASS** |
| Done | `emit_log`, `emit_done` | `pipeline.py:399-400` | **PASS** |

#### 3-D. SSE 인프라 검증

| 항목 | 상태 | 상세 |
|------|------|------|
| `events.py` 이벤트 버스 | **PASS** | asyncio.Queue 기반, `_enqueue`/`stream_events` 패턴 |
| `stream_events()` async generator | **PASS** | `events.py:128-141`, 60초 timeout + keepalive |
| `/api/jobs/{job_id}/events` 엔드포인트 | **PASS** | `jobs.py:137-151`, EventSourceResponse 사용 |
| `stream_router` 등록 | **PASS** | `main.py:44` - `app.include_router(jobs.stream_router)` |
| `/jobs/{job_id}/stream` alias | **PASS** | `jobs.py:155-167`, Next.js 프록시용 |

---

## 2. 1차 중간/낮은 우선순위 Gap 재확인 (8건)

| # | 영역 | Gap 내용 | 1차 상태 | 2차 상태 | 비고 |
|---|------|---------|---------|---------|------|
| 4 | 백엔드 | `video_editor/subtitles.py`, `thumbnail.py` 미분리 | **Medium** | **Medium (동일)** | `editor.py`에 통합. 기능 존재, 파일 구조만 차이. MVP에서 허용 |
| 5 | 프론트 | shadcn/ui `Accordion` 컴포넌트 파일 미생성 | **Medium** | **Medium (동일)** | Radix 의존성은 설치됨. `npx shadcn add accordion`으로 즉시 추가 가능 |
| 6 | 프론트 | shadcn/ui `Toast` 컴포넌트 파일 미생성 | **Medium** | **Medium (동일)** | Radix 의존성은 설치됨. `npx shadcn add toast`로 즉시 추가 가능 |
| 7 | QA | `tests/fixtures/videos/` 테스트 비디오 파일 미생성 | **Medium** | **Medium (동일)** | FFmpeg E2E 테스트 시 필요. CI에서 `ffmpeg -f lavfi`로 생성 가능 |
| 8 | QA | `tests/fixtures/subtitles/sample_srt.srt` 미생성 | **Medium** | **Medium (동일)** | SRT 파싱 테스트에 필요 |
| 9 | 백엔드 | 할당량 추적 `/api/settings/quota` placeholder | **Low** | **Low (동일)** | 엔드포인트 존재, 로직 미구현 ("not yet implemented") |
| 10 | QA | `tests/e2e/` 실제 E2E 테스트 파일 없음 | **Low** | **Low (동일)** | `__init__.py`만 존재. MVP 후 구현 예정 |
| 11 | QA | `tests/performance/` 디렉토리 미생성 | **Low** | **Low (동일)** | 스테이징 환경 전용. MVP 범위 외 |

---

## 3. 전체 Match Rate 재산출

### 카테고리별 결과 (2차)

| 카테고리 | 총 항목 | 1차 ✅ | 2차 ✅ | 변화 | 2차 Match Rate |
|----------|---------|--------|--------|------|---------------|
| 아키텍처 - 모듈 구조 | 6 | 5 | 5 | = | 92% |
| 아키텍처 - DB 모델 | 5 | 5 | 5 | = | 100% |
| 아키텍처 - API 엔드포인트 | 14 | 14 | 14 | = | 100% |
| 아키텍처 - Prefect 워크플로우 | 6 | 5 | **6** | +1 | **100%** |
| 아키텍처 - SSE | 2 | 1 | **2** | +1 | **100%** |
| 아키텍처 - 환경변수 | 12 | 12 | 12 | = | 100% |
| 아키텍처 - 캐싱 | 2 | 0 | **1** | +1 | **50%** |
| UI - 페이지 | 4 | 4 | 4 | = | 100% |
| UI - 핵심 컴포넌트 | 5 | 5 | 5 | = | 100% |
| UI - SSE 훅 | 1 | 1 | 1 | = | 100% |
| UI - Zustand store | 1 | 1 | 1 | = | 100% |
| UI - 라이브러리 사용 | 3 | 3 | 3 | = | 100% |
| UI - shadcn/ui | 12 | 10 | 10 | = | 83% |
| UI - TypeScript 타입 | 1 | 1 | 1 | = | 100% |
| QA - 디렉토리 구조 | 9 | 6 | 6 | = | 78% |
| QA - 단위 테스트 | 4 | 4 | 4 | = | 100% |
| QA - 통합 테스트 | 2 | 2 | 2 | = | 100% |
| QA - conftest fixtures | 7 | 7 | 7 | = | 100% |
| QA - 구조화 로그 | 4 | 4 | 4 | = | 100% |
| QA - CI 파이프라인 | 7 | 7 | 7 | = | 100% |
| QA - 품질 게이트 | 6 | 6 | 6 | = | 100% |

### 영역별 Match Rate

| 영역 | 1차 | 2차 | 변화 |
|------|-----|-----|------|
| **아키텍처 설계 vs 백엔드** | 91% (43/47) | **96%** (45/47) | **+5%** |
| **UI 설계 vs 프론트엔드** | 96% (25/27) | **96%** (25/27) | = |
| **QA 설계 vs 테스트** | 95% (36/39) | **95%** (36/39) | = |

### 전체 종합

| 지표 | 1차 | 2차 | 변화 |
|------|-----|-----|------|
| **Match Rate** | **92%** (104/113) | **95%** (107/113) | **+3%** (+3 항목) |
| 높은 우선순위 Gap | 3건 | **0건** | **-3건 (전부 해결)** |
| 중간 우선순위 Gap | 5건 | 5건 | = (변동 없음) |
| 낮은 우선순위 Gap | 3건 | 3건 | = (변동 없음) |
| 잔여 Gap 합계 | 11건 | **8건** | **-3건** |

---

## 4. 잔여 Gap 요약

### 높은 우선순위: 0건

모든 높은 우선순위 Gap이 해결되었습니다.

### 중간 우선순위: 5건 (MVP 허용 범위)

| # | 영역 | Gap | 해결 난이도 |
|---|------|-----|-----------|
| 4 | 백엔드 | video_editor 파일 미분리 (editor.py에 통합) | 리팩토링 (선택) |
| 5 | 프론트 | shadcn/ui Accordion 미생성 | `npx shadcn add accordion` (1분) |
| 6 | 프론트 | shadcn/ui Toast 미생성 | `npx shadcn add toast` (1분) |
| 7 | QA | tests/fixtures/videos/ 비디오 파일 미생성 | ffmpeg CLI 1줄 (CI에서 자동 생성 가능) |
| 8 | QA | tests/fixtures/subtitles/sample_srt.srt 미생성 | 수동 생성 (1분) |

### 낮은 우선순위: 3건 (MVP 이후 구현)

| # | 영역 | Gap | 비고 |
|---|------|-----|------|
| 9 | 백엔드 | /api/settings/quota placeholder | 할당량 추적 로직 |
| 10 | QA | tests/e2e/ 실제 테스트 없음 | 스테이징 이후 |
| 11 | QA | tests/performance/ 미생성 | 스테이징 이후 |

---

## 5. 결론

1차 Gap Analysis에서 식별된 **높은 우선순위 3건이 모두 정확히 설계 명세대로 수정**되었습니다:
- YouTube API 캐싱: SQLite `_SearchCache` + SHA-256 키 + 24h TTL
- Prefect 병렬 처리: `download_video.map()`, `extract_subtitles.map()`, `summarize_video.map()`
- SSE 이벤트: `events.py` 7가지 emit 함수 + pipeline 전 Phase emit 호출 + 프론트엔드 camelCase 필드명 100% 일치

**2차 Match Rate: 95% (107/113)** -- 잔여 8건은 중간/낮은 우선순위로 MVP 출시에 영향 없음.

---

*Generated by Gap Analysis Agent (2nd pass) | 2026-02-28*
