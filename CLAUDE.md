# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**Making-Shorts** — 키워드를 입력하면 YouTube Shorts 10개를 자동 검색·편집·요약하여 하나의 Shorts 영상으로 만들고 YouTube Studio에 자동 업로드하는 워크플로우 자동화 시스템.

## Architecture

모노레포 구조. Python 백엔드 + Next.js 프론트엔드.

```
src/
├── shorts_maker/          # Python 백엔드 패키지
│   ├── config.py          # pydantic-settings 환경변수
│   ├── models.py          # SQLAlchemy ORM (5개 테이블)
│   ├── database.py        # async SQLite 세션
│   ├── youtube_searcher/  # YouTube Data API v3 + 24h 캐시
│   ├── video_downloader/  # yt-dlp + Whisper 자막
│   ├── ai_processor/      # Claude API 요약 + 스크립트 생성
│   ├── video_editor/      # moviepy/FFmpeg 편집 (9:16, 60s)
│   ├── uploader/          # YouTube OAuth2 업로드
│   ├── workflows/         # Prefect @flow/@task 파이프라인
│   └── api/               # FastAPI (REST + SSE)
│       ├── events.py      # asyncio.Queue SSE 이벤트 버스
│       └── routes/        # jobs, videos, uploads
└── frontend/              # Next.js 15 App Router
    └── src/
        ├── app/           # 4개 페이지 (/, /job/[id], /preview, /history)
        ├── components/    # 5개 핵심 컴포넌트
        ├── hooks/         # use-job-stream (SSE), use-create-job
        ├── store/         # Zustand job-store
        └── lib/           # api-client, query-client

data/                      # 로컬 데이터 (gitignored)
├── downloads/             # yt-dlp 다운로드
├── outputs/               # FFmpeg 최종 영상
└── shorts_maker.db        # SQLite DB

tests/
├── unit/                  # 4개 모듈 단위 테스트
├── integration/           # 파이프라인 E2E 테스트
└── fixtures/              # Mock 데이터 (YouTube, Claude, Whisper)
```

## Tech Stack

| 영역 | 기술 |
|------|------|
| 백엔드 | Python 3.12, FastAPI, Prefect (워크플로우) |
| DB | SQLite (SQLAlchemy async) |
| AI | Claude API `claude-sonnet-4-6`, Whisper |
| 영상 | yt-dlp, moviepy/FFmpeg |
| YouTube | YouTube Data API v3, OAuth2 |
| 프론트엔드 | Next.js 15 (App Router), TypeScript |
| 상태관리 | Zustand (SSE), React Query v5 (서버), React Hook Form + Zod (폼) |
| UI | shadcn/ui (New York, Zinc), Tailwind CSS v4 |
| 실시간 | SSE (Server-Sent Events) |
| 테스트 | pytest, coverage ≥80%, ruff, mypy, bandit |
| CI | GitHub Actions (6단계: lint→type→security→unit→integration→qa-log) |

## Development Commands

### 백엔드 설정
```bash
# 의존성 설치 (uv 권장)
uv pip install -e ".[dev]"

# 환경변수 설정
cp .env.example .env
# .env에 YOUTUBE_API_KEY, ANTHROPIC_API_KEY 입력

# FastAPI 서버 실행
uvicorn src.shorts_maker.api.main:app --reload --port 8000

# Prefect 서버 실행 (별도 터미널)
prefect server start
```

### 프론트엔드 설정
```bash
cd src/frontend
cp .env.local.example .env.local
npm install
npm run dev   # http://localhost:3000
```

### 테스트
```bash
# 전체 테스트
pytest

# 단위 테스트만
pytest tests/unit/ -v

# 커버리지 포함
pytest --cov=src/shorts_maker --cov-report=term-missing

# 코드 품질
ruff check src/
mypy src/
bandit -r src/
```

## Key Workflows

**Prefect 파이프라인** (`workflows/pipeline.py`):
1. YouTube 검색 → SQLite 24h 캐시 확인
2. `download_video.map()` — 10개 병렬 다운로드
3. `extract_subtitles.map()` — Whisper 병렬 자막 추출
4. `summarize_video.map()` — Claude API 병렬 요약
5. `generate_script()` — 통합 스크립트 생성
6. `edit_video()` — FFmpeg 9:16 편집 + 썸네일
7. `upload_to_youtube()` — OAuth2 업로드 (기본 private)

**SSE 이벤트 버스** (`api/events.py`): 파이프라인 각 단계에서 `step_update`, `log`, `shorts_collected`, `summary_done`, `edit_done`, `upload_done`, `error` 7가지 이벤트를 발행. 프론트엔드 `/api/jobs/[id]/stream`으로 실시간 수신.

## Environment Variables

필수 항목 (`.env`):
- `YOUTUBE_API_KEY` — YouTube Data API v3 키
- `YOUTUBE_CLIENT_SECRETS_PATH` — OAuth2 클라이언트 시크릿 JSON 경로
- `ANTHROPIC_API_KEY` — Claude API 키

## PDCA Status

- Match Rate: **95%** (107/113)
- 잔여 Gap 8건: 모두 중간/낮은 우선순위 (MVP 출시 영향 없음)
- PDCA 문서: `docs/` 디렉토리 참조
