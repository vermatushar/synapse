"""Runs router — CRUD and lifecycle for agent runs."""
from __future__ import annotations

import dataclasses
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

router = APIRouter(prefix="/runs", tags=["runs"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_store(request: Request) -> Any | None:
    """Retrieve the state store from the sub-app, or None if not wired yet."""
    return getattr(request.app.state, "store", None)


def _serialize_dataclass(obj: Any) -> dict[str, Any]:
    """Convert a dataclass instance to a JSON-safe dict."""
    d = dataclasses.asdict(obj)
    # Convert datetime values to ISO strings
    for key, value in d.items():
        if isinstance(value, datetime):
            d[key] = value.isoformat()
    return d


# ---------------------------------------------------------------------------
# GET /runs — list runs
# ---------------------------------------------------------------------------

@router.get("")
async def list_runs(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    status: str | None = Query(default=None),
    tenant_id: str | None = Query(default=None),
) -> dict[str, Any]:
    """List agent runs with optional filtering."""
    store = _get_store(request)
    if store is None:
        return {"runs": [], "total": 0}

    runs = await store.list_runs(
        limit=limit, offset=offset, status=status, tenant_id=tenant_id
    )
    serialized = [_serialize_dataclass(r) for r in runs]
    return {"runs": serialized, "total": len(serialized)}


# ---------------------------------------------------------------------------
# GET /runs/{run_id} — single run detail
# ---------------------------------------------------------------------------

@router.get("/{run_id}")
async def get_run(run_id: str, request: Request) -> dict[str, Any]:
    """Get a single run by ID."""
    store = _get_store(request)
    if store is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    run = await store.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    return _serialize_dataclass(run)


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/traces
# ---------------------------------------------------------------------------

@router.get("/{run_id}/traces")
async def get_run_traces(run_id: str, request: Request) -> dict[str, Any]:
    """Get traces for a run."""
    store = _get_store(request)
    if store is None:
        return {"traces": []}

    traces = await store.get_traces(run_id)
    return {"traces": [_serialize_dataclass(t) for t in traces]}


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/tool-calls
# ---------------------------------------------------------------------------

@router.get("/{run_id}/tool-calls")
async def get_run_tool_calls(run_id: str, request: Request) -> dict[str, Any]:
    """Get tool calls for a run."""
    store = _get_store(request)
    if store is None:
        return {"tool_calls": []}

    tool_calls = await store.get_tool_calls(run_id)
    return {"tool_calls": [_serialize_dataclass(tc) for tc in tool_calls]}


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/llm-interactions
# ---------------------------------------------------------------------------

@router.get("/{run_id}/llm-interactions")
async def get_run_llm_interactions(run_id: str, request: Request) -> dict[str, Any]:
    """Get LLM interactions for a run."""
    store = _get_store(request)
    if store is None:
        return {"llm_interactions": []}

    interactions = await store.get_llm_interactions(run_id)
    return {"llm_interactions": [_serialize_dataclass(i) for i in interactions]}


# ---------------------------------------------------------------------------
# GET /runs/{run_id}/signals
# ---------------------------------------------------------------------------

@router.get("/{run_id}/signals")
async def get_run_signals(run_id: str, request: Request) -> dict[str, Any]:
    """Get signals for a run.

    Since there's no dedicated store method for signals, returns empty for now.
    Will be wired to a direct DB query in a later task.
    """
    store = _get_store(request)
    if store is None:
        return {"signals": []}

    # No dedicated store.get_signals() method yet — return empty.
    # A future task will query SignalRecord directly.
    return {"signals": []}


# ---------------------------------------------------------------------------
# POST /runs — create run (stub for forward compatibility)
# ---------------------------------------------------------------------------

@router.post("")
async def create_run() -> dict[str, Any]:
    """Create a new run (stub — will be implemented with full lifecycle)."""
    return {"run_id": "stub", "status": "created"}
