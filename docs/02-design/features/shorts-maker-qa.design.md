# [Design] shorts-maker QA 전략

## 1. 테스트 전략 개요

### 테스트 피라미드 비율

```
          [E2E]        ~10%   - 전체 파이프라인 통합 검증
        [Integration]  ~30%   - 모듈 간 연동 검증
      [Unit Tests]     ~60%   - 개별 함수/클래스 단위 검증
```

| 레이어 | 목적 | 도구 | 비율 |
|--------|------|------|------|
| 단위(Unit) | 순수 로직, 데이터 변환, 파싱 | pytest | 60% |
| 통합(Integration) | API 연동, DB, 모듈 간 흐름 | pytest + httpx | 30% |
| E2E | 전체 파이프라인 dry-run | pytest + Docker | 10% |

### 핵심 원칙
- **외부 API 호출 없음**: 단위/통합 테스트에서 YouTube API, Claude API는 전부 Mock 처리
- **결정론적 테스트**: 픽스처 데이터 사용, 랜덤/시간 의존 제거
- **빠른 피드백**: 단위 테스트 전체 실행 30초 이내
- **Dry-run 모드**: 실제 업로드 없이 전 파이프라인 검증 가능

---

## 2. 모듈별 테스트 계획

### 2-1. YouTube 검색 모듈

**목표**: API 할당량(10,000 units/day) 소진 없이 검색 로직 검증

| 테스트 유형 | 시나리오 | Mock 전략 |
|-------------|----------|-----------|
| 단위 | 키워드 → API 요청 파라미터 변환 검증 | 없음 (순수 함수) |
| 단위 | 응답 JSON → Shorts 메타데이터 파싱 | 정적 응답 픽스처 |
| 단위 | Shorts 필터링 (일반 영상 제외) | 픽스처 데이터셋 |
| 통합 | YouTube API 클라이언트 호출 흐름 | `unittest.mock.patch` |
| 통합 | 할당량 초과(403) 에러 처리 | Mock 403 응답 |
| 통합 | 결과 0건 시 처리 | Mock 빈 응답 |
| 통합 | 캐시 히트 시 API 미호출 검증 | Mock + spy |

```python
# 픽스처 예시: tests/fixtures/youtube_search_response.json
# 실제 YouTube API 응답 구조를 그대로 캡처한 JSON 파일
# 최소 10개 Shorts 포함, 일반 영상 2개 혼합 (필터링 검증용)
```

**검증 항목**:
- 검색 결과 정확히 10개 Shorts 반환
- 각 항목에 `videoId`, `title`, `viewCount`, `likeCount`, `url` 포함
- 영상 길이 ≤ 60초 필터 적용 여부
- API 재시도 로직 (지수 백오프) 동작

---

### 2-2. 다운로드 모듈 (yt-dlp 기반)

**목표**: 다양한 Shorts 형식/길이 처리 및 실패 시나리오 검증

| 테스트 유형 | 시나리오 | 접근법 |
|-------------|----------|--------|
| 단위 | yt-dlp 옵션 빌드 함수 | 순수 함수 테스트 |
| 단위 | 다운로드 경로 생성 로직 | 파일시스템 Mock |
| 통합 | 성공적 다운로드 → 파일 존재 확인 | yt-dlp subprocess Mock |
| 통합 | 삭제된/비공개 영상 처리 | Mock 에러 응답 |
| 통합 | 네트워크 타임아웃 처리 | Mock TimeoutError |
| 통합 | 저장 공간 부족 처리 | Mock OSError |
| 통합 | 중복 다운로드 방지 (이미 존재 시 스킵) | 임시 파일 사용 |

**검증 항목**:
- 9:16 비율 영상 우선 선택 (Shorts 형식)
- 720p 이상 화질 요청
- 다운로드 파일 확장자 `.mp4` 강제
- 파일명 sanitization (특수문자 제거)
- 부분 다운로드 파일 정리 (실패 시 임시 파일 삭제)

---

### 2-3. AI 요약 모듈 (Claude API)

**목표**: Claude API 응답 품질 검증 및 포맷 일관성 보장

| 테스트 유형 | 시나리오 | Mock 전략 |
|-------------|----------|-----------|
| 단위 | 자막 텍스트 → 프롬프트 변환 | 순수 함수 |
| 단위 | Claude 응답 → 구조화 데이터 파싱 | 정적 응답 픽스처 |
| 단위 | 10개 요약 → 통합 내러티브 프롬프트 | 순수 함수 |
| 통합 | API 호출 + 응답 파싱 전체 흐름 | `anthropic` SDK Mock |
| 통합 | 응답 포맷 불일치 (JSON 파싱 실패) | Mock 비정형 응답 |
| 통합 | API Rate Limit (429) 처리 | Mock 429 응답 |
| 통합 | 자막 없는 영상 처리 (빈 입력) | 빈 문자열 입력 |

**응답 품질 검증 기준**:
```
각 영상 요약:
  - 길이: 50~200자
  - 필수 필드: summary, key_point, timestamp_suggestion
  - 언어: 입력 언어와 동일

통합 스크립트:
  - 총 길이: 300~600자 (60초 Shorts 기준)
  - 섹션 수: 10개 (영상당 1개)
  - 타임라인 합계: 55~60초
```

**포맷 검증 (JSON Schema)**:
```json
{
  "type": "object",
  "required": ["summaries", "integrated_script", "timeline"],
  "properties": {
    "summaries": { "type": "array", "minItems": 10, "maxItems": 10 },
    "integrated_script": { "type": "string", "minLength": 100 },
    "timeline": { "type": "array", "minItems": 10 }
  }
}
```

---

### 2-4. FFmpeg 편집 모듈

**목표**: 출력 영상 9:16 비율, 목표 길이, 품질 보장

| 테스트 유형 | 시나리오 | 검증 방법 |
|-------------|----------|-----------|
| 단위 | FFmpeg 명령어 빌드 함수 | 생성된 cmd 배열 비교 |
| 단위 | 타임라인 → 클립 자르기 파라미터 | 순수 함수 |
| 단위 | 자막 파일(SRT) 생성 | 파일 내용 검증 |
| 통합 | 클립 자르기 → 임시 파일 생성 | `subprocess` Mock |
| 통합 | 클립 이어붙이기 → 최종 파일 | `subprocess` Mock |
| 통합 | 자막 오버레이 적용 | FFprobe Mock |
| 통합 | 배경음악 믹싱 (볼륨 조정) | `subprocess` Mock |
| E2E (로컬) | 실제 FFmpeg로 테스트 클립 처리 | FFprobe 출력 파싱 |

**출력 영상 품질 기준**:
```
해상도: 1080x1920 (9:16, 세로 Full HD)
길이: 55초 ≤ duration ≤ 60초
프레임레이트: 30fps 이상
비디오 코덱: H.264 (libx264)
오디오 코덱: AAC, 44100Hz, stereo
파일 크기: ≤ 500MB (YouTube Shorts 제한)
```

**FFprobe 자동 검증**:
```python
# tests/integration/test_ffmpeg_output.py
def assert_video_quality(output_path):
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", output_path],
        capture_output=True, text=True
    )
    info = json.loads(result.stdout)
    video_stream = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert video_stream["width"] == 1080
    assert video_stream["height"] == 1920
    assert float(video_stream["duration"]) <= 60.0
```

---

### 2-5. 업로드 모듈 (YouTube OAuth 2.0)

**목표**: OAuth 흐름 검증 및 업로드 성공/실패 시나리오 처리

| 테스트 유형 | 시나리오 | Mock 전략 |
|-------------|----------|-----------|
| 단위 | OAuth 토큰 갱신 로직 | 정적 토큰 픽스처 |
| 단위 | 메타데이터 빌드 (제목/설명/태그) | 순수 함수 |
| 단위 | 파일 청크 분할 로직 | 바이트 배열 Mock |
| 통합 | 토큰 만료 → 자동 갱신 흐름 | Mock OAuth 서버 응답 |
| 통합 | 업로드 성공 → videoId 반환 | Mock API 응답 |
| 통합 | 업로드 실패(500) → 재시도 | Mock 5xx 응답 |
| 통합 | 할당량 초과 → 알림 발송 | Mock 403 + 알림 spy |
| 통합 | 업로드 재개 (Resumable Upload) | Mock 308 응답 |
| E2E | Dry-run 모드 (실제 업로드 없음) | `--dry-run` 플래그 |

**검증 항목**:
- `#Shorts` 해시태그 자동 포함
- 영상 카테고리 코드 (22: People & Blogs, 또는 사용자 설정)
- 공개/비공개/예약 업로드 옵션 정확히 전달
- 업로드 후 `videoId` DB 저장 확인

---

## 3. 워크플로우 통합 테스트

### 3-1. 전체 파이프라인 E2E (Dry-run 모드)

```
[키워드 입력] → [검색 Mock] → [다운로드 Mock] → [AI 요약 Mock]
     → [FFmpeg 실제 실행 또는 Mock] → [업로드 Dry-run]
```

**Dry-run 플래그 동작**:
- `--dry-run` 시 YouTube 업로드 API 호출 차단
- 업로드 대신 로컬에 `output/dry-run/` 디렉토리에 최종 파일 저장
- 모든 메타데이터(제목, 설명, 태그) 로컬 JSON으로 출력

**E2E 테스트 시나리오**:
```
시나리오 1: 정상 흐름
  입력: 키워드 "AI news 2026"
  Mock: YouTube 검색 10건, 다운로드 10개 더미 mp4
  검증: 최종 output.mp4 생성, 메타데이터 JSON 생성

시나리오 2: 검색 결과 부족 (5건만 반환)
  검증: 경고 로그 + 5건으로 계속 진행

시나리오 3: 다운로드 2건 실패
  검증: 8건으로 편집 진행, 실패 항목 로그 기록

시나리오 4: AI 요약 타임아웃
  검증: 재시도 3회 후 기본 요약 사용 (fallback)
```

### 3-2. 중간 단계 실패 시 재시도/복구

| 단계 | 실패 유형 | 재시도 정책 | 복구 전략 |
|------|----------|-------------|-----------|
| YouTube 검색 | 네트워크 오류 | 3회, 지수 백오프 (1s, 2s, 4s) | 예외 발생 후 종료 |
| 다운로드 | 개별 영상 실패 | 2회 재시도 | 해당 영상 스킵, 계속 진행 |
| AI 요약 | API Rate Limit | 5회, 60초 대기 | fallback 요약 사용 |
| FFmpeg | 클립 처리 실패 | 1회 재시도 | 해당 클립 제외 |
| 업로드 | 5xx 에러 | 3회, 지수 백오프 | 실패 알림 후 종료 |

**체크포인트 & 재개**:
- 각 단계 완료 시 `pipeline_state.json`에 진행 상태 저장
- 실패 시 마지막 성공 단계부터 재개 가능 (`--resume` 플래그)

---

## 4. Zero Script QA 전략 (Docker 로그 기반 모니터링)

### 4-1. 구조화 로깅

모든 모듈은 JSON 구조화 로그 출력:
```json
{
  "timestamp": "2026-02-27T12:00:00Z",
  "level": "INFO",
  "module": "youtube_search",
  "event": "search_completed",
  "keyword": "AI news",
  "result_count": 10,
  "duration_ms": 342,
  "quota_used": 100
}
```

### 4-2. Docker 로그 기반 헬스체크

```yaml
# docker-compose.yml
healthcheck:
  test: ["CMD", "python", "-c", "import requests; requests.get('http://localhost:8000/health')"]
  interval: 30s
  timeout: 10s
  retries: 3
```

**모니터링 지표 (로그에서 자동 추출)**:
| 지표 | 정상 범위 | 경고 임계값 |
|------|----------|------------|
| YouTube API 할당량 사용량 | < 8,000 units/day | ≥ 8,000 |
| 다운로드 성공률 | ≥ 80% | < 80% |
| AI 요약 응답 시간 | < 30s/건 | ≥ 30s |
| FFmpeg 처리 시간 | < 5분 | ≥ 5분 |
| 파이프라인 전체 시간 | < 15분 | ≥ 15분 |

### 4-3. 로그 기반 자동 QA 검증

```python
# scripts/qa_log_checker.py
# Docker 로그를 파싱하여 품질 게이트 자동 체크
# CI/CD에서 파이프라인 실행 후 자동으로 실행

def check_pipeline_logs(log_output: str) -> QAReport:
    """
    Docker 로그에서 각 단계 완료 이벤트 확인
    오류 이벤트 카운트
    성능 지표 추출
    """
```

### 4-4. 알림 채널

- **개발 환경**: 콘솔 로그 + 파이프라인 상태 파일
- **스테이징**: Slack Webhook (실패 시에만)
- **프로덕션**: Slack Webhook + 이메일 (실패 시)

---

## 5. 성능 테스트 기준

### 5-1. 전체 파이프라인 목표 시간: 15분 이내

| 단계 | 목표 시간 | 최대 허용 |
|------|----------|---------|
| YouTube 검색 | 5초 이내 | 15초 |
| 영상 다운로드 (10개 병렬) | 3분 이내 | 5분 |
| 자막 추출 (Whisper, 10개 병렬) | 3분 이내 | 5분 |
| Claude AI 요약 (10개 순차) | 3분 이내 | 5분 |
| 통합 스크립트 생성 | 30초 이내 | 1분 |
| FFmpeg 편집 | 2분 이내 | 4분 |
| 썸네일 생성 | 30초 이내 | 1분 |
| YouTube 업로드 | 2분 이내 | 5분 |
| **합계** | **~14분** | **15분** |

### 5-2. 동시 처리 가능 작업 수

| 리소스 | MVP 목표 | 제한 요인 |
|--------|----------|---------|
| 동시 파이프라인 | 1개 | YouTube API 할당량 |
| 병렬 다운로드 | 3~5개 | 네트워크 대역폭 |
| 병렬 Whisper 처리 | CPU 코어 수 | RAM (Whisper 모델 크기) |
| Claude API 동시 요청 | 2개 | Rate Limit |

### 5-3. 성능 테스트 방법

```python
# tests/performance/test_pipeline_timing.py
import time

def test_search_module_performance():
    """검색 모듈 Mock 기반 성능 측정"""
    start = time.perf_counter()
    result = search_shorts("test keyword")
    elapsed = time.perf_counter() - start
    assert elapsed < 15.0, f"검색이 너무 느림: {elapsed:.2f}s"

# 실제 성능 테스트는 스테이징 환경에서만 실행
# pytest -m performance --no-cov
```

---

## 6. 품질 게이트 (Quality Gates)

### 6-1. CI 파이프라인 통과 기준

```
[PR 생성] → [Lint + Type Check] → [단위 테스트] → [통합 테스트] → [Merge 허용]
```

| 게이트 | 기준 | 실패 시 |
|--------|------|--------|
| Lint (ruff) | 오류 0개 | PR Merge 차단 |
| 타입 체크 (mypy) | 오류 0개 | PR Merge 차단 |
| 단위 테스트 | 통과율 100% | PR Merge 차단 |
| 코드 커버리지 | ≥ 80% | PR Merge 차단 |
| 통합 테스트 | 통과율 100% | PR Merge 차단 |
| 보안 스캔 (bandit) | High 취약점 0개 | PR Merge 차단 |

### 6-2. 릴리스 게이트 (스테이징 → 프로덕션)

| 게이트 | 기준 |
|--------|------|
| E2E Dry-run 테스트 | 4개 시나리오 모두 통과 |
| 성능 테스트 | 전체 파이프라인 15분 이내 |
| 수동 QA | 실제 키워드로 1회 dry-run 검토 |
| 로그 품질 게이트 | 구조화 로그 모든 단계 출력 확인 |

### 6-3. 커버리지 목표

| 모듈 | 목표 커버리지 |
|------|------------|
| youtube_search | ≥ 85% |
| downloader | ≥ 80% |
| ai_summarizer | ≥ 85% |
| video_editor | ≥ 75% |
| uploader | ≥ 85% |
| workflow_orchestrator | ≥ 80% |
| **전체** | **≥ 80%** |

---

## 7. 테스트 데이터 전략

### 7-1. 픽스처 데이터 구조

```
tests/
├── fixtures/
│   ├── youtube/
│   │   ├── search_response_10_shorts.json   # 정상 응답 (10개 Shorts)
│   │   ├── search_response_5_shorts.json    # 부족 응답 (5개)
│   │   ├── search_response_empty.json       # 빈 응답
│   │   ├── search_error_403.json            # 할당량 초과
│   │   └── search_error_500.json            # 서버 오류
│   ├── claude/
│   │   ├── summary_response_valid.json      # 정상 요약 응답
│   │   ├── summary_response_malformed.json  # 비정형 응답
│   │   └── integrated_script_valid.json     # 정상 통합 스크립트
│   ├── videos/
│   │   ├── sample_shorts_9_16.mp4           # 9:16 비율 테스트용 (5초)
│   │   ├── sample_shorts_16_9.mp4           # 16:9 가로 영상 (변환 테스트용)
│   │   └── sample_audio_only.mp3            # 배경음악 테스트용
│   └── subtitles/
│       ├── sample_whisper_output.json       # Whisper 출력 형식
│       └── sample_srt.srt                   # SRT 자막 파일
├── unit/
├── integration/
├── e2e/
└── performance/
```

### 7-2. Mock 데이터 원칙

- **실제 API 응답 기반**: YouTube API, Claude API의 실제 응답 구조를 캡처하여 픽스처 생성
- **민감 정보 제거**: API 키, 개인 정보는 픽스처에서 마스킹 처리
- **엣지 케이스 포함**: 유니코드 제목, 특수문자, 매우 긴 설명 등
- **버전 관리**: 픽스처 파일은 git에 포함, API 스키마 변경 시 업데이트

### 7-3. 테스트 비디오 파일 생성

```bash
# CI에서 실제 mp4 없이 FFmpeg로 더미 파일 생성
ffmpeg -f lavfi -i "color=c=black:s=1080x1920:r=30" \
       -f lavfi -i "sine=frequency=440:r=44100" \
       -t 5 tests/fixtures/videos/sample_shorts_9_16.mp4
```

### 7-4. 환경별 설정

```python
# tests/conftest.py
import pytest

@pytest.fixture(scope="session")
def api_mode():
    """CI 환경에서는 항상 Mock 모드"""
    return os.getenv("TEST_API_MODE", "mock")  # mock | real

@pytest.fixture
def youtube_client(api_mode):
    if api_mode == "mock":
        return MockYouTubeClient(fixture_dir="tests/fixtures/youtube")
    return RealYouTubeClient(api_key=os.getenv("YOUTUBE_API_KEY"))
```

---

## 8. 테스트 실행 가이드

### 개발 환경

```bash
# 단위 테스트만 (빠른 피드백)
pytest tests/unit/ -v

# 통합 테스트 (Mock 모드)
pytest tests/integration/ -v

# 전체 테스트 + 커버리지
pytest tests/unit/ tests/integration/ --cov=src --cov-report=html

# E2E Dry-run
pytest tests/e2e/ -v -m "not slow"
```

### CI/CD 환경

```yaml
# .github/workflows/test.yml (또는 Prefect 워크플로우)
steps:
  - name: Lint
    run: ruff check src/
  - name: Type Check
    run: mypy src/
  - name: Unit Tests
    run: pytest tests/unit/ --cov=src --cov-fail-under=80
  - name: Integration Tests
    run: pytest tests/integration/ -v
  - name: QA Log Check
    run: python scripts/qa_log_checker.py
```

---

*Generated by PDCA Team Mode | QA Agent | 2026-02-27*
