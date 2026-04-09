# packages/synapse-sdk/src/synapse/core/events/__init__.py
"""Event transport — resolve the right backend based on config."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .bus import EventTransport, InProcessTransport, Unsubscribe

if TYPE_CHECKING:
    from synapse.core.config import SynapseConfig

__all__ = ["EventTransport", "InProcessTransport", "Unsubscribe", "resolve_transport"]


def resolve_transport(config: SynapseConfig) -> EventTransport:
    """Auto-resolve event transport from config.
    Priority: Redis > Postgres LISTEN/NOTIFY > InProcess.
    """
    if config.redis_url:
        from .redis import RedisTransport
        return RedisTransport(config.redis_url)
    if config.is_postgres:
        from .postgres import PostgresTransport
        return PostgresTransport(config.database_url)
    return InProcessTransport()
