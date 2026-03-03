"""Simulation pipeline: runs the full workflow without external tools (yt-dlp, Whisper, FFmpeg)."""

import asyncio
import logging

from sqlalchemy import select

from shorts_maker.api.events import (
    emit_done,
    emit_edit_done,
    emit_keywords_done,
    emit_log,
    emit_shorts_collected,
    emit_step_update,
    emit_summary_done,
)
from shorts_maker.database import async_session
from shorts_maker.models import Job, Video

logger = logging.getLogger(__name__)

MOCK_CHANNELS = [
    "TechKorea", "AI뉴스", "디지털트렌드", "코딩마스터",
    "테크리뷰", "IT월드", "스마트라이프", "미래기술",
    "데이터사이언스", "개발자TV",
]

MOCK_KEYWORDS_POOL = [
    ["AI", "딥러닝", "트렌드"],
    ["챗봇", "GPT", "자동화"],
    ["머신러닝", "데이터", "분석"],
    ["자율주행", "센서", "미래"],
    ["메타버스", "VR", "소셜"],
    ["블록체인", "NFT", "분산"],
    ["로봇", "자동화", "제조"],
    ["양자", "컴퓨팅", "암호화"],
    ["보안", "해킹", "방어"],
    ["클라우드", "인프라", "서버"],
]

MOCK_TITLES = [
    "AI가 바꾼 세상 2024",
    "챗봇의 진화 과정",
    "딥러닝 기초 완벽 정리",
    "자율주행 최신 기술",
    "메타버스 산업 전망",
    "블록체인 실전 활용",
    "로봇 공학의 미래",
    "양자 컴퓨팅 입문",
    "사이버 보안 필수 팁",
    "클라우드 서비스 비교",
]


def make_mock_video(keyword: str, index: int, job_id: str = "") -> dict:
    """Generate a single mock video dict based on keyword and index."""
    # Use job_id prefix to ensure unique IDs across multiple runs
    prefix = job_id[:8] if job_id else keyword[:8]
    vid = f"mock_{prefix}_{index:02d}"
    return {
        "id": vid,
        "title": f"{keyword} - {MOCK_TITLES[index % len(MOCK_TITLES)]}",
        "channelName": MOCK_CHANNELS[index % len(MOCK_CHANNELS)],
        "thumbnailUrl": f"https://i.ytimg.com/vi/dQw4w9WgXcY/hqdefault.jpg",
        "viewCount": (index + 1) * 120000,
        "likeCount": (index + 1) * 4500,
        "url": f"https://www.youtube.com/shorts/{vid}",
    }


async def _update_job_status(job_id: str, status: str) -> None:
    async with async_session() as session:
        result = await session.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if job:
            job.status = status
            await session.commit()


async def simulate_pipeline(job_id: str, keyword: str) -> None:
    """Run the full workflow as a simulation without external tools."""

    # 브라우저 SSE 연결 대기 (1.5초)
    await asyncio.sleep(1.5)

    # ── Phase 1: Search (real YouTube API → mock fallback) ──────────────
    await _update_job_status(job_id, "searching")
    emit_step_update(job_id, "search", "검색", "running", progress=0)
    emit_log(job_id, f"'{keyword}' 키워드로 YouTube Shorts 검색 중...")

    try:
        from shorts_maker.youtube_searcher.client import YouTubeSearcher

        def _do_search() -> list[dict]:
            searcher = YouTubeSearcher()
            results = searcher.search_shorts(keyword, max_results=10)
            return [
                {
                    "id": r.video_id,
                    "title": r.title,
                    "channelName": r.channel_name,
                    "thumbnailUrl": f"https://i.ytimg.com/vi/{r.video_id}/hqdefault.jpg",
                    "viewCount": r.view_count,
                    "likeCount": r.like_count,
                    "url": r.url,
                }
                for r in results
            ]

        videos = await asyncio.to_thread(_do_search)
        emit_log(job_id, f"YouTube API: {len(videos)}개 Shorts 수집 완료")
    except Exception as exc:
        logger.warning("YouTube API 실패, 시뮬레이션 데이터로 대체: %s", exc)
        emit_log(job_id, f"[SIM] YouTube API 오류 — 시뮬레이션 데이터 사용: {exc}")
        await asyncio.sleep(1)
        videos = [make_mock_video(keyword, i, job_id) for i in range(10)]
        emit_log(job_id, "[SIM] 10개 Shorts 수집 완료 (시뮬레이션)")

    emit_shorts_collected(job_id, videos)
    emit_step_update(job_id, "search", "검색", "done")

    # Save mock videos to DB (skip duplicates)
    async with async_session() as session:
        for v in videos:
            existing = await session.execute(select(Video).where(Video.id == v["id"]))
            if not existing.scalar_one_or_none():
                session.add(Video(
                    id=v["id"],
                    job_id=job_id,
                    title=v["title"],
                    channel_name=v["channelName"],
                    url=v["url"],
                    view_count=v["viewCount"],
                    like_count=v["likeCount"],
                ))
        await session.commit()

    # ── Phase 2: Download (3s, progress) ────────────────────────────────
    emit_step_update(job_id, "download", "다운로드", "running", progress=0)
    for i in range(10):
        await asyncio.sleep(0.3)
        emit_log(job_id, f"[SIM] 영상 {i + 1}/10 다운로드 중...")
        emit_step_update(job_id, "download", "다운로드", "running", progress=(i + 1) * 10)
    emit_step_update(job_id, "download", "다운로드", "done")
    emit_log(job_id, "[SIM] 10개 영상 다운로드 완료")

    # ── Phase 3: AI Summary (5s) ────────────────────────────────────────
    emit_step_update(job_id, "summarize", "AI 요약", "running", progress=0)
    emit_log(job_id, "[SIM] Claude AI로 각 영상 분석 중...")
    for i, v in enumerate(videos):
        await asyncio.sleep(0.5)
        summary = f"이 영상은 {keyword}에 관한 핵심 내용을 담고 있습니다. 주요 포인트 {i + 1}번째."
        emit_summary_done(job_id, v["id"], summary)
        # 키워드 추출 (약간의 딜레이 후 등장)
        await asyncio.sleep(0.15)
        kws = [keyword] + MOCK_KEYWORDS_POOL[i % len(MOCK_KEYWORDS_POOL)]
        emit_keywords_done(job_id, v["id"], kws[:4])
        emit_step_update(job_id, "summarize", "AI 요약", "running", progress=(i + 1) * 10)
    emit_log(job_id, "[SIM] 통합 스크립트 생성 중...")
    await asyncio.sleep(1)
    emit_step_update(job_id, "summarize", "AI 요약", "done")
    emit_log(job_id, f"[SIM] 스크립트 완성: '{keyword} 모음 TOP 10'")

    # ── Phase 4: Edit (3s) ──────────────────────────────────────────────
    emit_step_update(job_id, "edit", "편집", "running", progress=0)
    emit_log(job_id, "[SIM] FFmpeg으로 영상 편집 중 (9:16 변환)...")
    for i in range(5):
        await asyncio.sleep(0.6)
        emit_step_update(job_id, "edit", "편집", "running", progress=(i + 1) * 20)
    emit_edit_done(job_id, f"/api/jobs/{job_id}/preview")
    emit_step_update(job_id, "edit", "편집", "done")
    emit_log(job_id, "[SIM] 영상 편집 완료 (58초, 1080x1920)")

    # ── Phase 5: Upload (pending) ───────────────────────────────────────
    emit_step_update(job_id, "upload", "업로드", "pending", message="수동 업로드 대기 중")
    emit_log(job_id, "[SIM] 편집 완료! 미리보기 후 YouTube에 업로드하세요.")

    # ── Done ────────────────────────────────────────────────────────────
    await _update_job_status(job_id, "completed")
    emit_done(job_id)
