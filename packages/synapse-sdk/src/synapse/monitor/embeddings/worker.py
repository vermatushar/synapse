"""Background worker that generates embeddings for completed runs."""
from __future__ import annotations

import logging
from typing import Any

from synapse.core.embeddings import EmbeddingProvider

logger = logging.getLogger(__name__)


class EmbeddingsWorker:
    """Generates and stores embeddings for completed runs."""

    def __init__(
        self,
        store: Any,
        embedder: EmbeddingProvider,
        vector_store: Any | None = None,
    ) -> None:
        self._store = store
        self._embedder = embedder
        self._vector_store = vector_store

    async def process_run(self, payload: dict[str, Any], ctx: Any) -> None:
        """Process a completed run by generating embeddings for its content."""
        run_id = payload["run_id"]

        if self._vector_store is None:
            logger.debug("No vector store configured, skipping embedding for run %s", run_id)
            return

        if ctx:
            await ctx.heartbeat()

        run = await self._store.get_run(run_id)
        if not run:
            logger.warning("Run %s not found for embedding", run_id)
            return

        traces = await self._store.get_traces(run_id)
        tool_calls = await self._store.get_tool_calls(run_id)

        # Build combined text from run data
        parts: list[str] = []

        input_data = getattr(run, "input_data", None) or {}
        output_data = getattr(run, "output_data", None) or {}
        user_input = input_data.get("input", input_data.get("user_input", ""))
        output = output_data.get("answer", "")
        agent_name = getattr(run, "agent_name", "unknown")

        if agent_name:
            parts.append(f"Agent: {agent_name}")
        if user_input:
            parts.append(f"Input: {user_input}")
        if output:
            parts.append(f"Output: {output}")

        for trace in traces:
            content = getattr(trace, "content", "")
            if content:
                parts.append(f"[{trace.role}]: {content[:500]}")

        for tc in tool_calls:
            name = getattr(tc, "tool_name", "unknown")
            parts.append(f"Tool: {name}")

        combined_text = "\n".join(parts)

        if ctx:
            await ctx.heartbeat()

        if combined_text.strip():
            vector = await self._embedder.embed(combined_text)
            metadata = {
                "agent_name": agent_name,
                "status": getattr(run, "status", "unknown"),
            }
            if getattr(run, "model", None):
                metadata["model"] = run.model

            await self._vector_store.store_embedding(
                source_id=run_id,
                source_type="run",
                vector=vector,
                embedding_model=self._embedder.__class__.__name__,
                text=combined_text,
                metadata=metadata,
            )

        logger.info("Embeddings generated for run %s", run_id)
