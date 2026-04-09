# packages/synapse-sdk/tests/core/test_events.py
"""Tests for synapse.core.events — EventTransport implementations."""
import asyncio
import pytest


@pytest.fixture
def in_process_transport():
    from synapse.core.events.bus import InProcessTransport
    return InProcessTransport()


async def test_in_process_emit_and_subscribe(in_process_transport):
    received = []
    async def handler(data: dict):
        received.append(data)
    in_process_transport.subscribe("test.event", handler)
    await in_process_transport.emit("test.event", {"key": "value"})
    await asyncio.sleep(0.01)
    assert len(received) == 1
    assert received[0] == {"key": "value"}


async def test_in_process_unsubscribe(in_process_transport):
    received = []
    async def handler(data: dict):
        received.append(data)
    unsub = in_process_transport.subscribe("test.event", handler)
    await in_process_transport.emit("test.event", {"first": True})
    await asyncio.sleep(0.01)
    unsub()
    await in_process_transport.emit("test.event", {"second": True})
    await asyncio.sleep(0.01)
    assert len(received) == 1
    assert received[0] == {"first": True}


async def test_in_process_multiple_subscribers(in_process_transport):
    received_a = []
    received_b = []
    async def handler_a(data: dict):
        received_a.append(data)
    async def handler_b(data: dict):
        received_b.append(data)
    in_process_transport.subscribe("test.event", handler_a)
    in_process_transport.subscribe("test.event", handler_b)
    await in_process_transport.emit("test.event", {"shared": True})
    await asyncio.sleep(0.01)
    assert len(received_a) == 1
    assert len(received_b) == 1


async def test_in_process_different_channels(in_process_transport):
    received = []
    async def handler(data: dict):
        received.append(data)
    in_process_transport.subscribe("channel.a", handler)
    await in_process_transport.emit("channel.b", {"wrong": True})
    await asyncio.sleep(0.01)
    assert len(received) == 0


async def test_in_process_handler_error_does_not_crash(in_process_transport):
    good_received = []
    async def bad_handler(data: dict):
        raise RuntimeError("handler error")
    async def good_handler(data: dict):
        good_received.append(data)
    in_process_transport.subscribe("test.event", bad_handler)
    in_process_transport.subscribe("test.event", good_handler)
    await in_process_transport.emit("test.event", {"test": True})
    await asyncio.sleep(0.01)
    assert len(good_received) == 1


def test_resolve_transport_in_process():
    from synapse.core.events import resolve_transport
    from synapse.core.events.bus import InProcessTransport
    from synapse.core.config import SynapseConfig
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test.db")
    transport = resolve_transport(config)
    assert isinstance(transport, InProcessTransport)


def test_resolve_transport_postgres():
    from synapse.core.events import resolve_transport
    from synapse.core.events.postgres import PostgresTransport
    from synapse.core.config import SynapseConfig
    config = SynapseConfig(database_url="postgresql+asyncpg://localhost/synapse")
    transport = resolve_transport(config)
    assert isinstance(transport, PostgresTransport)


def test_resolve_transport_redis():
    from synapse.core.events import resolve_transport
    from synapse.core.events.redis import RedisTransport
    from synapse.core.config import SynapseConfig
    config = SynapseConfig(
        database_url="postgresql+asyncpg://localhost/synapse",
        redis_url="redis://localhost:6379",
    )
    transport = resolve_transport(config)
    assert isinstance(transport, RedisTransport)
