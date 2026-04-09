"""Tests for the runs router."""
from __future__ import annotations

import dataclasses
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from synapse.core.config import SynapseConfig
from synapse.runtime.state import (
    LLMInteractionRecord,
    RunRecord,
    ToolCallReadRecord,
    TraceRecord,
)
from synapse.server.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_app_and_sub():
    """Create main app and return (app, api_v1_sub_app)."""
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_runs.db")
    app = create_app(config)
    # Find the mounted sub-app at /api/v1
    sub_app = None
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            sub_app = route.app
            break
    assert sub_app is not None, "Could not find /api/v1 sub-app"
    return app, sub_app


def _mock_store():
    """Create a mock store with AsyncMock methods."""
    store = MagicMock()
    store.list_runs = AsyncMock(return_value=[])
    store.get_run = AsyncMock(return_value=None)
    store.get_traces = AsyncMock(return_value=[])
    store.get_tool_calls = AsyncMock(return_value=[])
    store.get_llm_interactions = AsyncMock(return_value=[])
    return store


def _sample_run(run_id: str = "run_01", **overrides) -> RunRecord:
    defaults = dict(
        id=run_id,
        agent_name="test-agent",
        status="completed",
        input_data={"prompt": "hello"},
        output_data={"answer": "world"},
        answer="world",
        error=None,
        iteration_count=3,
        model="claude-3",
        strategy="react",
        parent_run_id=None,
        delegation_level=0,
        total_input_tokens=100,
        total_output_tokens=50,
        total_cost_usd=0.001,
        meta={"user": "test"},
        last_progress_at=None,
        failure_reason=None,
        retry_of_run_id=None,
        created_at=datetime(2026, 1, 1, 12, 0, 0),
        updated_at=datetime(2026, 1, 1, 12, 5, 0),
    )
    defaults.update(overrides)
    return RunRecord(**defaults)


def _sample_trace(trace_id: str = "trace_01") -> TraceRecord:
    return TraceRecord(
        id=trace_id,
        role="assistant",
        content="I will help you.",
        order_index=0,
        meta=None,
        created_at=datetime(2026, 1, 1, 12, 0, 0),
    )


def _sample_tool_call(tc_id: str = "tc_01") -> ToolCallReadRecord:
    return ToolCallReadRecord(
        id=tc_id,
        tool_call_id="tcall_01",
        provider_tool_call_id="prov_01",
        tool_name="search",
        target="server",
        params={"query": "hello"},
        result={"data": "found"},
        success=True,
        duration_ms=120,
        iteration_index=0,
        error_message=None,
        created_at=datetime(2026, 1, 1, 12, 1, 0),
    )


def _sample_llm_interaction(li_id: str = "li_01") -> LLMInteractionRecord:
    return LLMInteractionRecord(
        id=li_id,
        iteration_index=0,
        model="claude-3",
        provider="anthropic",
        semantic_request={"messages": []},
        semantic_response={"content": "hi"},
        provider_request=None,
        provider_response=None,
        input_tokens=50,
        output_tokens=25,
        cost_usd=0.0005,
        duration_ms=300,
        created_at=datetime(2026, 1, 1, 12, 2, 0),
    )


# ---------------------------------------------------------------------------
# GET /runs — list runs
# ---------------------------------------------------------------------------


async def test_list_runs_empty_when_no_store():
    """When store is not on app state, return empty list."""
    app, _sub = _make_app_and_sub()
    # Don't set store at all
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["runs"] == []
    assert data["total"] == 0


async def test_list_runs_returns_runs():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    runs = [_sample_run("run_01"), _sample_run("run_02", agent_name="other")]
    store.list_runs = AsyncMock(return_value=runs)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["runs"]) == 2
    assert data["total"] == 2
    assert data["runs"][0]["id"] == "run_01"
    assert data["runs"][1]["agent_name"] == "other"


async def test_list_runs_passes_query_params():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    store.list_runs = AsyncMock(return_value=[])
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/runs",
            params={"limit": 10, "offset": 5, "status": "completed", "tenant_id": "t1"},
        )

    assert resp.status_code == 200
    store.list_runs.assert_awaited_once_with(
        limit=10, offset=5, status="completed", tenant_id="t1"
    )


# ---------------------------------------------------------------------------
# GET /runs/{run_id} — single run
# ---------------------------------------------------------------------------


async def test_get_run_not_found():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    store.get_run = AsyncMock(return_value=None)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/nonexistent")

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


async def test_get_run_returns_run():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    run = _sample_run("run_abc")
    store.get_run = AsyncMock(return_value=run)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_abc")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "run_abc"
    assert data["agent_name"] == "test-agent"
    assert data["status"] == "completed"
    assert data["total_input_tokens"] == 100


async def test_get_run_404_when_no_store():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_abc")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/traces
# ---------------------------------------------------------------------------


async def test_get_traces_returns_traces():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    traces = [_sample_trace("t1"), _sample_trace("t2")]
    store.get_traces = AsyncMock(return_value=traces)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/traces")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["traces"]) == 2
    assert data["traces"][0]["id"] == "t1"
    assert data["traces"][0]["role"] == "assistant"
    store.get_traces.assert_awaited_once_with("run_01")


async def test_get_traces_empty_when_no_store():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/traces")
    assert resp.status_code == 200
    assert resp.json()["traces"] == []


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/tool-calls
# ---------------------------------------------------------------------------


async def test_get_tool_calls_returns_data():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    tcs = [_sample_tool_call("tc1")]
    store.get_tool_calls = AsyncMock(return_value=tcs)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/tool-calls")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["tool_calls"]) == 1
    assert data["tool_calls"][0]["tool_name"] == "search"
    store.get_tool_calls.assert_awaited_once_with("run_01")


async def test_get_tool_calls_empty_when_no_store():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/tool-calls")
    assert resp.status_code == 200
    assert resp.json()["tool_calls"] == []


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/llm-interactions
# ---------------------------------------------------------------------------


async def test_get_llm_interactions_returns_data():
    app, sub = _make_app_and_sub()
    store = _mock_store()
    interactions = [_sample_llm_interaction("li1")]
    store.get_llm_interactions = AsyncMock(return_value=interactions)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/llm-interactions")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["llm_interactions"]) == 1
    assert data["llm_interactions"][0]["model"] == "claude-3"
    store.get_llm_interactions.assert_awaited_once_with("run_01")


async def test_get_llm_interactions_empty_when_no_store():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/llm-interactions")
    assert resp.status_code == 200
    assert resp.json()["llm_interactions"] == []


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/signals
# ---------------------------------------------------------------------------


async def test_get_signals_empty_when_no_store():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/runs/run_01/signals")
    assert resp.status_code == 200
    assert resp.json()["signals"] == []


# ---------------------------------------------------------------------------
# POST /runs — create run (stub kept for forward compatibility)
# ---------------------------------------------------------------------------


async def test_create_run_stub():
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/v1/runs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["run_id"] == "stub"
    assert data["status"] == "created"
