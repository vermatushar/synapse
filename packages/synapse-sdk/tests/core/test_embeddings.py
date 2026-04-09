"""Tests for synapse.core.embeddings — embedding provider abstraction."""
import pytest


async def test_mock_embedding_provider():
    from synapse.core.embeddings import MockEmbeddingProvider
    provider = MockEmbeddingProvider(dimensions=8)
    result = await provider.embed("hello world")
    assert len(result) == 8
    assert all(isinstance(x, float) for x in result)


async def test_mock_embedding_deterministic():
    from synapse.core.embeddings import MockEmbeddingProvider
    provider = MockEmbeddingProvider(dimensions=8)
    r1 = await provider.embed("hello")
    r2 = await provider.embed("hello")
    assert r1 == r2


async def test_mock_embedding_different_inputs():
    from synapse.core.embeddings import MockEmbeddingProvider
    provider = MockEmbeddingProvider(dimensions=8)
    r1 = await provider.embed("hello")
    r2 = await provider.embed("world")
    assert r1 != r2


async def test_mock_embedding_batch():
    from synapse.core.embeddings import MockEmbeddingProvider, EmbeddingInput
    provider = MockEmbeddingProvider(dimensions=4)
    inputs = [
        EmbeddingInput(content="hello"),
        EmbeddingInput(content="world"),
    ]
    results = await provider.embed_batch(inputs)
    assert len(results) == 2
    assert all(len(r) == 4 for r in results)


def test_embedding_provider_protocol():
    from synapse.core.embeddings import EmbeddingProvider, MockEmbeddingProvider
    provider = MockEmbeddingProvider(dimensions=8)
    assert isinstance(provider, EmbeddingProvider)
