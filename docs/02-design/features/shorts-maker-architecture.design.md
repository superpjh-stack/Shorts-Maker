# [Design] shorts-maker - 시스템 아키텍처 설계

## 1. 전체 시스템 아키텍처

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Frontend (Next.js)                               │
│  ┌──────────┐  ┌──────────────┐  ┌──────────┐  ┌─────────────────┐    │
│  │ 키워드   │  │ 작업 현황    │  │ 영상     │  │ YouTube 업로드  │    │
│  │ 입력 UI  │  │ 대시보드     │  │ 미리보기 │  │ 관리            │    │
│  └────┬─────┘  └──────┬───────┘  └────┬─────┘  └───────┬─────────┘    │
│       │               │               │                │               │
└───────┼───────────────┼───────────────┼────────────────┼───────────────┘
        │               │               │                │
        ▼               ▼               ▼                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend (REST API)                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐                 │
│  │ /api/jobs    │  │ /api/videos  │  │ /api/upload  │                 │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘                 │
│         │                 │                  │                          │
│         ▼                 ▼                  ▼                          │
│  ┌─────────────────────────────────────────────────────┐               │
│  │              SQLite (MVP) Database                   │               │
│  │  jobs / videos / summaries / uploads                 │               │
│  └─────────────────────────────────────────────────────┘               │
└───────┬─────────────────────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    Prefect Workflow Engine                               │
│                                                                         │
│  ┌──────────┐   ┌───────────┐   ┌───────────┐   ┌──────────┐         │
│  │ YouTube  │──▶│  Video    │──▶│    AI     │──▶│  Video   │         │
│  │ Searcher │   │ Downloader│   │ Processor │   │  Editor  │         │
│  └──────────┘   └───────────┘   └───────────┘   └────┬─────┘         │
│                                                       │                │
│                                                       ▼                │
│                                                 ┌──────────┐          │
│                                                 │ Uploader │          │
│                                                 └──────────┘          │
└─────────────────────────────────────────────────────────────────────────┘
        │                    │                │               │
        ▼                    ▼                ▼               ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────┐
│ YouTube Data │  │   yt-dlp     │  │  Claude API  │  │   FFmpeg   │
│ API v3       │  │              │  │  + Whisper   │  │  (moviepy) │
└──────────────┘  └──────────────┘  └──────────────┘  └────────────┘
```

---

## 2. 워크플로우 엔진 설계

### Prefect vs Celery 비교

| 기준 | Prefect | Celery + Redis |
|------|---------|----------------|
| 설치/설정 복잡도 | 낮음 (pip install prefect) | 높음 (Redis/RabbitMQ 별도 필요) |
| DAG 정의 | Python 데코레이터로 직관적 | 체이닝/시그니처 방식, 상대적으로 복잡 |
| UI 대시보드 | 내장 (Prefect UI) | Flower 별도 설치 필요 |
| 재시도/에러 핸들링 | 네이티브 지원 (@task retries) | 설정 기반 지원 |
| 병렬 처리 | 네이티브 async/concurrent | Worker 기반 분산 |
| 모니터링 | 실시간 flow run 추적 | 별도 모니터링 구성 필요 |
| MVP 적합성 | 매우 높음 | 과도한 인프라 |
| 프로덕션 확장 | Cloud 옵션 존재 | 검증된 대규모 시스템 |

### 최종 선택: **Prefect**

**이유:**

1. **MVP 속도**: Redis/RabbitMQ 없이 단일 프로세스에서 바로 실행 가능
2. **직관적 API**: `@flow`, `@task` 데코레이터로 파이프라인을 Python 함수 그대로 정의
3. **내장 UI**: 별도 대시보드 없이 작업 모니터링 가능 (Prefect Server)
4. **재시도 로직**: API 호출 실패 시 자동 재시도가 내장되어 YouTube API 할당량 관리에 유리
5. **병렬 Task**: 영상 다운로드 10개를 `task.map()` 으로 병렬 처리 가능

```python
# 워크플로우 예시
from prefect import flow, task

@flow(name="shorts-maker-pipeline")
async def create_shorts(keyword: str):
    videos = await search_youtube(keyword)        # Task 1
    downloads = await download_videos.map(videos)  # Task 2 (병렬)
    transcripts = await extract_subtitles.map(downloads)  # Task 3 (병렬)
    summaries = await summarize_with_ai.map(transcripts)  # Task 4 (병렬)
    script = await generate_script(summaries)      # Task 5
    edited = await edit_video(script, downloads)   # Task 6
    result = await upload_to_youtube(edited)       # Task 7
    return result
```

---

## 3. 디렉토리 구조

**모노레포** 방식 채택 (MVP에서 관리 편의성 극대화)

```
Making-Shorts/
├── docs/                          # 문서
│   ├── 01-plan/
│   ├── 02-design/
│   └── 03-qa/
├── src/                           # 소스 코드 루트
│   ├── shorts_maker/              # Python 메인 패키지
│   │   ├── __init__.py
│   │   ├── config.py              # 설정 및 환경변수 관리
│   │   ├── models.py              # SQLAlchemy 모델
│   │   ├── database.py            # DB 연결 및 세션
│   │   │
│   │   ├── youtube_searcher/      # 모듈 1: YouTube 검색
│   │   │   ├── __init__.py
│   │   │   ├── client.py          # YouTube API 클라이언트
│   │   │   └── schemas.py         # 검색 결과 Pydantic 스키마
│   │   │
│   │   ├── video_downloader/      # 모듈 2: 영상 다운로드
│   │   │   ├── __init__.py
│   │   │   ├── downloader.py      # yt-dlp 래퍼
│   │   │   └── subtitle.py        # 자막 추출 (Whisper)
│   │   │
│   │   ├── ai_processor/          # 모듈 3: AI 처리
│   │   │   ├── __init__.py
│   │   │   ├── summarizer.py      # Claude API 요약
│   │   │   └── scriptwriter.py    # 통합 스크립트 생성
│   │   │
│   │   ├── video_editor/          # 모듈 4: 영상 편집
│   │   │   ├── __init__.py
│   │   │   ├── editor.py          # FFmpeg/moviepy 편집
│   │   │   ├── subtitles.py       # 자막 오버레이
│   │   │   └── thumbnail.py       # 썸네일 생성
│   │   │
│   │   ├── uploader/              # 모듈 5: YouTube 업로드
│   │   │   ├── __init__.py
│   │   │   ├── auth.py            # OAuth2 인증
│   │   │   └── upload.py          # 업로드 로직
│   │   │
│   │   ├── api/                   # FastAPI 백엔드
│   │   │   ├── __init__.py
│   │   │   ├── main.py            # FastAPI 앱 진입점
│   │   │   ├── routes/
│   │   │   │   ├── jobs.py        # 작업 관리 엔드포인트
│   │   │   │   ├── videos.py      # 영상 조회 엔드포인트
│   │   │   │   └── uploads.py     # 업로드 관리 엔드포인트
│   │   │   └── deps.py            # 의존성 주입
│   │   │
│   │   └── workflows/             # Prefect 워크플로우
│   │       ├── __init__.py
│   │       └── pipeline.py        # 메인 파이프라인 정의
│   │
│   └── frontend/                  # Next.js 앱
│       ├── package.json
│       ├── next.config.js
│       ├── src/
│       │   ├── app/
│       │   │   ├── page.tsx       # 메인 대시보드
│       │   │   ├── jobs/
│       │   │   └── layout.tsx
│       │   └── components/
│       │       ├── KeywordInput.tsx
│       │       ├── JobStatus.tsx
│       │       └── VideoPreview.tsx
│       └── public/
│
├── data/                          # 로컬 데이터 (gitignore)
│   ├── downloads/                 # 다운로드된 영상
│   ├── outputs/                   # 편집된 최종 영상
│   └── shorts_maker.db           # SQLite DB
│
├── tests/                         # 테스트
│   ├── unit/
│   ├── integration/
│   └── conftest.py
│
├── .env.example                   # 환경변수 템플릿
├── .gitignore
├── pyproject.toml                 # Python 프로젝트 설정 (uv/pip)
├── prefect.yaml                   # Prefect 설정
└── README.md
```

---

## 4. 각 모듈 상세 설계

### 4.1 youtube_searcher/ - YouTube 검색 모듈

**역할**: 키워드 기반으로 YouTube Shorts를 검색하고 메타데이터 수집

**핵심 클래스:**

```python
class YouTubeSearcher:
    """YouTube Data API v3 클라이언트"""

    def __init__(self, api_key: str):
        self.service = build("youtube", "v3", developerKey=api_key)

    async def search_shorts(
        self, keyword: str, max_results: int = 10
    ) -> list[VideoMetadata]:
        """Shorts 검색 (duration: short, type: video)"""
        ...

    async def get_video_details(
        self, video_ids: list[str]
    ) -> list[VideoMetadata]:
        """조회수, 좋아요 등 상세 정보 조회"""
        ...
```

**API 할당량 관리:**
- search.list = 100 units/call
- videos.list = 1 unit/call
- 일일 한도 10,000 units → 약 100회 검색/일
- 결과 캐싱 (SQLite에 24시간 캐시)

---

### 4.2 video_downloader/ - 영상 다운로드 모듈

**역할**: yt-dlp로 영상 다운로드 + Whisper로 자막 추출

**핵심 클래스:**

```python
class VideoDownloader:
    """yt-dlp 기반 다운로드 래퍼"""

    def __init__(self, output_dir: str):
        self.output_dir = output_dir

    async def download(self, video_url: str) -> DownloadResult:
        """영상 다운로드 (720p 이하, 60초 이하만)"""
        ydl_opts = {
            "format": "bestvideo[height<=720]+bestaudio/best[height<=720]",
            "outtmpl": f"{self.output_dir}/%(id)s.%(ext)s",
            "max_downloads": 1,
        }
        ...


class SubtitleExtractor:
    """Whisper 기반 자막 추출"""

    def __init__(self, model_size: str = "base"):
        self.model = whisper.load_model(model_size)

    async def extract(self, video_path: str) -> Transcript:
        """영상에서 자막 텍스트 + 타임스탬프 추출"""
        ...
```

**저작권 고려사항:**
- 원본 영상당 최대 30초만 클립 사용
- 원본 크리에이터 크레딧 자동 삽입
- 자막/메타데이터 위주 활용, 영상 직접 사용은 최소화

---

### 4.3 ai_processor/ - AI 처리 모듈

**역할**: Claude API로 영상 요약 + 통합 스크립트 생성

**핵심 클래스:**

```python
class VideoSummarizer:
    """Claude API로 개별 영상 요약"""

    def __init__(self, client: anthropic.Anthropic):
        self.client = client
        self.model = "claude-sonnet-4-6"

    async def summarize(self, transcript: Transcript) -> Summary:
        """자막 텍스트를 핵심 요약으로 변환"""
        ...


class ScriptWriter:
    """10개 요약을 하나의 Shorts 스크립트로 통합"""

    async def generate_script(
        self, summaries: list[Summary], keyword: str
    ) -> ShortsScript:
        """
        반환:
        - narration: 내레이션 텍스트
        - timeline: [{start, end, source_video, clip_range}]
        - title: 추천 제목
        - description: 추천 설명
        - tags: 추천 태그
        """
        ...
```

**프롬프트 전략:**
1. 요약 프롬프트: 각 영상의 핵심 내용을 3줄 이내로 압축
2. 스크립트 프롬프트: 10개 요약을 60초 이내 재미있는 내러티브로 통합
3. 메타데이터 프롬프트: SEO 최적화된 제목/설명/태그 생성

---

### 4.4 video_editor/ - 영상 편집 모듈

**역할**: FFmpeg(moviepy)로 자동 편집 파이프라인

**핵심 클래스:**

```python
class ShortsEditor:
    """FFmpeg/moviepy 기반 영상 편집기"""

    async def create_shorts(
        self, script: ShortsScript, video_files: list[str]
    ) -> EditResult:
        """
        1. 스크립트의 timeline에 따라 클립 자르기
        2. 클립 이어붙이기 (9:16 비율로 리사이즈)
        3. 자막 오버레이
        4. 배경음악 믹싱
        5. 최종 렌더링 (1080x1920, H.264)
        """
        ...

    async def generate_thumbnail(
        self, video_path: str, title: str
    ) -> str:
        """영상에서 베스트 프레임 추출 + 텍스트 오버레이"""
        ...
```

**출력 사양:**
- 해상도: 1080x1920 (9:16 세로)
- 코덱: H.264 / AAC
- 최대 길이: 60초
- 파일 형식: MP4

---

### 4.5 uploader/ - YouTube 업로드 모듈

**역할**: OAuth2 인증 및 YouTube Studio 자동 업로드

**핵심 클래스:**

```python
class YouTubeAuth:
    """OAuth2 인증 관리"""

    def __init__(self, client_secrets_path: str, token_path: str):
        self.client_secrets_path = client_secrets_path
        self.token_path = token_path

    def get_credentials(self) -> Credentials:
        """저장된 토큰 로드 또는 새로 인증"""
        ...


class YouTubeUploader:
    """YouTube 영상 업로드"""

    async def upload(
        self, video_path: str, metadata: UploadMetadata
    ) -> UploadResult:
        """
        업로드 파라미터:
        - title, description, tags
        - categoryId: 22 (People & Blogs)
        - privacyStatus: private (검토 후 public)
        - madeForKids: false
        """
        ...

    async def schedule_publish(
        self, video_id: str, publish_at: datetime
    ) -> None:
        """예약 공개 설정"""
        ...
```

**안전장치:**
- 기본 업로드는 `private` 상태 (수동 확인 후 공개)
- 일일 업로드 한도 모니터링
- 업로드 실패 시 3회 재시도

---

### 4.6 api/ - FastAPI 백엔드

자세한 엔드포인트는 섹션 6에서 정의.

```python
# main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Shorts Maker API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

### 4.7 frontend/ - Next.js 대시보드

**페이지 구성:**

| 경로 | 역할 |
|------|------|
| `/` | 키워드 입력 + 최근 작업 목록 |
| `/jobs/[id]` | 작업 상세 (진행률, 로그, 미리보기) |
| `/settings` | API 키 설정, YouTube 계정 연동 |

**주요 컴포넌트:**
- `KeywordInput`: 키워드 입력 폼 + 작업 생성
- `JobStatus`: 실시간 진행 상태 (polling or SSE)
- `VideoPreview`: 편집 결과 미리보기 플레이어
- `UploadManager`: 업로드 전 검토 + 공개 설정

---

## 5. 데이터 모델 / DB 스키마

SQLite (MVP), SQLAlchemy ORM 사용. 프로덕션에서 PostgreSQL로 교체 가능.

```sql
-- 작업 (Job)
CREATE TABLE jobs (
    id          TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    keyword     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
        -- pending | searching | downloading | processing | editing | uploading | completed | failed
    error       TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 검색된 영상 (Video)
CREATE TABLE videos (
    id              TEXT PRIMARY KEY,  -- YouTube video ID
    job_id          TEXT NOT NULL REFERENCES jobs(id),
    title           TEXT NOT NULL,
    channel_name    TEXT,
    url             TEXT NOT NULL,
    view_count      INTEGER,
    like_count      INTEGER,
    duration_sec    INTEGER,
    local_path      TEXT,              -- 다운로드된 로컬 경로
    downloaded_at   TIMESTAMP,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- AI 요약 (Summary)
CREATE TABLE summaries (
    id          TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    video_id    TEXT NOT NULL REFERENCES videos(id),
    job_id      TEXT NOT NULL REFERENCES jobs(id),
    transcript  TEXT,                  -- 원본 자막
    summary     TEXT,                  -- AI 요약
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 생성된 스크립트 (Script)
CREATE TABLE scripts (
    id          TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    job_id      TEXT NOT NULL REFERENCES jobs(id),
    narration   TEXT NOT NULL,
    timeline    TEXT NOT NULL,         -- JSON: [{start, end, source_video, clip_range}]
    title       TEXT,
    description TEXT,
    tags        TEXT,                  -- JSON array
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 업로드 결과 (Upload)
CREATE TABLE uploads (
    id              TEXT PRIMARY KEY DEFAULT (lower(hex(randomblob(16)))),
    job_id          TEXT NOT NULL REFERENCES jobs(id),
    youtube_id      TEXT,              -- 업로드된 YouTube 영상 ID
    output_path     TEXT NOT NULL,     -- 로컬 최종 영상 경로
    thumbnail_path  TEXT,
    status          TEXT NOT NULL DEFAULT 'pending',
        -- pending | uploading | uploaded | published | failed
    privacy_status  TEXT DEFAULT 'private',
    published_at    TIMESTAMP,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 인덱스
CREATE INDEX idx_videos_job_id ON videos(job_id);
CREATE INDEX idx_summaries_job_id ON summaries(job_id);
CREATE INDEX idx_uploads_job_id ON uploads(job_id);
```

**ERD 관계:**

```
jobs 1──N videos 1──1 summaries
  │
  ├──1 scripts
  └──1 uploads
```

---

## 6. API 엔드포인트 설계

### 6.1 Jobs (작업 관리)

| Method | Path | 설명 |
|--------|------|------|
| `POST` | `/api/jobs` | 새 작업 생성 (키워드 입력) |
| `GET` | `/api/jobs` | 작업 목록 조회 (페이지네이션) |
| `GET` | `/api/jobs/{id}` | 작업 상세 조회 |
| `DELETE` | `/api/jobs/{id}` | 작업 삭제 (+ 관련 파일 정리) |

**POST /api/jobs 요청/응답:**

```json
// Request
{ "keyword": "고양이 재미있는 순간" }

// Response (201)
{
  "id": "a1b2c3d4...",
  "keyword": "고양이 재미있는 순간",
  "status": "pending",
  "created_at": "2026-02-27T10:00:00Z"
}
```

### 6.2 Videos (검색된 영상)

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/api/jobs/{id}/videos` | 해당 작업에서 검색된 영상 목록 |
| `GET` | `/api/jobs/{id}/summaries` | AI 요약 결과 |
| `GET` | `/api/jobs/{id}/script` | 생성된 스크립트 |

### 6.3 Upload (업로드 관리)

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/api/jobs/{id}/upload` | 업로드 상태 조회 |
| `POST` | `/api/jobs/{id}/upload` | 업로드 시작 (수동 트리거) |
| `PATCH` | `/api/jobs/{id}/upload` | 공개 상태 변경 (private→public) |

### 6.4 Settings (설정)

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/api/settings/youtube-auth` | YouTube OAuth 상태 확인 |
| `POST` | `/api/settings/youtube-auth` | OAuth 인증 시작 |
| `GET` | `/api/settings/quota` | YouTube API 할당량 조회 |

### 6.5 Health

| Method | Path | 설명 |
|--------|------|------|
| `GET` | `/api/health` | 서비스 상태 확인 |

---

## 7. 환경변수 및 시크릿 관리

### .env.example

```bash
# ── YouTube API ──
YOUTUBE_API_KEY=your_youtube_data_api_v3_key
YOUTUBE_CLIENT_SECRETS_PATH=./secrets/client_secret.json
YOUTUBE_TOKEN_PATH=./secrets/youtube_token.json

# ── Claude AI ──
ANTHROPIC_API_KEY=your_anthropic_api_key

# ── Database ──
DATABASE_URL=sqlite:///./data/shorts_maker.db

# ── Storage ──
DOWNLOAD_DIR=./data/downloads
OUTPUT_DIR=./data/outputs

# ── Whisper ──
WHISPER_MODEL_SIZE=base  # tiny | base | small | medium | large

# ── App ──
APP_ENV=development      # development | production
API_HOST=0.0.0.0
API_PORT=8000
FRONTEND_URL=http://localhost:3000
```

### 시크릿 관리 방침

| 환경 | 방법 |
|------|------|
| 로컬 개발 | `.env` 파일 (`.gitignore`에 등록) |
| MVP 배포 | 환경변수 직접 설정 |
| 프로덕션 | AWS Secrets Manager / Vault |

**필수 `.gitignore` 항목:**

```
.env
secrets/
data/
*.db
```

---

## 8. 확장성 고려사항 (MVP -> 프로덕션)

### 8.1 인프라 확장

| 영역 | MVP | 프로덕션 |
|------|-----|----------|
| DB | SQLite (파일) | PostgreSQL (RDS) |
| 스토리지 | 로컬 디스크 | AWS S3 |
| 워크플로우 | Prefect (로컬) | Prefect Cloud 또는 Celery + Redis |
| 배포 | 로컬 실행 | Docker Compose → Kubernetes |
| 모니터링 | Prefect UI + 로그 | Grafana + Prometheus + Sentry |

### 8.2 성능 확장

| 병목 | 해결 방안 |
|------|-----------|
| YouTube API 할당량 | 결과 캐싱 + 다중 API 키 로테이션 |
| Whisper 처리 시간 | GPU 서버 분리 또는 Whisper API 사용 |
| FFmpeg 렌더링 | 하드웨어 가속 (NVENC) + Worker 분리 |
| Claude API 비용 | 배치 처리 + 프롬프트 최적화 + 캐싱 |

### 8.3 기능 확장 로드맵

1. **다중 플랫폼**: TikTok, Instagram Reels 동시 업로드
2. **스케줄러**: 주기적 자동 실행 (크론 기반)
3. **A/B 테스트**: 썸네일/제목 변형 자동 생성 및 성과 비교
4. **분석 대시보드**: 업로드 영상 성과 추적
5. **다국어 지원**: 자막 번역 + 다국어 내레이션

### 8.4 코드 확장 고려

- 각 모듈은 독립적 패키지로 분리 가능 (모노레포 → 멀티레포)
- 인터페이스(Protocol)로 모듈 간 의존성 최소화
- Config 기반 전략 패턴으로 외부 서비스 교체 용이 (예: Whisper → Deepgram)

---

*Generated by PDCA Team Mode | Architecture Agent | 2026-02-27*
