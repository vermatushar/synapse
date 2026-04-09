"""Jobs router — background job status and management."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request

from synapse.db.models import JobRecord

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _job_to_dict(job: JobRecord) -> dict[str, Any]:
    """Serialize a JobRecord ORM object to a JSON-safe dict."""

    def _dt(val: datetime | None) -> str | None:
        return val.isoformat() if val else None

    return {
        "id": job.id,
        "queue": job.queue,
        "handler": job.handler,
        "payload": job.payload,
        "retry_policy": job.retry_policy,
        "status": job.status,
        "attempt": job.attempt,
        "last_error": job.last_error,
        "next_retry_at": _dt(job.next_retry_at),
        "heartbeat_at": _dt(job.heartbeat_at),
        "heartbeat_timeout_ms": job.heartbeat_timeout_ms,
        "created_at": _dt(job.created_at),
        "started_at": _dt(job.started_at),
        "completed_at": _dt(job.completed_at),
        "parent_job_id": job.parent_job_id,
    }


@router.get("")
async def list_jobs(
    request: Request,
    queue: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List jobs with optional filters."""
    from sqlalchemy import select

    store = getattr(request.app.state, "store", None)
    if store is None:
        return {"jobs": [], "total": 0}

    async with store._session_factory() as session:
        stmt = select(JobRecord)
        if queue is not None:
            stmt = stmt.where(JobRecord.queue == queue)
        if status is not None:
            stmt = stmt.where(JobRecord.status == status)
        stmt = stmt.order_by(JobRecord.created_at.desc()).limit(limit).offset(offset)

        result = await session.execute(stmt)
        rows = result.scalars().all()

    jobs = [_job_to_dict(row) for row in rows]
    return {"jobs": jobs, "total": len(jobs)}


@router.get("/{job_id}")
async def get_job(request: Request, job_id: str):
    """Get single job details. Returns 404 if not found."""
    from sqlalchemy import select

    store = getattr(request.app.state, "store", None)
    if store is None:
        raise HTTPException(status_code=404, detail="Job not found")

    async with store._session_factory() as session:
        stmt = select(JobRecord).where(JobRecord.id == job_id)
        result = await session.execute(stmt)
        job = result.scalar_one_or_none()

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return _job_to_dict(job)


@router.post("/{job_id}/replay", status_code=201)
async def replay_job(request: Request, job_id: str):
    """Replay a failed/dead job by creating a new pending copy."""
    from sqlalchemy import select

    store = getattr(request.app.state, "store", None)
    if store is None:
        raise HTTPException(status_code=404, detail="Job not found")

    async with store._session_factory() as session:
        stmt = select(JobRecord).where(JobRecord.id == job_id)
        result = await session.execute(stmt)
        original = result.scalar_one_or_none()

        if original is None:
            raise HTTPException(status_code=404, detail="Job not found")

        new_job = JobRecord(
            id=str(uuid4())[:26],
            queue=original.queue,
            handler=original.handler,
            payload=original.payload,
            retry_policy=original.retry_policy,
            status="pending",
            attempt=0,
            last_error=None,
            next_retry_at=None,
            heartbeat_at=None,
            heartbeat_timeout_ms=original.heartbeat_timeout_ms,
            started_at=None,
            completed_at=None,
            parent_job_id=original.id,
        )

        session.add(new_job)
        await session.commit()
        await session.refresh(new_job)

    return _job_to_dict(new_job)
