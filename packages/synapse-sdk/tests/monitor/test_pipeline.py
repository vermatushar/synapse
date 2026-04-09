# packages/synapse-sdk/tests/monitor/test_pipeline.py
"""Tests for the monitoring pipeline orchestrator."""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_run = AsyncMock(return_value=MagicMock(
        id="run_1", status="success", agent_name="test",
        input_data={"user_input": "hello"}, output_data={"answer": "hi"}, meta={},
    ))
    store.get_traces = AsyncMock(return_value=[])
    store.get_tool_calls = AsyncMock(return_value=[])
    store.record_signal = AsyncMock()
    store.store_embedding = AsyncMock()
    store.get_active_alert_rules = AsyncMock(return_value=[])
    return store


@pytest.fixture
def mock_provider():
    return AsyncMock()


@pytest.fixture
def mock_embedder():
    from synapse.core.embeddings import MockEmbeddingProvider
    return MockEmbeddingProvider(dimensions=4)


async def test_pipeline_processes_run(mock_store, mock_provider, mock_embedder):
    from synapse.monitor.pipeline import MonitorPipeline
    from synapse.core.jobs import JobExecutor

    executor = JobExecutor()
    pipeline = MonitorPipeline(
        store=mock_store, executor=executor,
        classifier_provider=mock_provider, search_provider=mock_provider,
        embedder=mock_embedder,
    )
    pipeline.setup_handlers()
    await pipeline.on_run_completed({"run_id": "run_1"})

    # Process enqueued jobs
    for _ in range(10):
        await executor.process_one()

    assert mock_store.store_embedding.called or mock_store.get_run.called


async def test_pipeline_subscribes_to_event_bus(mock_store, mock_provider, mock_embedder):
    from synapse.monitor.pipeline import MonitorPipeline
    from synapse.core.jobs import JobExecutor
    from synapse.core.events.bus import InProcessTransport

    transport = InProcessTransport()
    executor = JobExecutor()

    pipeline = MonitorPipeline(
        store=mock_store, executor=executor,
        classifier_provider=mock_provider, search_provider=mock_provider,
        embedder=mock_embedder, event_transport=transport,
    )
    pipeline.setup_handlers()
    await pipeline.start()

    await transport.emit("run.completed", {"run_id": "run_1"})
    await asyncio.sleep(0.05)

    for _ in range(10):
        await executor.process_one()

    await pipeline.stop()
