"""FlashRank-based reranker for search results."""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class FlashReranker:
    """Reranks search candidates using FlashRank cross-encoder models.

    FlashRank is a lightweight, fast reranking library that uses
    cross-encoder models to score query-document relevance.
    """

    def __init__(self, model_name: str = "ms-marco-MiniLM-L-12-v2") -> None:
        from flashrank import Ranker

        self._ranker = Ranker(model_name=model_name)
        logger.info("FlashRank reranker initialized (model=%s)", model_name)

    def rerank(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Rerank candidates by relevance to the query.

        Each candidate must have a 'text' key with the passage to score.
        Returns candidates sorted by relevance with 'rerank_score' added.
        """
        if not candidates:
            return []

        from flashrank import RerankRequest

        passages = []
        for c in candidates:
            passages.append({"id": c.get("run_id", ""), "text": c.get("text", "")})

        request = RerankRequest(query=query, passages=passages)
        results = self._ranker.rerank(request)

        # Build a map from id to rerank score
        score_map: dict[str, float] = {}
        for r in results:
            score_map[r["id"]] = r["score"]

        # Attach scores and sort
        for c in candidates:
            c["rerank_score"] = score_map.get(c.get("run_id", ""), 0.0)

        candidates.sort(key=lambda x: x.get("rerank_score", 0.0), reverse=True)
        return candidates[:limit]
