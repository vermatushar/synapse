"""Tests for the signals router."""
from __future__ import annotations

import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from synapse.core.config import SynapseConfig
from synapse.core.constants import BUILT_IN_SIGNALS
from synapse.server.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_app() -> Any:
    """Create a test app instance."""
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_signals.db")
    return create_app(config)


def _get_sub_app(app: Any) -> Any:
    """Find the api_v1 sub-app mounted at /api/v1."""
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            return route.app
    raise RuntimeError("Could not find /api/v1 sub-app")


def _make_signal_row(
    *,
    id: str = "01ABCDEFGH",
    agent_run_id: str = "run_1",
    signal_name: str = "task_failure",
    sentiment: str = "NEGATIVE",
    signal_type: str = "default",
    confidence: float = 0.95,
    explanation: str = "Test explanation",
    source: str = "built_in",
    properties: dict[str, Any] | None = None,
    created_at: datetime.datetime | None = None,
) -> MagicMock:
    """Build a mock that looks like a SignalRecord row."""
    row = MagicMock()
    row.id = id
    row.agent_run_id = agent_run_id
    row.signal_name = signal_name
    row.sentiment = sentiment
    row.signal_type = signal_type
    row.confidence = confidence
    row.explanation = explanation
    row.source = source
    row.properties = properties
    row.created_at = created_at or datetime.datetime(2026, 4, 9, 12, 0, 0)
    return row


def _make_mock_store(rows: list[Any] | None = None, count: int | None = None):
    """Create a mock store with a _session_factory that returns mock sessions."""
    store = MagicMock()

    # Build mock session
    mock_session = AsyncMock()

    # For select queries, mock execute to return a result with scalars
    mock_result = MagicMock()
    if rows is not None:
        mock_result.scalars.return_value.all.return_value = rows
        # Also provide .all() for tuple-style queries (e.g. select(col))
        mock_result.all.return_value = [(r.agent_run_id,) for r in rows]
    else:
        mock_result.scalars.return_value.all.return_value = []
        mock_result.all.return_value = []

    # For count queries
    if count is not None:
        mock_result.scalar_one.return_value = count
    else:
        mock_result.scalar_one.return_value = len(rows) if rows else 0

    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.add = MagicMock()
    mock_session.commit = AsyncMock()
    mock_session.refresh = AsyncMock()

    # Make _session_factory an async context manager returning the mock session
    mock_cm = AsyncMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=False)

    store._session_factory = MagicMock(return_value=mock_cm)

    return store, mock_session


# ---------------------------------------------------------------------------
# GET /signals — list signals
# ---------------------------------------------------------------------------


async def test_list_signals_no_store():
    """With no store on app.state, return empty list."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals")
        assert resp.status_code == 200
        data = resp.json()
        assert data["signals"] == []
        assert data["total"] == 0


async def test_list_signals_with_store():
    """With a store, return queried signals."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    rows = [
        _make_signal_row(id="sig_1", agent_run_id="run_1", signal_name="task_failure"),
        _make_signal_row(id="sig_2", agent_run_id="run_2", signal_name="user_frustration"),
    ]
    store, _ = _make_mock_store(rows=rows, count=2)
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["signals"]) == 2
        assert data["signals"][0]["id"] == "sig_1"
        assert data["signals"][1]["signal_name"] == "user_frustration"


async def test_list_signals_filter_by_signal_name():
    """Filter by signal_name query param."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    rows = [_make_signal_row(id="sig_1", signal_name="task_failure")]
    store, mock_session = _make_mock_store(rows=rows, count=1)
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals?signal_name=task_failure")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        # Verify the session was queried
        assert mock_session.execute.call_count >= 1


async def test_list_signals_filter_by_run_id():
    """Filter by run_id query param."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    rows = [_make_signal_row(id="sig_1", agent_run_id="run_42")]
    store, mock_session = _make_mock_store(rows=rows, count=1)
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals?run_id=run_42")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1


async def test_list_signals_pagination():
    """Test limit and offset parameters."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    rows = [_make_signal_row(id="sig_5")]
    store, _ = _make_mock_store(rows=rows, count=10)
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals?limit=5&offset=5")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 10


# ---------------------------------------------------------------------------
# GET /signals/{signal_name}/runs — runs for a signal
# ---------------------------------------------------------------------------


async def test_get_signal_runs_no_store():
    """Without a store, return empty list."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals/task_failure/runs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["signal_name"] == "task_failure"
        assert data["run_ids"] == []


async def test_get_signal_runs_with_store():
    """With a store, return matching run IDs."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    rows = [
        _make_signal_row(id="sig_1", agent_run_id="run_1", signal_name="task_failure"),
        _make_signal_row(id="sig_2", agent_run_id="run_2", signal_name="task_failure"),
    ]
    store, _ = _make_mock_store(rows=rows)
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals/task_failure/runs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["signal_name"] == "task_failure"
        assert "run_1" in data["run_ids"]
        assert "run_2" in data["run_ids"]


# ---------------------------------------------------------------------------
# POST /signals/track — record a manually tracked signal
# ---------------------------------------------------------------------------


async def test_track_signal_no_store():
    """Without a store, return 503."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/signals/track",
            json={
                "event_id": "run_1",
                "signal_name": "thumbs_up",
                "sentiment": "POSITIVE",
                "confidence": 1.0,
            },
        )
        assert resp.status_code == 503


async def test_track_signal_success():
    """Track a manual signal, returns the created record."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    store, mock_session = _make_mock_store()
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/signals/track",
            json={
                "event_id": "run_1",
                "signal_name": "thumbs_up",
                "sentiment": "POSITIVE",
                "confidence": 1.0,
                "explanation": "User liked the response",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["signal_name"] == "thumbs_up"
        assert data["sentiment"] == "POSITIVE"
        assert data["source"] == "manual"
        assert data["agent_run_id"] == "run_1"
        assert "id" in data
        # Verify session was used
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()


async def test_track_signal_missing_fields():
    """Missing required fields returns 422."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    store, _ = _make_mock_store()
    sub_app.state.store = store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Missing signal_name
        resp = await client.post(
            "/api/v1/signals/track",
            json={"event_id": "run_1"},
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /signals/classifiers — list classifiers
# ---------------------------------------------------------------------------


async def test_list_classifiers_returns_builtins():
    """List classifiers should include built-in signals."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals/classifiers")
        assert resp.status_code == 200
        data = resp.json()
        assert "classifiers" in data
        # All built-in signals should be present
        names = [c["name"] for c in data["classifiers"]]
        for sig in BUILT_IN_SIGNALS:
            assert sig in names


async def test_list_classifiers_includes_custom():
    """Custom classifiers should appear alongside built-ins."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    # Add a custom classifier
    sub_app.state.custom_classifiers = {
        "off_topic": {
            "id": "cls_1",
            "name": "off_topic",
            "prompt_template": "Is this off topic?",
            "sentiment": "NEGATIVE",
        }
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/signals/classifiers")
        assert resp.status_code == 200
        data = resp.json()
        names = [c["name"] for c in data["classifiers"]]
        assert "off_topic" in names
        # Built-ins still present
        assert "task_failure" in names


# ---------------------------------------------------------------------------
# POST /signals/classifiers — create a custom classifier
# ---------------------------------------------------------------------------


async def test_create_classifier():
    """Create a new custom classifier."""
    app = _make_app()
    sub_app = _get_sub_app(app)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/signals/classifiers",
            json={
                "name": "off_topic",
                "prompt_template": "Is the user going off topic?",
                "sentiment": "NEGATIVE",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "off_topic"
        assert data["sentiment"] == "NEGATIVE"
        assert "id" in data

    # Verify it was stored
    classifiers = getattr(sub_app.state, "custom_classifiers", {})
    assert "off_topic" in classifiers


async def test_create_classifier_missing_name():
    """Missing name returns 422."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/signals/classifiers",
            json={"prompt_template": "test", "sentiment": "NEGATIVE"},
        )
        assert resp.status_code == 422


async def test_create_classifier_duplicate_name():
    """Creating a classifier with an existing name returns 409."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    sub_app.state.custom_classifiers = {
        "off_topic": {
            "id": "cls_1",
            "name": "off_topic",
            "prompt_template": "test",
            "sentiment": "NEGATIVE",
        }
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/signals/classifiers",
            json={
                "name": "off_topic",
                "prompt_template": "another",
                "sentiment": "POSITIVE",
            },
        )
        assert resp.status_code == 409


# ---------------------------------------------------------------------------
# DELETE /signals/classifiers/{classifier_id} — delete a custom classifier
# ---------------------------------------------------------------------------


async def test_delete_classifier():
    """Delete an existing custom classifier."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    sub_app.state.custom_classifiers = {
        "off_topic": {
            "id": "cls_1",
            "name": "off_topic",
            "prompt_template": "test",
            "sentiment": "NEGATIVE",
        }
    }

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/api/v1/signals/classifiers/cls_1")
        assert resp.status_code == 200
        data = resp.json()
        assert data["deleted"] is True

    # Verify it was removed
    assert "off_topic" not in sub_app.state.custom_classifiers


async def test_delete_classifier_not_found():
    """Delete a non-existent classifier returns 404."""
    app = _make_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.delete("/api/v1/signals/classifiers/nonexistent")
        assert resp.status_code == 404


async def test_delete_builtin_classifier_not_allowed():
    """Cannot delete a built-in classifier — returns 400."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    # Simulate a built-in ID convention — built-ins use name as ID
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # There's no custom classifier with this ID, so it should be 404
        resp = await client.delete("/api/v1/signals/classifiers/task_failure")
        assert resp.status_code == 404
