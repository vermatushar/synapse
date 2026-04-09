"""Experiments router — A/B experiment management."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from synapse.db.models import ExperimentRecord, VariantAssignmentRecord

router = APIRouter(prefix="/experiments", tags=["experiments"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class CreateExperimentRequest(BaseModel):
    name: str
    description: str | None = None
    variants: list[dict[str, Any]]
    allocation: dict[str, float]


class UpdateExperimentRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    variants: list[dict[str, Any]] | None = None
    allocation: dict[str, float] | None = None
    status: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_store(request: Request) -> Any:
    """Retrieve the state store from the sub-app, or raise 503."""
    store = getattr(request.app.state, "store", None)
    if store is None:
        raise HTTPException(status_code=503, detail="Store not initialized")
    return store


def _serialize_experiment(exp: ExperimentRecord) -> dict[str, Any]:
    """Convert an ExperimentRecord ORM instance to a JSON-safe dict."""
    return {
        "id": exp.id,
        "name": exp.name,
        "description": exp.description,
        "variants": exp.variants,
        "allocation": exp.allocation,
        "status": exp.status,
        "created_at": exp.created_at.isoformat() if isinstance(exp.created_at, datetime) else str(exp.created_at),
        "updated_at": exp.updated_at.isoformat() if isinstance(exp.updated_at, datetime) else str(exp.updated_at),
    }


# ---------------------------------------------------------------------------
# POST /experiments — create experiment
# ---------------------------------------------------------------------------


@router.post("", status_code=201)
async def create_experiment(
    body: CreateExperimentRequest,
    request: Request,
) -> dict[str, Any]:
    """Create a new A/B experiment."""
    store = _get_store(request)

    experiment_id = str(uuid4())[:26]
    record = ExperimentRecord(
        id=experiment_id,
        name=body.name,
        description=body.description,
        variants=body.variants,
        allocation=body.allocation,
        status="active",
    )

    async with store._session_factory() as session:
        session.add(record)
        await session.commit()

    return _serialize_experiment(record)


# ---------------------------------------------------------------------------
# GET /experiments — list experiments
# ---------------------------------------------------------------------------


@router.get("")
async def list_experiments(
    request: Request,
    status: str | None = Query(default=None),
) -> dict[str, Any]:
    """List experiments with optional status filter."""
    store = _get_store(request)

    from sqlalchemy import select

    stmt = select(ExperimentRecord)
    if status is not None:
        stmt = stmt.where(ExperimentRecord.status == status)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        experiments = result.scalars().all()

    serialized = [_serialize_experiment(e) for e in experiments]
    return {"experiments": serialized, "total": len(serialized)}


# ---------------------------------------------------------------------------
# GET /experiments/{experiment_id} — get single experiment
# ---------------------------------------------------------------------------


@router.get("/{experiment_id}")
async def get_experiment(
    experiment_id: str,
    request: Request,
) -> dict[str, Any]:
    """Get experiment details."""
    store = _get_store(request)

    from sqlalchemy import select

    stmt = select(ExperimentRecord).where(ExperimentRecord.id == experiment_id)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        exp = result.scalars().first()

    if exp is None:
        raise HTTPException(status_code=404, detail=f"Experiment {experiment_id} not found")

    return _serialize_experiment(exp)


# ---------------------------------------------------------------------------
# PUT /experiments/{experiment_id} — update experiment
# ---------------------------------------------------------------------------


@router.put("/{experiment_id}")
async def update_experiment(
    experiment_id: str,
    body: UpdateExperimentRequest,
    request: Request,
) -> dict[str, Any]:
    """Update an existing experiment."""
    store = _get_store(request)

    from sqlalchemy import select

    stmt = select(ExperimentRecord).where(ExperimentRecord.id == experiment_id)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        exp = result.scalars().first()

        if exp is None:
            raise HTTPException(status_code=404, detail=f"Experiment {experiment_id} not found")

        # Apply updates for provided fields
        if body.name is not None:
            exp.name = body.name
        if body.description is not None:
            exp.description = body.description
        if body.variants is not None:
            exp.variants = body.variants
        if body.allocation is not None:
            exp.allocation = body.allocation
        if body.status is not None:
            exp.status = body.status

        await session.commit()

    return _serialize_experiment(exp)


# ---------------------------------------------------------------------------
# DELETE /experiments/{experiment_id} — delete experiment
# ---------------------------------------------------------------------------


@router.delete("/{experiment_id}")
async def delete_experiment(
    experiment_id: str,
    request: Request,
) -> dict[str, Any]:
    """Delete an experiment."""
    store = _get_store(request)

    from sqlalchemy import select

    stmt = select(ExperimentRecord).where(ExperimentRecord.id == experiment_id)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        exp = result.scalars().first()

        if exp is None:
            raise HTTPException(status_code=404, detail=f"Experiment {experiment_id} not found")

        await session.delete(exp)
        await session.commit()

    return {"deleted": True, "id": experiment_id}


# ---------------------------------------------------------------------------
# GET /experiments/{experiment_id}/report — experiment report
# ---------------------------------------------------------------------------


@router.get("/{experiment_id}/report")
async def get_experiment_report(
    experiment_id: str,
    request: Request,
) -> dict[str, Any]:
    """Get experiment report with variant assignment counts."""
    store = _get_store(request)

    from sqlalchemy import func, select

    # Verify experiment exists
    exp_stmt = select(ExperimentRecord).where(ExperimentRecord.id == experiment_id)

    async with store._session_factory() as session:
        exp_result = await session.execute(exp_stmt)
        exp = exp_result.scalars().first()

        if exp is None:
            raise HTTPException(status_code=404, detail=f"Experiment {experiment_id} not found")

        # Count assignments per variant
        count_stmt = (
            select(
                VariantAssignmentRecord.variant_name,
                func.count(VariantAssignmentRecord.id).label("count"),
            )
            .where(VariantAssignmentRecord.experiment_id == experiment_id)
            .group_by(VariantAssignmentRecord.variant_name)
        )
        count_result = await session.execute(count_stmt)
        rows = count_result.all()

    variant_counts = {row.variant_name: row.count for row in rows}
    total_assignments = sum(variant_counts.values())

    return {
        "experiment_id": experiment_id,
        "experiment_name": exp.name,
        "status": exp.status,
        "variant_counts": variant_counts,
        "total_assignments": total_assignments,
    }
