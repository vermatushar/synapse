"""Alert engine — evaluates rules against detected signals."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from synapse.core.types import AlertEvent, SignalResult

from .channels.slack import SlackChannel
from .channels.webhook import WebhookChannel

logger = logging.getLogger(__name__)


class AlertEngine:
    def __init__(self, store: Any) -> None:
        self._store = store

    async def evaluate(self, signal: SignalResult, run_id: str) -> list[AlertEvent]:
        if not signal.matched:
            return []

        rules = await self._store.get_active_alert_rules()
        events: list[AlertEvent] = []

        for rule in rules:
            if rule.signal_name != signal.signal_name:
                continue
            if not rule.enabled:
                continue

            if rule.mode == "match":
                event = AlertEvent(
                    rule_id=rule.id,
                    triggered_at=datetime.utcnow(),
                    matched_run_ids=[run_id],
                    notification_status="pending",
                    data={"summary": f"{rule.name}: {signal.explanation}"},
                )
                events.append(event)
            elif rule.mode == "threshold":
                config = rule.config if isinstance(rule.config, dict) else {}
                threshold = config.get("threshold", 1)
                window_minutes = config.get("window_minutes", 60)
                count = await self._store.count_signals_in_window(
                    signal_name=signal.signal_name,
                    window_minutes=window_minutes,
                )
                if count >= threshold:
                    event = AlertEvent(
                        rule_id=rule.id,
                        triggered_at=datetime.utcnow(),
                        matched_run_ids=[run_id],
                        notification_status="pending",
                        data={
                            "summary": (
                                f"{rule.name}: {count} occurrences in "
                                f"{window_minutes}min (threshold: {threshold})"
                            )
                        },
                    )
                    events.append(event)

        for event in events:
            await self._store.record_alert_event(
                rule_id=event.rule_id,
                triggered_at=event.triggered_at,
                matched_run_ids=event.matched_run_ids,
                notification_status="pending",
                data=event.data,
            )

        return events

    async def notify(self, event: AlertEvent, channel_config: dict[str, Any]) -> None:
        channel_type = channel_config.get("type", "webhook")
        try:
            if channel_type == "slack":
                channel = SlackChannel(webhook_url=channel_config["webhook_url"])
            elif channel_type == "webhook":
                channel = WebhookChannel(url=channel_config["url"])
            else:
                logger.warning("Unknown channel type: %s", channel_type)
                return

            success = await channel.send(event)
            event.notification_status = "sent" if success else "failed"
        except Exception:
            logger.exception("Notification failed for alert %s", event.rule_id)
            event.notification_status = "failed"
