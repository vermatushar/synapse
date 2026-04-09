"""Tests for search engine."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from synapse.core.types import SearchQuery


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_run = AsyncMock(side_effect=lambda rid: MagicMock(
        id=rid, status="success", agent_name="test",
        input_data={"input": f"input for {rid}"},
        output_data={"answer": f"output for {rid}"}, meta={},
    ))
    store.get_traces = AsyncMock(return_value=[])
    store.get_tool_calls = AsyncMock(return_value=[])
    return store


@pytest.fixture
def mock_embedder():
    from synapse.core.embeddings import MockEmbeddingProvider
    return MockEmbeddingProvider(dimensions=4)


@pytest.fixture
def mock_vector_store():
    vs = AsyncMock()
    vs.vector_search = AsyncMock(return_value=[
        MagicMock(source_id="run_1", score=0.92, metadata={}),
        MagicMock(source_id="run_2", score=0.85, metadata={}),
    ])
    return vs


@pytest.fixture
def mock_reranker():
    reranker = MagicMock()
    def _rerank(query, candidates, limit):
        for c in candidates:
            c["rerank_score"] = c.get("vector_score", 0.5)
        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        return candidates[:limit]
    reranker.rerank = MagicMock(side_effect=_rerank)
    return reranker


async def test_search_engine_full_pipeline(mock_store, mock_embedder, mock_vector_store, mock_reranker):
    from synapse.monitor.search.engine import SearchEngine

    engine = SearchEngine(
        store=mock_store,
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        reranker=mock_reranker,
    )
    query = SearchQuery(text="find cases where agent forgot context")
    results = await engine.search(query)

    assert len(results) == 2
    assert results[0].run_id == "run_1"
    assert results[0].relevance_score == 0.92
    mock_vector_store.vector_search.assert_awaited_once()
    mock_reranker.rerank.assert_called_once()


async def test_search_engine_returns_empty_without_vector_store(mock_store, mock_embedder):
    from synapse.monitor.search.engine import SearchEngine

    engine = SearchEngine(store=mock_store, embedder=mock_embedder, vector_store=None)
    query = SearchQuery(text="anything")
    results = await engine.search(query)
    assert results == []


async def test_search_engine_falls_back_to_vector_score_without_reranker(
    mock_store, mock_embedder, mock_vector_store,
):
    from synapse.monitor.search.engine import SearchEngine

    engine = SearchEngine(
        store=mock_store,
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        reranker=None,
    )
    query = SearchQuery(text="test query", limit=10)
    results = await engine.search(query)

    assert len(results) == 2
    # Without reranker, results sorted by vector_score
    assert results[0].run_id == "run_1"
    assert results[0].relevance_score == 0.92


async def test_search_engine_respects_limit(mock_store, mock_embedder, mock_vector_store):
    from synapse.monitor.search.engine import SearchEngine

    engine = SearchEngine(
        store=mock_store,
        embedder=mock_embedder,
        vector_store=mock_vector_store,
    )
    query = SearchQuery(text="test", limit=1)
    results = await engine.search(query)
    assert len(results) == 1
