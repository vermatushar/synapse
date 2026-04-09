"""Signals router — query and manage signal results."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from synapse.core.constants import BUILT_IN_SIGNALS
from synapse.types import generate_ulid

router = APIRouter(prefix="/signals", tags=["signals"])


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class TrackSignalRequest(BaseModel):
    """Body for POST /signals/track."""

    event_id: str
    signal_name: str
    sentiment: str = "NEUTRAL"
    confidence: float = 1.0
    explanation: str | None = None
    properties: dict[str, Any] | None = None


class CreateClassifierRequest(BaseModel):
    """Body for POST /signals/classifiers."""

    name: str
    prompt_template: str
    sentiment: str = "NEUTRAL"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _serialize_signal(row: Any) -> dict[str, Any]:
    """Convert a SignalRecord (or mock) to a JSON-friendly dict."""
    return {
        "id": row.id,
        "agent_run_id": row.agent_run_id,
        "signal_name": row.signal_name,
        "sentiment": row.sentiment,
        "signal_type": row.signal_type,
        "confidence": row.confidence,
        "explanation": row.explanation,
        "source": row.source,
        "properties": row.properties,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _get_custom_classifiers(request: Request) -> dict[str, Any]:
    """Return the custom_classifiers dict from app state, creating it if needed."""
    classifiers: dict[str, Any] = getattr(request.app.state, "custom_classifiers", None)  # type: ignore[assignment]
    if classifiers is None:
        classifiers = {}
        request.app.state.custom_classifiers = classifiers
    return classifiers


# ---------------------------------------------------------------------------
# GET /signals — list signal records
# ---------------------------------------------------------------------------


@router.get("")
async def list_signals(
    request: Request,
    signal_name: str | None = None,
    run_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """List signal records with optional filters."""
    store = getattr(request.app.state, "store", None)
    if store is None:
        return {"signals": [], "total": 0}

    from sqlalchemy import func, select

    from synapse.db.models import SignalRecord

    async with store._session_factory() as session:
        # Build base query
        stmt = select(SignalRecord)
        count_stmt = select(func.count(SignalRecord.id))

        if signal_name is not None:
            stmt = stmt.where(SignalRecord.signal_name == signal_name)
            count_stmt = count_stmt.where(SignalRecord.signal_name == signal_name)

        if run_id is not None:
            stmt = stmt.where(SignalRecord.agent_run_id == run_id)
            count_stmt = count_stmt.where(SignalRecord.agent_run_id == run_id)

        # Get total count
        count_result = await session.execute(count_stmt)
        total = count_result.scalar_one()

        # Apply pagination and ordering
        stmt = stmt.order_by(SignalRecord.created_at.desc()).offset(offset).limit(limit)
        result = await session.execute(stmt)
        rows = result.scalars().all()

    return {
        "signals": [_serialize_signal(r) for r in rows],
        "total": total,
    }


# ---------------------------------------------------------------------------
# GET /signals/classifiers — list classifiers (before parameterised routes)
# ---------------------------------------------------------------------------


@router.get("/classifiers")
async def list_classifiers(request: Request) -> dict[str, Any]:
    """List all classifiers (built-in + custom)."""
    classifiers: list[dict[str, Any]] = []

    # Built-in signals
    for name in BUILT_IN_SIGNALS:
        classifiers.append({
            "name": name,
            "type": "built_in",
        })

    # Custom classifiers
    custom = _get_custom_classifiers(request)
    for _key, clf in custom.items():
        classifiers.append({
            "id": clf["id"],
            "name": clf["name"],
            "prompt_template": clf.get("prompt_template", ""),
            "sentiment": clf.get("sentiment", "NEUTRAL"),
            "type": "custom",
        })

    return {"classifiers": classifiers, "total": len(classifiers)}


# ---------------------------------------------------------------------------
# POST /signals/classifiers — create a custom classifier
# ---------------------------------------------------------------------------


@router.post("/classifiers", status_code=201)
async def create_classifier(body: CreateClassifierRequest, request: Request) -> JSONResponse:
    """Create a custom classifier definition."""
    custom = _get_custom_classifiers(request)

    # Check for duplicate name
    if body.name in custom:
        return JSONResponse(
            status_code=409,
            content={"detail": f"Classifier '{body.name}' already exists."},
        )

    classifier_id = generate_ulid()
    entry = {
        "id": classifier_id,
        "name": body.name,
        "prompt_template": body.prompt_template,
        "sentiment": body.sentiment,
    }
    custom[body.name] = entry

    return JSONResponse(status_code=201, content=entry)


# ---------------------------------------------------------------------------
# DELETE /signals/classifiers/{classifier_id} — delete a custom classifier
# ---------------------------------------------------------------------------


@router.delete("/classifiers/{classifier_id}")
async def delete_classifier(classifier_id: str, request: Request) -> JSONResponse:
    """Delete a custom classifier by ID."""
    custom = _get_custom_classifiers(request)

    # Find and delete by ID
    for name, clf in custom.items():
        if clf["id"] == classifier_id:
            del custom[name]
            return JSONResponse(
                status_code=200,
                content={"deleted": True, "id": classifier_id},
            )

    return JSONResponse(
        status_code=404,
        content={"detail": f"Classifier '{classifier_id}' not found."},
    )


# ---------------------------------------------------------------------------
# GET /signals/{signal_name}/runs — runs that triggered a specific signal
# ---------------------------------------------------------------------------


@router.get("/{signal_name}/runs")
async def get_signal_runs(
    signal_name: str,
    request: Request,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    """Get run IDs that triggered a specific signal."""
    store = getattr(request.app.state, "store", None)
    if store is None:
        return {"signal_name": signal_name, "run_ids": [], "total": 0}

    from sqlalchemy import select

    from synapse.db.models import SignalRecord

    async with store._session_factory() as session:
        stmt = (
            select(SignalRecord.agent_run_id)
            .where(SignalRecord.signal_name == signal_name)
            .distinct()
            .offset(offset)
            .limit(limit)
        )
        result = await session.execute(stmt)
        run_ids = [row[0] for row in result.all()]

    return {
        "signal_name": signal_name,
        "run_ids": run_ids,
        "total": len(run_ids),
    }


# ---------------------------------------------------------------------------
# POST /signals/track — record a manually tracked signal
# ---------------------------------------------------------------------------


@router.post("/track", status_code=201)
async def track_signal(body: TrackSignalRequest, request: Request) -> JSONResponse:
    """Record a manually tracked signal."""
    store = getattr(request.app.state, "store", None)
    if store is None:
        return JSONResponse(
            status_code=503,
            content={"detail": "Store not available."},
        )

    from synapse.db.models import SignalRecord

    signal_id = generate_ulid()
    record = SignalRecord(
        id=signal_id,
        agent_run_id=body.event_id,
        signal_name=body.signal_name,
        sentiment=body.sentiment,
        signal_type="manual",
        confidence=body.confidence,
        explanation=body.explanation,
        source="manual",
        properties=body.properties,
    )

    async with store._session_factory() as session:
        session.add(record)
        await session.commit()

    return JSONResponse(
        status_code=201,
        content={
            "id": signal_id,
            "agent_run_id": body.event_id,
            "signal_name": body.signal_name,
            "sentiment": body.sentiment,
            "signal_type": "manual",
            "confidence": body.confidence,
            "explanation": body.explanation,
            "source": "manual",
            "properties": body.properties,
        },
    )
