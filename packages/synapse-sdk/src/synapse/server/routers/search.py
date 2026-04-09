"""Search router — semantic and keyword search over run data."""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter(prefix="/search", tags=["search"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class SearchRequest(BaseModel):
    """Body for POST /search."""

    query: str
    limit: int = 10
    filters: dict[str, Any] | None = None


class SearchResultItem(BaseModel):
    """A single item in the search response."""

    run_id: str
    relevance_score: float
    snippet: str
    meta: dict[str, Any] = {}


class SearchResponse(BaseModel):
    """Response for POST /search and GET /search/{search_id}."""

    results: list[SearchResultItem | dict[str, Any]]
    search_id: str
    total: int
    message: str | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("", response_model=SearchResponse)
async def search(body: SearchRequest, request: Request) -> SearchResponse:
    """Execute a search query.

    If a search pipeline is available on ``request.app.state.pipeline``,
    the query is delegated to it.  Otherwise a placeholder response is
    returned indicating that search is not yet configured.
    """
    search_id = str(uuid.uuid4())
    pipeline = getattr(request.app.state, "pipeline", None)

    if pipeline is not None:
        from synapse.core.types import SearchQuery

        try:
            search_query = SearchQuery(text=body.query, limit=body.limit, filters=body.filters or {})
            raw_results = await pipeline.search_engine.search(search_query)
            results: list[dict[str, Any]] = []
            for r in raw_results:
                if isinstance(r, dict):
                    results.append(r)
                elif hasattr(r, "model_dump"):
                    results.append(r.model_dump())
                else:
                    results.append(dict(r))

            return SearchResponse(
                results=results,
                search_id=search_id,
                total=len(results),
            )
        except Exception as exc:
            # Search may fail if no LLM provider is configured — return empty with message
            return SearchResponse(
                results=[],
                search_id=search_id,
                total=0,
                message=f"Search unavailable: {exc}",
            )

    # No pipeline configured — return empty placeholder
    return SearchResponse(
        results=[],
        search_id=search_id,
        total=0,
        message="Search is not configured. Attach a monitoring pipeline to enable search.",
    )


@router.get("/{search_id}", response_model=SearchResponse)
async def get_search_results(search_id: str) -> SearchResponse:
    """Retrieve cached search results by *search_id*.

    Caching will be wired in a later task; for now this returns an empty
    result set with the requested ``search_id``.
    """
    return SearchResponse(
        results=[],
        search_id=search_id,
        total=0,
        message="Result caching is not yet implemented.",
    )
