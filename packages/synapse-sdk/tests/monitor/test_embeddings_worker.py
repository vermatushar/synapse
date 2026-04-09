"""Tests for embeddings worker."""
import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_run = AsyncMock(return_value=MagicMock(
        id="run_1",
        agent_name="test_agent",
        status="success",
        model="test-model",
        input_data={"input": "hello"},
        output_data={"answer": "world"},
    ))
    store.get_traces = AsyncMock(return_value=[
        MagicMock(id="trace_1", role="user", content="hello"),
        MagicMock(id="trace_2", role="assistant", content="world"),
    ])
    store.get_tool_calls = AsyncMock(return_value=[])
    return store


@pytest.fixture
def mock_embedder():
    from synapse.core.embeddings import MockEmbeddingProvider
    return MockEmbeddingProvider(dimensions=4)


@pytest.fixture
def mock_vector_store():
    vs = AsyncMock()
    vs.store_embedding = AsyncMock()
    return vs


async def test_embeddings_worker_process_run(mock_store, mock_embedder, mock_vector_store):
    from synapse.monitor.embeddings.worker import EmbeddingsWorker
    worker = EmbeddingsWorker(store=mock_store, embedder=mock_embedder, vector_store=mock_vector_store)
    await worker.process_run({"run_id": "run_1"}, ctx=None)
    assert mock_vector_store.store_embedding.call_count >= 1


async def test_embeddings_worker_combines_run_text(mock_store, mock_embedder, mock_vector_store):
    from synapse.monitor.embeddings.worker import EmbeddingsWorker
    worker = EmbeddingsWorker(store=mock_store, embedder=mock_embedder, vector_store=mock_vector_store)
    await worker.process_run({"run_id": "run_1"}, ctx=None)
    first_call = mock_vector_store.store_embedding.call_args_list[0]
    assert first_call[1]["source_type"] == "run"


async def test_embeddings_worker_skips_without_vector_store(mock_store, mock_embedder):
    from synapse.monitor.embeddings.worker import EmbeddingsWorker
    worker = EmbeddingsWorker(store=mock_store, embedder=mock_embedder, vector_store=None)
    await worker.process_run({"run_id": "run_1"}, ctx=None)
    # Should not raise, just skip
