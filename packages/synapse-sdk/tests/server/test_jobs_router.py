"""Tests for the jobs router."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from synapse.core.config import SynapseConfig
from synapse.db.models import JobRecord
from synapse.server.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_app_and_sub():
    """Create main app and return (app, api_v1_sub_app)."""
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_jobs.db")
    app = create_app(config)
    sub_app = None
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            sub_app = route.app
            break
    assert sub_app is not None, "Could not find /api/v1 sub-app"
    return app, sub_app


def _sample_job(**overrides) -> JobRecord:
    """Build a JobRecord ORM instance with sensible defaults."""
    defaults = dict(
        id="job_0001",
        queue="default",
        handler="my_handler",
        payload={"key": "value"},
        retry_policy={"max_retries": 3},
        status="pending",
        attempt=0,
        last_error=None,
        next_retry_at=None,
        heartbeat_at=None,
        heartbeat_timeout_ms=60000,
        created_at=datetime(2026, 1, 1, 12, 0, 0),
        started_at=None,
        completed_at=None,
        parent_job_id=None,
    )
    defaults.update(overrides)
    return JobRecord(**defaults)


def _mock_store_with_session(rows=None, scalar_one_or_none=None):
    """Build a mock store whose _session_factory yields a mock async session.

    Args:
        rows: list of ORM objects returned by result.scalars().all()
        scalar_one_or_none: single ORM object returned by result.scalar_one_or_none()
    """
    mock_result = MagicMock()
    mock_scalars = MagicMock()

    if rows is not None:
        mock_scalars.all.return_value = rows
    else:
        mock_scalars.all.return_value = []

    mock_result.scalars.return_value = mock_scalars
    mock_result.scalar_one_or_none.return_value = scalar_one_or_none

    mock_session = AsyncMock()
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()

    store = MagicMock()

    @asynccontextmanager
    async def _session_factory():
        yield mock_session

    store._session_factory = _session_factory
    return store, mock_session


# ---------------------------------------------------------------------------
# GET /jobs — list jobs
# ---------------------------------------------------------------------------


class TestListJobs:
    async def test_empty_when_no_store(self):
        """When store is not on app state, return empty list."""
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["jobs"] == []
        assert data["total"] == 0

    async def test_returns_jobs(self):
        """Returns serialized job records."""
        app, sub = _make_app_and_sub()
        jobs = [_sample_job(id="job_01"), _sample_job(id="job_02", queue="high")]
        store, _session = _mock_store_with_session(rows=jobs)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["jobs"]) == 2
        assert data["total"] == 2
        assert data["jobs"][0]["id"] == "job_01"
        assert data["jobs"][1]["queue"] == "high"

    async def test_filter_by_queue(self):
        """Passing queue= filters jobs."""
        app, sub = _make_app_and_sub()
        jobs = [_sample_job(id="job_q1", queue="emails")]
        store, session = _mock_store_with_session(rows=jobs)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs", params={"queue": "emails"})

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["jobs"]) == 1
        # Verify the execute was called (session was used)
        session.execute.assert_awaited_once()

    async def test_filter_by_status(self):
        """Passing status= filters jobs."""
        app, sub = _make_app_and_sub()
        jobs = [_sample_job(id="job_f1", status="failed")]
        store, session = _mock_store_with_session(rows=jobs)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs", params={"status": "failed"})

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["jobs"]) == 1
        assert data["jobs"][0]["status"] == "failed"

    async def test_limit_and_offset(self):
        """Passing limit and offset parameters."""
        app, sub = _make_app_and_sub()
        store, session = _mock_store_with_session(rows=[])
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs", params={"limit": 10, "offset": 20})

        assert resp.status_code == 200
        session.execute.assert_awaited_once()

    async def test_serialization_fields(self):
        """Verify all expected fields appear in serialized output."""
        app, sub = _make_app_and_sub()
        job = _sample_job(
            id="job_ser",
            queue="default",
            handler="my_handler",
            status="running",
            attempt=2,
            last_error="timeout",
            started_at=datetime(2026, 1, 1, 12, 1, 0),
        )
        store, _session = _mock_store_with_session(rows=[job])
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs")

        data = resp.json()["jobs"][0]
        assert data["id"] == "job_ser"
        assert data["queue"] == "default"
        assert data["handler"] == "my_handler"
        assert data["status"] == "running"
        assert data["attempt"] == 2
        assert data["last_error"] == "timeout"
        assert data["payload"] == {"key": "value"}
        assert data["retry_policy"] == {"max_retries": 3}
        assert data["heartbeat_timeout_ms"] == 60000


# ---------------------------------------------------------------------------
# GET /jobs/{job_id} — single job
# ---------------------------------------------------------------------------


class TestGetJob:
    async def test_returns_job(self):
        """Returns a single job by ID."""
        app, sub = _make_app_and_sub()
        job = _sample_job(id="job_abc")
        store, _session = _mock_store_with_session(scalar_one_or_none=job)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs/job_abc")

        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "job_abc"
        assert data["queue"] == "default"

    async def test_not_found(self):
        """Returns 404 when job does not exist."""
        app, sub = _make_app_and_sub()
        store, _session = _mock_store_with_session(scalar_one_or_none=None)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs/nonexistent")

        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    async def test_404_when_no_store(self):
        """Returns 404 when no store is configured."""
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/jobs/job_abc")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# POST /jobs/{job_id}/replay — replay a failed job
# ---------------------------------------------------------------------------


class TestReplayJob:
    async def test_replay_creates_new_job(self):
        """Replaying a failed job creates a new pending job."""
        app, sub = _make_app_and_sub()
        original = _sample_job(
            id="job_orig",
            queue="emails",
            handler="send_email",
            payload={"to": "user@example.com"},
            retry_policy={"max_retries": 3},
            status="failed",
            attempt=3,
            last_error="SMTP error",
        )
        store, session = _mock_store_with_session(scalar_one_or_none=original)

        # Make session.refresh set the new job's created_at
        async def _fake_refresh(obj):
            if not hasattr(obj, "created_at") or obj.created_at is None:
                object.__setattr__(obj, "created_at", datetime(2026, 1, 2, 12, 0, 0))

        session.refresh = AsyncMock(side_effect=_fake_refresh)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post("/api/v1/jobs/job_orig/replay")

        assert resp.status_code == 201
        data = resp.json()
        # New job should have different ID
        assert data["id"] != "job_orig"
        # New job should inherit handler/payload/queue
        assert data["handler"] == "send_email"
        assert data["payload"] == {"to": "user@example.com"}
        assert data["queue"] == "emails"
        assert data["retry_policy"] == {"max_retries": 3}
        # New job should be reset
        assert data["status"] == "pending"
        assert data["attempt"] == 0
        assert data["last_error"] is None
        assert data["parent_job_id"] == "job_orig"

        # Verify session interactions
        session.add.assert_called_once()
        session.commit.assert_awaited_once()

    async def test_replay_not_found(self):
        """Returns 404 when the original job does not exist."""
        app, sub = _make_app_and_sub()
        store, _session = _mock_store_with_session(scalar_one_or_none=None)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post("/api/v1/jobs/nonexistent/replay")

        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    async def test_replay_404_when_no_store(self):
        """Returns 404 when no store is configured."""
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post("/api/v1/jobs/job_abc/replay")
        assert resp.status_code == 404
