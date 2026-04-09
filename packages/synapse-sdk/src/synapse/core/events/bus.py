# packages/synapse-sdk/src/synapse/core/events/bus.py
"""In-process event transport — async queues within one process."""
from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any, Callable, Protocol, runtime_checkable

logger = logging.getLogger(__name__)

Unsubscribe = Callable[[], None]


@runtime_checkable
class EventTransport(Protocol):
    """Pluggable event delivery backend."""
    async def emit(self, channel: str, data: dict[str, Any]) -> None: ...
    def subscribe(self, channel: str, handler: Callable[[dict[str, Any]], Any]) -> Unsubscribe: ...


class InProcessTransport:
    """Default transport. Async event dispatch within a single process."""
    def __init__(self) -> None:
        self._handlers: dict[str, list[Callable]] = defaultdict(list)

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
                logger.exception("Event handler error on channel %s", channel)
