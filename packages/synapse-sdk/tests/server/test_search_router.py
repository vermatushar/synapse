"""Tests for the search router."""
from __future__ import annotations

import uuid

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture()
def app(tmp_path):
    from synapse.core.config import SynapseConfig
    from synapse.server.app import create_app

    db_path = tmp_path / "test_search.db"
    config = SynapseConfig(database_url=f"sqlite+aiosqlite:///{db_path}")
    return create_app(config)


# ------------------------------------------------------------------
# POST /api/v1/search
# ------------------------------------------------------------------


async def test_search_endpoint_returns_results_key(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={"query": "find cases where agent forgot context", "limit": 10},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data
        assert "search_id" in data
        assert "total" in data


async def test_search_endpoint_returns_valid_search_id(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={"query": "hallucination", "limit": 5},
        )
        data = resp.json()
        # search_id should be a valid UUID
        uuid.UUID(data["search_id"])


async def test_search_endpoint_default_limit(app):
    """Omitting limit should default to 10 without error."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={"query": "memory issues"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data


async def test_search_endpoint_with_filters(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={
                "query": "slow responses",
                "limit": 5,
                "filters": {"status": "error", "model": "claude-3"},
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "results" in data
        assert "search_id" in data


async def test_search_endpoint_no_pipeline_message(app):
    """Without a pipeline on app state, the response should indicate search is not configured."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={"query": "anything"},
        )
        data = resp.json()
        assert data["results"] == []
        assert data["total"] == 0
        assert "message" in data


async def test_search_endpoint_validation_error(app):
    """Missing required 'query' field should return 422."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/v1/search", json={"limit": 5})
        assert resp.status_code == 422


# ------------------------------------------------------------------
# GET /api/v1/search/{search_id}
# ------------------------------------------------------------------


async def test_get_search_results(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/search/some-id")
        assert resp.status_code == 200
        data = resp.json()
        assert data["search_id"] == "some-id"
        assert "results" in data


async def test_get_search_results_preserves_id(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        test_id = str(uuid.uuid4())
        resp = await client.get(f"/api/v1/search/{test_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["search_id"] == test_id


# ------------------------------------------------------------------
# POST /search with a mock pipeline
# ------------------------------------------------------------------


async def test_search_with_pipeline(app):
    """When a pipeline is available on app state, delegate to it."""
    from unittest.mock import AsyncMock

    # Build a mock pipeline with a search_engine.search method
    mock_pipeline = AsyncMock()
    mock_pipeline.search_engine.search.return_value = [
        {
            "run_id": "run-1",
            "relevance_score": 0.95,
            "snippet": "Agent forgot user context",
            "meta": {},
        },
        {
            "run_id": "run-2",
            "relevance_score": 0.80,
            "snippet": "Partial context loss",
            "meta": {},
        },
    ]

    # Attach the pipeline to the v1 sub-app's state.
    # The sub-app is mounted at /api/v1 — we need to find it.
    for route in app.routes:
        if hasattr(route, "app") and hasattr(route.app, "state"):
            route.app.state.pipeline = mock_pipeline
            break

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/search",
            json={"query": "agent forgot context", "limit": 5},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["results"]) == 2
        assert data["results"][0]["run_id"] == "run-1"
        mock_pipeline.search_engine.search.assert_awaited_once()
