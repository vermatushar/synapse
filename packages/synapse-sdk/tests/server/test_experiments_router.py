"""Tests for the experiments router."""
from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from synapse.core.config import SynapseConfig
from synapse.server.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_app_and_sub():
    """Create main app and return (app, api_v1_sub_app)."""
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_experiments.db")
    app = create_app(config)
    sub_app = None
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            sub_app = route.app
            break
    assert sub_app is not None, "Could not find /api/v1 sub-app"
    return app, sub_app


def _mock_experiment(
    exp_id: str = "exp_01",
    name: str = "test-experiment",
    status: str = "active",
    **overrides,
) -> MagicMock:
    """Create a mock ExperimentRecord ORM object."""
    exp = MagicMock()
    exp.id = exp_id
    exp.name = name
    exp.description = overrides.get("description", "A test experiment")
    exp.variants = overrides.get("variants", [{"name": "control"}, {"name": "treatment"}])
    exp.allocation = overrides.get("allocation", {"control": 0.5, "treatment": 0.5})
    exp.status = status
    exp.created_at = overrides.get("created_at", datetime(2026, 1, 1, 12, 0, 0))
    exp.updated_at = overrides.get("updated_at", datetime(2026, 1, 1, 12, 0, 0))
    return exp


class _FakeResult:
    """Mimics SQLAlchemy result object."""

    def __init__(self, rows=None, scalar_value=None):
        self._rows = rows or []
        self._scalar_value = scalar_value

    def scalars(self):
        return self

    def all(self):
        return self._rows

    def first(self):
        return self._rows[0] if self._rows else None

    def scalar_one_or_none(self):
        return self._scalar_value


class _FakeGroupedResult:
    """Mimics a SQLAlchemy grouped-by result for the report endpoint."""

    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


def _mock_store_with_session(session_mock):
    """Create a mock store whose _session_factory yields the given session mock."""
    store = MagicMock()

    class _SessionCtx:
        async def __aenter__(self):
            return session_mock

        async def __aexit__(self, *args):
            pass

    store._session_factory.return_value = _SessionCtx()
    return store


# ---------------------------------------------------------------------------
# POST /experiments  -- create experiment
# ---------------------------------------------------------------------------


async def test_create_experiment_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/experiments",
            json={
                "name": "my-exp",
                "variants": [{"name": "control"}, {"name": "treatment"}],
                "allocation": {"control": 0.5, "treatment": 0.5},
            },
        )
    assert resp.status_code == 503


async def test_create_experiment_success():
    """Create an experiment and get it back."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    session.commit = AsyncMock()
    session.add = MagicMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/experiments",
            json={
                "name": "my-exp",
                "description": "testing",
                "variants": [{"name": "control"}, {"name": "treatment"}],
                "allocation": {"control": 0.5, "treatment": 0.5},
            },
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "my-exp"
    assert data["description"] == "testing"
    assert data["status"] == "active"
    assert "id" in data
    assert len(data["id"]) == 26
    session.add.assert_called_once()
    session.commit.assert_awaited_once()


async def test_create_experiment_validation_error():
    """Missing required fields should return 422."""
    app, sub = _make_app_and_sub()
    session = AsyncMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/experiments",
            json={"description": "no name or variants"},
        )
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /experiments  -- list experiments
# ---------------------------------------------------------------------------


async def test_list_experiments_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments")
    assert resp.status_code == 503


async def test_list_experiments_empty():
    """Return empty list when no experiments exist."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments")

    assert resp.status_code == 200
    data = resp.json()
    assert data["experiments"] == []
    assert data["total"] == 0


async def test_list_experiments_with_results():
    """Return experiments from the DB."""
    app, sub = _make_app_and_sub()

    exp1 = _mock_experiment("exp_01", "experiment-a")
    exp2 = _mock_experiment("exp_02", "experiment-b", status="paused")

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[exp1, exp2]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["experiments"]) == 2
    assert data["total"] == 2
    assert data["experiments"][0]["id"] == "exp_01"
    assert data["experiments"][1]["status"] == "paused"


async def test_list_experiments_with_status_filter():
    """Filter experiments by status query param."""
    app, sub = _make_app_and_sub()

    exp1 = _mock_experiment("exp_01", "experiment-a", status="active")

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[exp1]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments", params={"status": "active"})

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["experiments"]) == 1
    assert data["experiments"][0]["status"] == "active"


# ---------------------------------------------------------------------------
# GET /experiments/{experiment_id}  -- get single experiment
# ---------------------------------------------------------------------------


async def test_get_experiment_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/exp_01")
    assert resp.status_code == 503


async def test_get_experiment_not_found():
    """Return 404 when experiment does not exist."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/nonexistent")

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


async def test_get_experiment_success():
    """Return experiment details when found."""
    app, sub = _make_app_and_sub()

    exp = _mock_experiment("exp_abc", "my-experiment")

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[exp]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/exp_abc")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "exp_abc"
    assert data["name"] == "my-experiment"
    assert data["status"] == "active"


# ---------------------------------------------------------------------------
# PUT /experiments/{experiment_id}  -- update experiment
# ---------------------------------------------------------------------------


async def test_update_experiment_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.put(
            "/api/v1/experiments/exp_01",
            json={"status": "paused"},
        )
    assert resp.status_code == 503


async def test_update_experiment_not_found():
    """Return 404 when experiment does not exist."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[]))
    session.commit = AsyncMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.put(
            "/api/v1/experiments/nonexistent",
            json={"status": "paused"},
        )

    assert resp.status_code == 404


async def test_update_experiment_success():
    """Update experiment fields."""
    app, sub = _make_app_and_sub()

    exp = _mock_experiment("exp_01", "experiment-a", status="active")

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[exp]))
    session.commit = AsyncMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.put(
            "/api/v1/experiments/exp_01",
            json={"status": "paused", "description": "updated desc"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "exp_01"
    # The mock fields are set directly
    assert exp.status == "paused"
    assert exp.description == "updated desc"


# ---------------------------------------------------------------------------
# DELETE /experiments/{experiment_id}  -- delete experiment
# ---------------------------------------------------------------------------


async def test_delete_experiment_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/api/v1/experiments/exp_01")
    assert resp.status_code == 503


async def test_delete_experiment_not_found():
    """Return 404 when experiment does not exist."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[]))
    session.delete = AsyncMock()
    session.commit = AsyncMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/api/v1/experiments/nonexistent")

    assert resp.status_code == 404


async def test_delete_experiment_success():
    """Delete an experiment."""
    app, sub = _make_app_and_sub()

    exp = _mock_experiment("exp_01", "experiment-a")

    session = AsyncMock()
    session.execute = AsyncMock(return_value=_FakeResult(rows=[exp]))
    session.delete = AsyncMock()
    session.commit = AsyncMock()
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/api/v1/experiments/exp_01")

    assert resp.status_code == 200
    data = resp.json()
    assert data["deleted"] is True
    assert data["id"] == "exp_01"
    session.delete.assert_awaited_once_with(exp)
    session.commit.assert_awaited_once()


# ---------------------------------------------------------------------------
# GET /experiments/{experiment_id}/report  -- experiment report
# ---------------------------------------------------------------------------


async def test_report_no_store():
    """When store is not on app state, return 503."""
    app, _sub = _make_app_and_sub()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/exp_01/report")
    assert resp.status_code == 503


async def test_report_experiment_not_found():
    """Return 404 when experiment does not exist."""
    app, sub = _make_app_and_sub()

    session = AsyncMock()
    # First execute: experiment lookup -> not found
    session.execute = AsyncMock(return_value=_FakeResult(rows=[]))
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/nonexistent/report")

    assert resp.status_code == 404


async def test_report_success():
    """Return variant assignment counts."""
    app, sub = _make_app_and_sub()

    exp = _mock_experiment("exp_01", "experiment-a")

    # Mock two execute calls: first for experiment lookup, second for variant counts
    call_count = 0

    async def _side_effect(stmt):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # experiment lookup
            return _FakeResult(rows=[exp])
        else:
            # variant assignment counts
            row1 = MagicMock()
            row1.variant_name = "control"
            row1.count = 10
            row2 = MagicMock()
            row2.variant_name = "treatment"
            row2.count = 8
            return _FakeGroupedResult(rows=[row1, row2])

    session = AsyncMock()
    session.execute = AsyncMock(side_effect=_side_effect)
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/exp_01/report")

    assert resp.status_code == 200
    data = resp.json()
    assert data["experiment_id"] == "exp_01"
    assert data["total_assignments"] == 18
    assert data["variant_counts"]["control"] == 10
    assert data["variant_counts"]["treatment"] == 8


async def test_report_empty_assignments():
    """Report with no variant assignments."""
    app, sub = _make_app_and_sub()

    exp = _mock_experiment("exp_01", "experiment-a")

    call_count = 0

    async def _side_effect(stmt):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _FakeResult(rows=[exp])
        else:
            return _FakeGroupedResult(rows=[])

    session = AsyncMock()
    session.execute = AsyncMock(side_effect=_side_effect)
    store = _mock_store_with_session(session)
    sub.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/experiments/exp_01/report")

    assert resp.status_code == 200
    data = resp.json()
    assert data["experiment_id"] == "exp_01"
    assert data["total_assignments"] == 0
    assert data["variant_counts"] == {}
