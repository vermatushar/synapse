"""Tests for alert engine."""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
from synapse.core.types import SignalResult, AlertEvent


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_active_alert_rules = AsyncMock(return_value=[
        MagicMock(
            id="rule_1", name="High failure", signal_name="task_failure",
            mode="threshold", config={"threshold": 3, "window_minutes": 60},
            notification_channel={"type": "webhook", "url": "https://example.com/hook"},
            enabled=True,
        ),
        MagicMock(
            id="rule_2", name="Any jailbreak", signal_name="jailbreaking",
            mode="match", config={},
            notification_channel={"type": "slack", "webhook_url": "https://hooks.slack.com/..."},
            enabled=True,
        ),
    ])
    store.count_signals_in_window = AsyncMock(return_value=4)
    store.record_alert_event = AsyncMock()
    return store


async def test_alert_engine_threshold_fires(mock_store):
    from synapse.monitor.alerts.engine import AlertEngine
    engine = AlertEngine(store=mock_store)
    signal = SignalResult(signal_name="task_failure", matched=True, confidence=0.9, explanation="failed")
    events = await engine.evaluate(signal, "run_1")
    assert len(events) == 1
    assert events[0].rule_id == "rule_1"


async def test_alert_engine_match_fires(mock_store):
    from synapse.monitor.alerts.engine import AlertEngine
    engine = AlertEngine(store=mock_store)
    signal = SignalResult(signal_name="jailbreaking", matched=True, confidence=0.95, explanation="injection detected")
    events = await engine.evaluate(signal, "run_1")
    assert any(e.rule_id == "rule_2" for e in events)


async def test_alert_engine_no_fire_for_unmatched_signal(mock_store):
    from synapse.monitor.alerts.engine import AlertEngine
    engine = AlertEngine(store=mock_store)
    signal = SignalResult(signal_name="wins", matched=True, confidence=0.8, explanation="good")
    events = await engine.evaluate(signal, "run_1")
    assert len(events) == 0


async def test_webhook_channel_sends():
    from synapse.monitor.alerts.channels.webhook import WebhookChannel
    channel = WebhookChannel(url="https://example.com/hook")
    event = AlertEvent(
        rule_id="rule_1", triggered_at=datetime.utcnow(),
        matched_run_ids=["run_1"], notification_status="pending",
        data={"summary": "test alert"},
    )
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = MagicMock(status_code=200)
        success = await channel.send(event)
        assert success is True
        mock_post.assert_called_once()
