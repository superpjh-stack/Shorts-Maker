# [Plan] Shorts 1분 스프린트 — 기존 Shorts 리믹스 전략

**작성일**: 2026-02-28
**팀**: shorts-sprint
**상태**: Draft v1.0

---

## 1. 배경 및 목표 변경

### 1.1 기존 목표 (MVP)
- 키워드 입력 → 업로드 완료: **15분 이내**
- 전략: YouTube 검색 → 새 영상 다운로드 → Whisper 자막 → Claude 요약 → FFmpeg 편집

### 1.2 새 목표 (1분 스프린트)
- 키워드 입력 → 업로드 완료: **1분 이내**
- 전략: **기존에 수집·처리된 Shorts 자산을 재조합**하여 새 테마의 Shorts를 즉시 생성

### 1.3 핵심 전략 전환

| 항목 | 기존 접근 | 신규 접근 |
|------|---------|---------|
| 소스 영상 | YouTube에서 매번 새로 검색·다운로드 | 이미 로컬에 저장된 Shorts 재활용 |
| 자막/요약 | 매번 Whisper + Claude 재처리 | 기존 AI 요약 캐시에서 즉시 조회 |
| 편집 | Re-encode (느림) | 스트림 복사 (Copy-mode, 빠름) |
| 스크립트 | 없거나 매번 생성 | 새 테마에 맞게 기존 요약 재조합 |

---

## 2. 현재 병목 분석

### 2.1 기존 파이프라인 단계별 소요시간 (추정)

| # | 단계 | 현재 방식 | 예상 시간 | 병목 여부 |
|---|------|---------|---------|---------|
| 1 | YouTube 검색 | Data API v3 호출 | 3~5초 | 낮음 |
| 2 | 영상 다운로드 (10개) | yt-dlp 순차 처리 | **4~8분** | **최대 병목** |
| 3 | Whisper 자막 추출 (10개) | CPU 순차 처리 | **3~6분** | **주요 병목** |
| 4 | Claude AI 요약 (10개) | API 순차 호출 | **1~3분** | 중간 병목 |
| 5 | 스크립트 통합 생성 | Claude API 1회 | 10~20초 | 낮음 |
| 6 | FFmpeg 편집 (re-encode) | 1080x1920, 60초 | **1~2분** | 중간 |
| 7 | YouTube 업로드 | Resumable Upload | 30~90초 | 네트워크 의존 |
| **합계** | | | **10~22분** | |

### 2.2 1분 달성을 위한 삭감 전략

```
병목 #1: 다운로드 (4~8분)
  → 삭감: 이미 다운로드된 영상 재사용 → 0초

병목 #2: Whisper 자막 추출 (3~6분)
  → 삭감: 기존 추출 결과 캐시 재사용 → 0초

병목 #3: Claude 요약 (1~3분)
  → 삭감: 기존 요약 캐시 재사용 → 0초
  → 단, 새 통합 스크립트 생성만 필요 (10~15초)

병목 #4: FFmpeg 편집 (1~2분)
  → 삭감: Re-encode → Stream Copy (-c copy) → 5~15초

잔여: 검색(캐시 히트) + 스크립트 생성 + 편집 + 업로드
  → 목표: 31~60초
```

---

## 3. "기존 Shorts 리믹스" 전략 정의

### 3.1 핵심 개념

기존 파이프라인은 **수집(Collect) → 처리(Process) → 생성(Generate)**의 3단계를 항상 순서대로 실행한다.
새 전략은 이를 분리하여, 수집·처리는 백그라운드에서 점진적으로 축적하고, **생성 단계만 실시간으로 실행**한다.

```
[축적 단계] (백그라운드, 비실시간)
YouTube 검색 → 다운로드 → Whisper 자막 → Claude 요약 → SQLite 저장

[생성 단계] (사용자 요청 시, 실시간 60초 이내)
새 키워드/테마 입력
  → 기존 영상 자산 검색 (SQLite 조회, <1초)
  → 관련 요약 캐시 선택 (<1초)
  → Claude로 새 통합 스크립트 생성 (10~15초)
  → FFmpeg Stream Copy 편집 (5~15초)
  → YouTube 업로드 (30~60초)
```

### 3.2 영상 자산 재활용 기준

기존 다운로드된 영상은 다음 메타데이터를 기준으로 새 테마에 매칭한다:

1. **키워드 태그**: 각 영상 저장 시 태그 목록 보존
2. **AI 요약 임베딩**: Claude 요약 텍스트를 기반으로 의미 유사도 조회
3. **영상 길이 / 화질**: 9:16 비율, 30~60초 우선
4. **조회수 / 인기도**: 높은 조회수 영상 우선 선택

### 3.3 AI 요약 캐시 재활용 전략

```
SQLite 캐시 구조 (기존 videos 테이블 확장):
  - video_id: YouTube 영상 ID
  - local_path: 다운로드 파일 경로
  - subtitle_path: Whisper 자막 파일 경로
  - ai_summary: Claude 요약 텍스트 (JSON)
  - ai_tags: 추출된 주제 태그 목록
  - cached_at: 캐시 생성 시각
  - reuse_count: 재사용 횟수 (인기 자산 우선순위용)
```

기존 ai_processor 모듈의 요약 결과를 그대로 재사용하되, 새 키워드에 맞는 **통합 스크립트만** Claude로 재생성한다.

### 3.4 새 키워드에 맞는 조합 알고리즘

```
입력: 새 키워드/테마 (예: "고양이 먹이")
출력: 최적 클립 선택 리스트 + 새 스크립트

1. SQLite에서 태그 매칭 영상 조회
   SELECT * FROM videos WHERE ai_tags LIKE '%고양이%'

2. 결과가 부족한 경우 (< 5개):
   → YouTube API 검색 + 다운로드 (캐시 미스 경로)

3. 결과가 충분한 경우 (≥ 5개):
   → 조회수 / 재사용 횟수 기준 정렬
   → 상위 5~10개 클립 선택

4. 선택된 클립의 기존 ai_summary를 컨텍스트로:
   → Claude에게 새 테마("고양이 먹이")에 맞는 통합 스크립트 생성 요청
   → 각 클립의 사용 구간(start_sec, end_sec) 포함

5. FFmpeg Stream Copy로 클립 이어붙이기
```

---

## 4. 새 KPI (성공 지표)

### 4.1 캐시 히트 시 목표: 31초

| 단계 | 작업 | 목표 시간 |
|------|------|---------|
| 자산 검색 | SQLite 태그/키워드 조회 | 1초 |
| 스크립트 생성 | Claude API (기존 요약 활용) | 10~15초 |
| FFmpeg 편집 | Stream Copy (-c copy, 60초 영상) | 5~10초 |
| YouTube 업로드 | Resumable Upload | 15~30초 |
| **합계** | | **31~56초** |

### 4.2 캐시 미스 시 목표: 60초

| 단계 | 작업 | 목표 시간 |
|------|------|---------|
| YouTube 검색 | Data API v3 | 5초 |
| 다운로드 (5개, 병렬) | yt-dlp asyncio 병렬화 | 15~20초 |
| 자막+요약 (5개, 병렬) | Whisper(경량) + Claude 병렬 | 15초 |
| 스크립트 생성 | Claude API 통합 | 10초 |
| FFmpeg 편집 | Stream Copy | 5~10초 |
| YouTube 업로드 | Resumable Upload | 15~30초 |
| **합계** | | **65~90초** (목표 대비 허용 범위) |

> **참고**: 캐시 미스 전체를 완전한 1분에 맞추기는 어렵다. Whisper는 영상 길이에 비례한 처리 시간이 필요하므로, 캐시 미스 시 목표는 **60~90초** (기존 10~22분 대비 10~15배 단축)로 설정한다.
> 완전한 1분 이내는 **캐시 히트 경로**를 최적화 대상으로 삼는다.

### 4.3 시스템 전체 KPI

| 지표 | 목표 |
|------|------|
| 캐시 히트 시 생성 시간 | ≤ 60초 |
| 캐시 미스 시 생성 시간 | ≤ 90초 |
| 캐시 히트율 (재사용 키워드 기준) | ≥ 70% (3회 실행 이후) |
| 영상 자산 축적 속도 | 백그라운드 처리로 점진적 증가 |
| 사용자 편집 개입 없는 자동 완성 | ≥ 80% |

---

## 5. 사용자 시나리오

### 시나리오 A: 캐시 히트 — "고양이 먹이" 테마

**전제**: 사용자가 이전에 "고양이", "고양이 장난감", "고양이 케어" 키워드로 영상 30개를 이미 수집·처리해둔 상태.

```
[사용자]
키워드 입력: "고양이 먹이"

[시스템 응답: ~31초]
① SQLite 조회: ai_tags에 '고양이', '먹이', 'food', 'cat food' 포함 영상 12개 발견
② 상위 7개 클립 선택 (조회수 + 다양성 기준)
③ 7개 ai_summary를 컨텍스트로 Claude 호출 →
   "고양이 먹이 선택법: 이 7가지 포인트를 확인하세요!" 스크립트 생성
④ FFmpeg Stream Copy로 7개 클립 이어붙이기 (총 58초)
⑤ YouTube 업로드 (private, 자동 메타데이터)

[사용자]
31초 후 알림: "영상 완성! 미리보기 확인 후 공개 설정 가능"
```

### 시나리오 B: 부분 캐시 미스 — "고양이 목욕" 테마

**전제**: "고양이" 관련 영상 5개만 있고 "목욕" 관련 없음.

```
[사용자]
키워드 입력: "고양이 목욕"

[시스템 응답: ~75초]
① SQLite 조회: '고양이' 태그 5개 (목욕 관련 없음)
② 캐시 부분 미스 판단 → YouTube API에서 "cat bathing shorts" 추가 검색
③ 신규 5개 병렬 다운로드 + Whisper 자막 추출 (경량 모델)
④ Claude 요약 5개 병렬 처리
⑤ 기존 5개 + 신규 5개 = 10개 → 최적 7개 선택 + 스크립트 생성
⑥ FFmpeg Stream Copy 편집 → 업로드

[사용자]
75초 후 알림: "영상 완성! (신규 자산 5개 캐시에 추가됨)"
```

### 시나리오 C: 완전 캐시 미스 — "새 키워드" 테마

```
[사용자]
키워드 입력: "앵무새 말 가르치기" (완전 새 주제)

[시스템 응답: ~90초]
① SQLite 조회: 관련 영상 없음 → 전체 캐시 미스
② YouTube API 검색 → 10개 결과
③ 병렬 다운로드 (asyncio + yt-dlp) → 10개 동시
④ Whisper tiny/base 모델로 병렬 자막 추출
⑤ Claude 요약 병렬 처리
⑥ 통합 스크립트 생성 → FFmpeg 편집 → 업로드

[사용자]
90초 후 알림 + 백그라운드 캐시 저장 완료 메시지
```

---

## 6. 기술 구현 계획

### 6.1 신규 모듈: `asset_cache/`

기존 video_downloader, ai_processor와 별도로, **캐시 조회 및 자산 선택** 전담 모듈 추가.

```
src/shorts_maker/
└── asset_cache/
    ├── __init__.py
    ├── searcher.py     # SQLite 태그/키워드 기반 자산 검색
    ├── selector.py     # 관련도 + 다양성 기준 클립 선택 알고리즘
    └── schemas.py      # AssetSearchResult, ClipSelection 데이터 모델
```

### 6.2 파이프라인 분기 전략

기존 `workflows/pipeline.py`에 캐시 확인 분기 추가:

```python
@flow(name="shorts-1min-sprint")
async def create_shorts_fast(keyword: str, theme: str):
    # 1. 캐시 검색
    cached_assets = await search_cached_assets(keyword, theme)

    if len(cached_assets) >= 5:
        # 캐시 히트 경로 (목표: 31초)
        script = await generate_remix_script(cached_assets, theme)
        video = await edit_stream_copy(cached_assets, script)
    else:
        # 캐시 미스 경로 (목표: 90초)
        new_videos = await search_youtube(keyword)
        downloads = await download_video.map(new_videos)  # 병렬
        subtitles = await extract_subtitles.map(downloads)  # 병렬
        summaries = await summarize_video.map(subtitles)  # 병렬
        all_assets = cached_assets + summaries
        script = await generate_remix_script(all_assets, theme)
        video = await edit_stream_copy(all_assets, script)

    upload_result = await upload_to_youtube(video)
    return upload_result
```

### 6.3 FFmpeg Stream Copy 최적화

기존 re-encode 방식 대비 속도 차이:

| 방식 | 60초 영상 처리 시간 | CPU 부하 |
|------|-----------------|---------|
| Re-encode (현재) | 60~120초 | 높음 |
| Stream Copy (-c copy) | 3~10초 | 낮음 |

단, Stream Copy는 소스 영상의 코덱이 동일해야 한다. yt-dlp 다운로드 시 `--format "bestvideo[ext=mp4]+bestaudio[ext=m4a]"` 통일로 해결 가능.

### 6.4 Whisper 경량화

캐시 미스 시 Whisper 처리 속도 최적화:

| 모델 | 정확도 | 처리 속도 (60초 영상) |
|------|--------|------------------|
| large (현재) | 높음 | ~90초 |
| base | 중간 | ~20초 |
| tiny | 낮음 | ~8초 |

Shorts 요약용은 `base` 모델로 충분. `WHISPER_MODEL=base` 환경변수로 전환.

### 6.5 Claude API 병렬 처리

기존 순차 처리 → asyncio.gather로 병렬화:

```python
# 기존 (순차): ~30초
summaries = []
for video in videos:
    summary = await summarize(video)
    summaries.append(summary)

# 개선 (병렬): ~8초
summaries = await asyncio.gather(*[summarize(v) for v in videos])
```

---

## 7. 데이터베이스 스키마 변경

기존 `videos` 테이블에 리믹스 지원을 위한 컬럼 추가:

```sql
ALTER TABLE videos ADD COLUMN ai_tags TEXT;          -- JSON 태그 배열
ALTER TABLE videos ADD COLUMN reuse_count INTEGER DEFAULT 0;  -- 재사용 횟수
ALTER TABLE videos ADD COLUMN clip_codec TEXT;        -- 인코딩 코덱 정보
ALTER TABLE videos ADD COLUMN clip_format TEXT;       -- 파일 포맷 (mp4/webm)
```

`search_cache` 테이블 신규 추가:

```sql
CREATE TABLE IF NOT EXISTS search_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL,
    theme TEXT,
    selected_video_ids TEXT,  -- JSON 배열
    script TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ttl_hours INTEGER DEFAULT 24
);
```

---

## 8. 위험 요소 및 대응

| 위험 | 영향 | 대응 방안 |
|------|------|---------|
| Stream Copy 코덱 불일치 | 편집 실패 | yt-dlp 다운로드 포맷 통일 + fallback re-encode |
| 캐시 자산 부족 (초기 단계) | 캐시 미스 빈번 | 백그라운드 수집 태스크 (야간 크론잡) |
| 저작권 클립 재사용 | TOS 위반 | 클립 최대 사용 기간 30일 + 재사용 횟수 제한 |
| Claude API Rate Limit | 병렬 처리 실패 | 지수 백오프 재시도 + 요청 간 50ms 딜레이 |
| Whisper 품질 저하 (tiny) | 요약 부정확 | base 모델 기본, tiny는 옵션으로만 |

---

## 9. 개발 단계

| Phase | 작업 | 예상 기간 |
|-------|------|---------|
| **Phase 1** | `asset_cache/` 모듈 구현 (searcher, selector) | 2일 |
| **Phase 2** | FFmpeg Stream Copy 편집 경로 구현 | 1일 |
| **Phase 3** | 파이프라인 분기 로직 (캐시 히트/미스) | 1일 |
| **Phase 4** | Whisper base 모델 전환 + Claude 병렬화 | 1일 |
| **Phase 5** | DB 스키마 마이그레이션 (Alembic) | 0.5일 |
| **Phase 6** | 프론트엔드 UI 업데이트 (캐시 히트 표시) | 1일 |
| **Phase 7** | 통합 테스트 + 성능 벤치마크 | 1일 |
| **합계** | | **7~8일** |

---

## 10. 성공 기준 (Definition of Done)

- [ ] 캐시 히트 시 키워드 입력 → 업로드 완료 ≤ 60초 (5회 평균)
- [ ] 캐시 미스 시 키워드 입력 → 업로드 완료 ≤ 90초 (5회 평균)
- [ ] 기존 파이프라인(15분 경로)과 완전 호환 유지
- [ ] Stream Copy 성공률 ≥ 95% (코덱 불일치로 인한 실패 ≤ 5%)
- [ ] 단위 테스트 커버리지 ≥ 80% (신규 asset_cache 모듈 포함)
- [ ] 사용자가 "리믹스 모드" vs "전체 새 검색 모드" 선택 가능

---

## 부록: 관련 문서

| 문서 | 경로 |
|------|------|
| 기존 Plan | `docs/01-plan/features/shorts-maker.plan.md` |
| 아키텍처 설계 | `docs/02-design/features/shorts-maker-architecture.design.md` |
| PDCA 보고서 | `docs/04-report/features/shorts-maker.report.md` |

---

*Generated by shorts-sprint Team | 2026-02-28*
