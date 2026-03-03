"""E2E tests: API endpoint smoke tests using TestClient (no real external calls).

Scenarios:
    1. POST /api/jobs -> 201 with job id
    2. GET /api/jobs/{id} -> job detail
    3. GET /api/health -> ok + db connected
    4. GET /api/settings/quota -> daily_limit / estimated_used / remaining
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from shorts_maker.api.main import app
from shorts_maker.api.deps import get_db
from shorts_maker.database import init_db
from shorts_maker.models import Base


# ---------------------------------------------------------------------------
# In-memory DB override
# ---------------------------------------------------------------------------

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

_engine = create_async_engine(TEST_DB_URL, future=True)
_TestSession = sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def _override_get_db():
    async with _TestSession() as session:
        yield session


@pytest.fixture(scope="module")
def client():
    """TestClient with an in-memory SQLite database."""

    async def _setup():
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    import asyncio
    asyncio.get_event_loop().run_until_complete(_setup())

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Scenario 1: Health check
# ---------------------------------------------------------------------------


class TestHealthEndpoint:
    def test_health_ok(self, client: TestClient):
        """GET /api/health returns status ok."""
        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert "version" in body


# ---------------------------------------------------------------------------
# Scenario 2: Job creation (pipeline mocked)
# ---------------------------------------------------------------------------


class TestJobCreation:
    def test_create_job_returns_201(self, client: TestClient):
        """POST /api/jobs creates a job and returns 201."""
        with patch(
            "shorts_maker.api.routes.jobs._run_pipeline",
            new_callable=lambda: lambda *a, **kw: AsyncMock(),
        ):
            resp = client.post("/api/jobs", json={"keyword": "AI 트렌드"})
        assert resp.status_code == 201
        body = resp.json()
        assert "id" in body
        assert body["keyword"] == "AI 트렌드"
        assert body["status"] == "pending"

    def test_create_job_missing_keyword_returns_422(self, client: TestClient):
        """POST /api/jobs without keyword returns 422 validation error."""
        resp = client.post("/api/jobs", json={})
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Scenario 3: Job detail retrieval
# ---------------------------------------------------------------------------


class TestJobDetail:
    def test_get_nonexistent_job_returns_404(self, client: TestClient):
        """GET /api/jobs/{id} for unknown id returns 404."""
        resp = client.get("/api/jobs/nonexistent_job_id_xyz")
        assert resp.status_code == 404

    def test_get_existing_job_returns_200(self, client: TestClient):
        """GET /api/jobs/{id} for a created job returns 200."""
        with patch(
            "shorts_maker.api.routes.jobs._run_pipeline",
            new_callable=lambda: lambda *a, **kw: AsyncMock(),
        ):
            create_resp = client.post("/api/jobs", json={"keyword": "test keyword"})
        assert create_resp.status_code == 201
        job_id = create_resp.json()["id"]

        detail_resp = client.get(f"/api/jobs/{job_id}")
        assert detail_resp.status_code == 200
        body = detail_resp.json()
        assert body["id"] == job_id


# ---------------------------------------------------------------------------
# Scenario 4: Quota endpoint
# ---------------------------------------------------------------------------


class TestQuotaEndpoint:
    def test_quota_returns_expected_fields(self, client: TestClient):
        """GET /api/settings/quota returns daily_limit, estimated_used, remaining."""
        with patch(
            "shorts_maker.youtube_searcher.client._SearchCache.get_today_usage",
            return_value=200,
        ):
            resp = client.get("/api/settings/quota")
        assert resp.status_code == 200
        body = resp.json()
        assert body["daily_limit"] == 10000
        assert "estimated_used" in body
        assert "remaining" in body
        assert body["remaining"] == body["daily_limit"] - body["estimated_used"]

    def test_quota_remaining_is_non_negative(self, client: TestClient):
        """remaining is never negative even if usage exceeds limit."""
        with patch(
            "shorts_maker.youtube_searcher.client._SearchCache.get_today_usage",
            return_value=15000,  # exceeds daily limit
        ):
            resp = client.get("/api/settings/quota")
        assert resp.status_code == 200
        assert resp.json()["remaining"] == 0
