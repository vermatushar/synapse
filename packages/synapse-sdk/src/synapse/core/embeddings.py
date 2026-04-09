"""Embedding provider abstraction. Default implementation: Google multimodal."""
from __future__ import annotations

import hashlib
import struct
from typing import Protocol, runtime_checkable

from pydantic import BaseModel


class EmbeddingInput(BaseModel):
    content: str | bytes
    content_type: str = "text"
    source_id: str | None = None
    source_type: str | None = None


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Protocol for embedding generation."""

    async def embed(self, content: str | bytes, content_type: str = "text") -> list[float]: ...

    async def embed_batch(self, items: list[EmbeddingInput]) -> list[list[float]]: ...

    @property
    def dimensions(self) -> int: ...


class MockEmbeddingProvider:
    """Deterministic mock for testing. Generates consistent embeddings from content hash."""

    def __init__(self, dimensions: int = 1408) -> None:
        self._dimensions = dimensions

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def embed(self, content: str | bytes, content_type: str = "text") -> list[float]:
        if isinstance(content, bytes):
            content_bytes = content
        else:
            content_bytes = content.encode()
        h = hashlib.sha256(content_bytes).digest()
        extended = h * ((self._dimensions * 4 // len(h)) + 1)
        floats = []
        for i in range(self._dimensions):
            val = struct.unpack_from("f", extended, i * 4)[0]
            floats.append(max(-1.0, min(1.0, val / 1e38)))
        return floats

    async def embed_batch(self, items: list[EmbeddingInput]) -> list[list[float]]:
        return [await self.embed(item.content, item.content_type) for item in items]
