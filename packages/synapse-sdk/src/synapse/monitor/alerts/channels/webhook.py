"""Generic webhook notification channel."""
from __future__ import annotations

import logging

import httpx

from synapse.core.types import AlertEvent

logger = logging.getLogger(__name__)


class WebhookChannel:
    def __init__(self, url: str, headers: dict[str, str] | None = None) -> None:
        self._url = url
        self._headers = headers or {}

    async def send(self, event: AlertEvent) -> bool:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    self._url,
                    json={
                        "rule_id": event.rule_id,
                        "triggered_at": event.triggered_at.isoformat() if event.triggered_at else None,
                        "matched_run_ids": event.matched_run_ids,
                        "data": event.data,
                    },
                    headers=self._headers,
                    timeout=10.0,
                )
                return resp.status_code < 400
        except Exception:
            logger.exception("Webhook notification failed to %s", self._url)
            return False
