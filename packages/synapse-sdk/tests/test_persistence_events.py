"""Tests for PersistenceRecorder event bus integration."""
from __future__ import annotations

import asyncio

import pytest


async def test_persistence_recorder_emits_run_completed():
    """When event_bus is provided, on_run_finalized emits a 'run.completed' event."""
    from unittest.mock import AsyncMock

    from synapse.core.events.bus import InProcessTransport
    from synapse.runtime.persistence import PersistenceRecorder

    transport = InProcessTransport()
    received: list[dict] = []

    async def handler(data: dict) -> None:
        received.append(data)

    transport.subscribe("run.completed", handler)

    mock_store = AsyncMock()
    mock_store.finalize_run = AsyncMock(return_value=True)

    recorder = PersistenceRecorder(
        state_store=mock_store,
        run_id="run_123",
        event_bus=transport,
    )

    await recorder.on_run_finalized(run_id="run_123", status="success")
    await asyncio.sleep(0.01)

    assert len(received) == 1
    assert received[0]["run_id"] == "run_123"
    assert received[0]["status"] == "success"


async def test_persistence_recorder_no_bus_no_error():
    """When event_bus is None, recorder works normally without emitting."""
    from unittest.mock import AsyncMock

    from synapse.runtime.persistence import PersistenceRecorder

    mock_store = AsyncMock()
    mock_store.finalize_run = AsyncMock(return_value=True)

    recorder = PersistenceRecorder(
        state_store=mock_store,
        run_id="run_123",
        event_bus=None,
    )

    # Should not raise
    await recorder.on_run_finalized(run_id="run_123", status="success")


async def test_persistence_recorder_default_no_bus():
    """When event_bus is omitted, it defaults to None (backward compatible)."""
    from unittest.mock import AsyncMock

    from synapse.runtime.persistence import PersistenceRecorder

    mock_store = AsyncMock()

    recorder = PersistenceRecorder(
        state_store=mock_store,
        run_id="run_456",
    )

    # Should not raise even without event_bus kwarg
    await recorder.on_run_finalized(run_id="run_456", status="error")


async def test_persistence_recorder_run_completed_event_data():
    """Verify the 'run.completed' event contains run_id and status."""
    from unittest.mock import AsyncMock

    from synapse.core.events.bus import InProcessTransport
    from synapse.runtime.persistence import PersistenceRecorder

    transport = InProcessTransport()
    received: list[dict] = []

    async def handler(data: dict) -> None:
        received.append(data)

    transport.subscribe("run.completed", handler)

    mock_store = AsyncMock()

    recorder = PersistenceRecorder(
        state_store=mock_store,
        run_id="run_789",
        event_bus=transport,
    )

    await recorder.on_run_finalized(run_id="run_789", status="error")
    await asyncio.sleep(0.01)

    assert len(received) == 1
    assert received[0] == {"run_id": "run_789", "status": "error"}
