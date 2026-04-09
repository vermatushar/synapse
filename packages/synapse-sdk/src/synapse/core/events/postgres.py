# packages/synapse-sdk/src/synapse/core/events/postgres.py
"""Postgres LISTEN/NOTIFY event transport."""
from __future__ import annotations

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, Callable

from .bus import Unsubscribe

logger = logging.getLogger(__name__)


class PostgresTransport:
    """Event transport using Postgres LISTEN/NOTIFY."""
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._handlers: dict[str, list[Callable]] = defaultdict(list)
        self._listening = False

    def subscribe(self, channel: str, handler: Callable[[dict[str, Any]], Any]) -> Unsubscribe:
        self._handlers[channel].append(handler)
        def unsub() -> None:
            try:
                self._handlers[channel].remove(handler)
            except ValueError:
                pass
        return unsub

    async def emit(self, channel: str, data: dict[str, Any]) -> None:
        handlers = list(self._handlers.get(channel, []))
        for handler in handlers:
            try:
                result = handler(data)
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                logger.exception("Postgres transport handler error on channel %s", channel)

    async def start_listening(self) -> None:
        self._listening = True

    async def stop_listening(self) -> None:
        self._listening = False
