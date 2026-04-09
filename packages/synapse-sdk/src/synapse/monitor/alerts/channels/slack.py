"""Slack webhook notification channel."""
from __future__ import annotations

import logging

import httpx

from synapse.core.types import AlertEvent

logger = logging.getLogger(__name__)


class SlackChannel:
    def __init__(self, webhook_url: str) -> None:
        self._webhook_url = webhook_url

    async def send(self, event: AlertEvent) -> bool:
        summary = event.data.get("summary", f"Alert triggered: {event.rule_id}")
        run_count = len(event.matched_run_ids)
        triggered = event.triggered_at.isoformat() if event.triggered_at else "unknown"
        payload = {
            "text": f":rotating_light: *{summary}*",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": (
                            f":rotating_light: *{summary}*\n"
                            f"Affected runs: {run_count}\n"
                            f"Triggered at: {triggered}"
                        ),
                    },
                }
            ],
        }
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(self._webhook_url, json=payload, timeout=10.0)
                return resp.status_code < 400
        except Exception:
            logger.exception("Slack notification failed")
            return False
