"""ChromaDB-backed vector store for semantic search over agent runs."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class VectorHit:
    """A single hit from vector search."""

    __slots__ = ("source_id", "score", "metadata")

    def __init__(self, source_id: str, score: float, metadata: dict[str, Any] | None = None) -> None:
        self.source_id = source_id
        self.score = score
        self.metadata = metadata or {}


class ChromaVectorStore:
    """Embedded ChromaDB vector store. Persists to disk alongside SQLite.

    Stores embeddings keyed by run_id and supports cosine similarity search.
    """

    def __init__(self, persist_dir: str | Path, collection_name: str = "synapse_runs") -> None:
        import chromadb

        self._persist_dir = str(persist_dir)
        self._collection_name = collection_name
        self._client = chromadb.PersistentClient(path=self._persist_dir)
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("ChromaDB vector store initialized at %s", self._persist_dir)

    async def store_embedding(
        self,
        source_id: str,
        source_type: str,
        vector: list[float],
        embedding_model: str,
        text: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store an embedding vector for a source entity."""
        doc_metadata = {
            "source_type": source_type,
            "embedding_model": embedding_model,
            **(metadata or {}),
        }
        self._collection.upsert(
            ids=[source_id],
            embeddings=[vector],
            documents=[text[:10000] if text else ""],
            metadatas=[doc_metadata],
        )

    async def vector_search(
        self,
        query_vector: list[float],
        limit: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[VectorHit]:
        """Find the most similar vectors to the query."""
        n_items = self._collection.count()
        if n_items == 0:
            return []

        effective_limit = min(limit, n_items)

        where_filter = None
        if filters:
            conditions = []
            for k, v in filters.items():
                if k in ("status", "model", "agent_name", "source_type"):
                    conditions.append({k: {"$eq": v}})
            if len(conditions) == 1:
                where_filter = conditions[0]
            elif len(conditions) > 1:
                where_filter = {"$and": conditions}

        results = self._collection.query(
            query_embeddings=[query_vector],
            n_results=effective_limit,
            where=where_filter,
        )

        hits: list[VectorHit] = []
        if results and results["ids"] and results["ids"][0]:
            ids = results["ids"][0]
            distances = results["distances"][0] if results["distances"] else [0.0] * len(ids)
            metadatas = results["metadatas"][0] if results["metadatas"] else [{}] * len(ids)

            for doc_id, distance, meta in zip(ids, distances, metadatas):
                # ChromaDB returns cosine distance (0 = identical, 2 = opposite)
                # Convert to similarity score (1 = identical, 0 = orthogonal)
                score = max(0.0, 1.0 - distance)
                hits.append(VectorHit(source_id=doc_id, score=score, metadata=meta or {}))

        return hits

    @property
    def count(self) -> int:
        return self._collection.count()
