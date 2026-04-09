"""Notification channel protocol."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from synapse.core.types import AlertEvent


@runtime_checkable
class NotificationChannel(Protocol):
    async def send(self, event: AlertEvent) -> bool: ...
