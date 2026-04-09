"""Three-phase search: Embed -> Vector Retrieve -> Rerank."""
from __future__ import annotations

import logging
from typing import Any

from synapse.core.embeddings import EmbeddingProvider
from synapse.core.types import SearchQuery, SearchResult

logger = logging.getLogger(__name__)


class SearchEngine:
    """Natural-language search over agent interactions.

    Three phases:
      1. Embed   — embed the query text into a vector
      2. Retrieve — cosine similarity search in ChromaDB
      3. Rerank  — FlashRank cross-encoder reranks candidates
    """

    def __init__(
        self,
        store: Any,
        embedder: EmbeddingProvider,
        vector_store: Any | None = None,
        reranker: Any | None = None,
        provider: Any | None = None,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._vector_store = vector_store
        self._reranker = reranker
        self._provider = provider  # kept for backwards compat, not used in search

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def search(self, query: SearchQuery) -> list[SearchResult]:
        """Run the full three-phase pipeline."""
        if self._vector_store is None:
            logger.warning("Search called but no vector store configured")
            return []

        # Phase 1: embed the query
        query_vector = await self._embedder.embed(query.text)

        # Phase 2: retrieve candidates via vector similarity
        candidates = await self._retrieve(
            query_vector=query_vector,
            filters=query.filters,
            limit=query.limit * 3,  # over-fetch for reranking
        )
        if not candidates:
            return []

        # Phase 3: rerank with FlashRank (or fall back to vector score)
        ranked = self._rerank(query.text, candidates, query.limit)

        return [
            SearchResult(
                run_id=c["run_id"],
                relevance_score=round(c.get("rerank_score", c.get("vector_score", 0.5)), 4),
                snippet=c.get("user_input", "")[:500],
                meta={
                    "vector_score": round(c.get("vector_score", 0.0), 4),
                    "agent_name": c.get("agent_name", ""),
                    "status": c.get("status", ""),
                    "model": c.get("model"),
                    "output": c.get("output", ""),
                    "iteration_count": c.get("iteration_count", 0),
                    "parent_run_id": c.get("parent_run_id"),
                    "delegation_level": c.get("delegation_level", 0),
                    "created_at": c.get("created_at", ""),
                },
            )
            for c in ranked
        ]

    # ------------------------------------------------------------------
    # Phase 2: Retrieval via ChromaDB
    # ------------------------------------------------------------------

    async def _retrieve(
        self,
        query_vector: list[float],
        filters: dict[str, Any],
        limit: int = 60,
    ) -> list[dict[str, Any]]:
        """Fetch candidate runs via vector similarity search."""
        hits = await self._vector_store.vector_search(
            query_vector=query_vector, limit=limit, filters=filters
        )

        candidates: list[dict[str, Any]] = []
        for hit in hits:
            run = await self._store.get_run(hit.source_id)
            if run is None:
                continue

            # Build a text passage for reranking
            user_input = ""
            output = ""
            if hasattr(run, "input_data") and run.input_data:
                user_input = run.input_data.get("input", run.input_data.get("user_input", ""))
            if hasattr(run, "output_data") and run.output_data:
                output = run.output_data.get("answer", "")
            agent_name = getattr(run, "agent_name", "unknown")
            status = getattr(run, "status", "unknown")

            candidates.append({
                "run_id": hit.source_id,
                "vector_score": hit.score,
                "text": f"Agent: {agent_name}. Input: {user_input[:1000]}. Output: {output[:1000]}",
                "user_input": user_input,
                "output": output,
                "agent_name": agent_name,
                "status": status,
                "model": getattr(run, "model", None),
                "iteration_count": getattr(run, "iteration_count", 0),
                "parent_run_id": getattr(run, "parent_run_id", None),
                "delegation_level": getattr(run, "delegation_level", 0),
                "created_at": str(getattr(run, "created_at", "")),
            })

        return candidates

    # ------------------------------------------------------------------
    # Phase 3: Rerank
    # ------------------------------------------------------------------

    def _rerank(
        self, query: str, candidates: list[dict[str, Any]], limit: int
    ) -> list[dict[str, Any]]:
        """Rerank candidates using FlashRank, falling back to vector score."""
        if self._reranker is not None:
            try:
                return self._reranker.rerank(query, candidates, limit)
            except Exception:
                logger.exception("Reranking failed, falling back to vector score")

        # Fallback: sort by vector similarity
        candidates.sort(key=lambda c: c.get("vector_score", 0.0), reverse=True)
        return candidates[:limit]
