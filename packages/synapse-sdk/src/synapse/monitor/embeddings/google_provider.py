"""Google multimodal embedding provider."""
from __future__ import annotations

import logging
from typing import Any

from synapse.core.embeddings import EmbeddingInput, EmbeddingProvider

logger = logging.getLogger(__name__)


class GoogleEmbeddingProvider:
    """Embedding provider backed by Google's text-embedding API."""

    def __init__(
        self, model: str = "gemini-embedding-001", dimensions: int = 3072
    ) -> None:
        self._model = model
        self._dimensions = dimensions
        self._client: Any = None

    @property
    def dimensions(self) -> int:
        return self._dimensions

    async def _get_client(self) -> Any:
        if self._client is None:
            try:
                from google import genai  # type: ignore[import-untyped]

                self._client = genai.Client()
            except ImportError:
                raise RuntimeError(
                    "google-genai package required: pip install google-genai"
                )
        return self._client

    async def embed(
        self, content: str | bytes, content_type: str = "text"
    ) -> list[float]:
        client = await self._get_client()
        result = await client.aio.models.embed_content(
            model=self._model,
            contents=content if isinstance(content, str) else content.decode(),
        )
        return result.embeddings[0].values

    async def embed_batch(self, items: list[EmbeddingInput]) -> list[list[float]]:
        client = await self._get_client()
        contents = [
            item.content if isinstance(item.content, str) else item.content.decode()
            for item in items
        ]
        result = await client.aio.models.embed_content(
            model=self._model, contents=contents
        )
        return [e.values for e in result.embeddings]
