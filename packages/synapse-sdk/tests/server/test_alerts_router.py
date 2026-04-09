"""Tests for the alerts router."""
from __future__ import annotations

import datetime
from contextlib import asynccontextmanager
from typing import Any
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
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_alerts.db")
    app = create_app(config)
    sub_app = None
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            sub_app = route.app
            break
    assert sub_app is not None, "Could not find /api/v1 sub-app"
    return app, sub_app


def _make_alert_rule_row(
    rule_id: str = "rule_01",
    name: str = "High error rate",
    signal_name: str = "error_rate",
    mode: str = "threshold",
    config: dict[str, Any] | None = None,
    notification_channel: dict[str, Any] | None = None,
    enabled: bool = True,
) -> MagicMock:
    """Create a mock AlertRuleRecord row."""
    row = MagicMock()
    row.id = rule_id
    row.name = name
    row.signal_name = signal_name
    row.mode = mode
    row.config = config or {"threshold": 0.9}
    row.notification_channel = notification_channel or {"type": "webhook"}
    row.enabled = enabled
    row.created_at = datetime.datetime(2026, 1, 1, 12, 0, 0)
    row.updated_at = datetime.datetime(2026, 1, 1, 12, 5, 0)
    return row


def _make_alert_event_row(
    event_id: str = "evt_01",
    rule_id: str = "rule_01",
    notification_status: str = "pending",
    data: dict[str, Any] | None = None,
) -> MagicMock:
    """Create a mock AlertEventRecord row."""
    row = MagicMock()
    row.id = event_id
    row.rule_id = rule_id
    row.triggered_at = datetime.datetime(2026, 1, 2, 8, 0, 0)
    row.matched_run_ids = ["run_01", "run_02"]
    row.notification_status = notification_status
    row.data = data or {"detail": "threshold exceeded"}
    return row


def _mock_store_with_session(session: MagicMock) -> MagicMock:
    """Create a mock store whose _session_factory yields the given session."""
    store = MagicMock()

    @asynccontextmanager
    async def _session_factory():
        yield session

    store._session_factory = _session_factory
    return store


def _mock_session(execute_result: Any = None) -> MagicMock:
    """Create a mock async session."""
    session = MagicMock()
    result_mock = MagicMock()
    if execute_result is not None:
        result_mock.scalars.return_value.all.return_value = execute_result
        result_mock.scalar_one_or_none.return_value = execute_result if not isinstance(execute_result, list) else None
    else:
        result_mock.scalars.return_value.all.return_value = []
        result_mock.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result_mock)
    session.commit = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.refresh = AsyncMock()
    return session


# ---------------------------------------------------------------------------
# POST /alerts — create alert rule
# ---------------------------------------------------------------------------


class TestCreateAlertRule:
    """Tests for POST /alerts."""

    async def test_create_alert_rule_no_store_returns_503(self):
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/alerts",
                json={"name": "test", "signal_name": "error_rate"},
            )
        assert resp.status_code == 503

    async def test_create_alert_rule_success(self):
        app, sub = _make_app_and_sub()
        session = _mock_session()

        # After add + commit + refresh, the session should have the record
        # We mock refresh to populate the created row attributes
        async def fake_refresh(obj):
            obj.created_at = datetime.datetime(2026, 1, 1, 12, 0, 0)
            obj.updated_at = datetime.datetime(2026, 1, 1, 12, 0, 0)

        session.refresh = AsyncMock(side_effect=fake_refresh)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/alerts",
                json={
                    "name": "High error rate",
                    "signal_name": "error_rate",
                    "mode": "threshold",
                    "config": {"threshold": 0.9},
                    "notification_channel": {"type": "webhook"},
                    "enabled": True,
                },
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "High error rate"
        assert data["signal_name"] == "error_rate"
        assert data["mode"] == "threshold"
        assert data["enabled"] is True
        assert "id" in data
        session.add.assert_called_once()
        session.commit.assert_awaited_once()

    async def test_create_alert_rule_defaults(self):
        """Verify defaults for mode, config, notification_channel, enabled."""
        app, sub = _make_app_and_sub()
        session = _mock_session()

        async def fake_refresh(obj):
            obj.created_at = datetime.datetime(2026, 1, 1, 12, 0, 0)
            obj.updated_at = datetime.datetime(2026, 1, 1, 12, 0, 0)

        session.refresh = AsyncMock(side_effect=fake_refresh)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/v1/alerts",
                json={"name": "basic", "signal_name": "sentiment"},
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["mode"] == "threshold"
        assert data["enabled"] is True


# ---------------------------------------------------------------------------
# GET /alerts — list alert rules
# ---------------------------------------------------------------------------


class TestListAlertRules:
    """Tests for GET /alerts."""

    async def test_list_alerts_no_store(self):
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts")
        assert resp.status_code == 200
        data = resp.json()
        assert data["rules"] == []
        assert data["total"] == 0

    async def test_list_alerts_returns_rules(self):
        app, sub = _make_app_and_sub()
        rules = [_make_alert_rule_row("r1"), _make_alert_rule_row("r2", name="Low quality")]
        session = _mock_session(execute_result=rules)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["rules"]) == 2
        assert data["total"] == 2
        assert data["rules"][0]["id"] == "r1"
        assert data["rules"][1]["name"] == "Low quality"

    async def test_list_alerts_filter_enabled(self):
        """Filter by enabled=true should pass through."""
        app, sub = _make_app_and_sub()
        rules = [_make_alert_rule_row("r1", enabled=True)]
        session = _mock_session(execute_result=rules)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts", params={"enabled": "true"})

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["rules"]) == 1

    async def test_list_alerts_filter_signal_name(self):
        """Filter by signal_name."""
        app, sub = _make_app_and_sub()
        rules = [_make_alert_rule_row("r1", signal_name="sentiment")]
        session = _mock_session(execute_result=rules)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts", params={"signal_name": "sentiment"})

        assert resp.status_code == 200
        assert len(resp.json()["rules"]) == 1


# ---------------------------------------------------------------------------
# PUT /alerts/{alert_id} — update alert rule
# ---------------------------------------------------------------------------


class TestUpdateAlertRule:
    """Tests for PUT /alerts/{alert_id}."""

    async def test_update_no_store_returns_503(self):
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.put(
                "/api/v1/alerts/rule_01",
                json={"name": "updated"},
            )
        assert resp.status_code == 503

    async def test_update_not_found(self):
        app, sub = _make_app_and_sub()
        session = _mock_session()
        # scalar_one_or_none returns None => not found
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=result_mock)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.put(
                "/api/v1/alerts/nonexistent",
                json={"name": "updated"},
            )
        assert resp.status_code == 404

    async def test_update_success(self):
        app, sub = _make_app_and_sub()
        rule = _make_alert_rule_row("rule_01")
        session = _mock_session()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = rule
        session.execute = AsyncMock(return_value=result_mock)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.put(
                "/api/v1/alerts/rule_01",
                json={"name": "Updated name", "enabled": False},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == "rule_01"
        session.commit.assert_awaited_once()


# ---------------------------------------------------------------------------
# DELETE /alerts/{alert_id} — delete alert rule
# ---------------------------------------------------------------------------


class TestDeleteAlertRule:
    """Tests for DELETE /alerts/{alert_id}."""

    async def test_delete_no_store_returns_503(self):
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.delete("/api/v1/alerts/rule_01")
        assert resp.status_code == 503

    async def test_delete_not_found(self):
        app, sub = _make_app_and_sub()
        session = _mock_session()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session.execute = AsyncMock(return_value=result_mock)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.delete("/api/v1/alerts/nonexistent")
        assert resp.status_code == 404

    async def test_delete_success(self):
        app, sub = _make_app_and_sub()
        rule = _make_alert_rule_row("rule_01")
        session = _mock_session()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = rule
        session.execute = AsyncMock(return_value=result_mock)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.delete("/api/v1/alerts/rule_01")

        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "deleted"
        assert data["id"] == "rule_01"
        await session.delete(rule)
        session.commit.assert_awaited()


# ---------------------------------------------------------------------------
# GET /alerts/{alert_id}/events — list events for a rule
# ---------------------------------------------------------------------------


class TestListAlertEvents:
    """Tests for GET /alerts/{alert_id}/events."""

    async def test_events_no_store(self):
        app, _sub = _make_app_and_sub()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts/rule_01/events")
        assert resp.status_code == 200
        data = resp.json()
        assert data["events"] == []
        assert data["total"] == 0

    async def test_events_returns_data(self):
        app, sub = _make_app_and_sub()
        events = [
            _make_alert_event_row("e1", "rule_01"),
            _make_alert_event_row("e2", "rule_01", notification_status="sent"),
        ]
        session = _mock_session(execute_result=events)
        store = _mock_store_with_session(session)
        sub.state.store = store

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/v1/alerts/rule_01/events")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["events"]) == 2
        assert data["total"] == 2
        assert data["events"][0]["id"] == "e1"
        assert data["events"][1]["notification_status"] == "sent"
