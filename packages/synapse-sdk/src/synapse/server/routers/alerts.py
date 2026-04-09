"""Alerts router — alert rules and fired alert events."""
from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import select

from synapse.db.models import AlertEventRecord, AlertRuleRecord

router = APIRouter(prefix="/alerts", tags=["alerts"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class CreateAlertRequest(BaseModel):
    """Body for POST /alerts."""

    name: str
    signal_name: str
    mode: str = "threshold"
    config: dict[str, Any] = {}
    notification_channel: dict[str, Any] = {}
    enabled: bool = True


class UpdateAlertRequest(BaseModel):
    """Body for PUT /alerts/{alert_id}."""

    name: str | None = None
    signal_name: str | None = None
    mode: str | None = None
    config: dict[str, Any] | None = None
    notification_channel: dict[str, Any] | None = None
    enabled: bool | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_store(request: Request) -> Any | None:
    """Retrieve the state store from the sub-app, or None if not wired yet."""
    return getattr(request.app.state, "store", None)


def _serialize_rule(row: AlertRuleRecord) -> dict[str, Any]:
    """Convert an AlertRuleRecord to a JSON-safe dict."""
    return {
        "id": row.id,
        "name": row.name,
        "signal_name": row.signal_name,
        "mode": row.mode,
        "config": row.config,
        "notification_channel": row.notification_channel,
        "enabled": row.enabled,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _serialize_event(row: AlertEventRecord) -> dict[str, Any]:
    """Convert an AlertEventRecord to a JSON-safe dict."""
    return {
        "id": row.id,
        "rule_id": row.rule_id,
        "triggered_at": row.triggered_at.isoformat() if row.triggered_at else None,
        "matched_run_ids": row.matched_run_ids,
        "notification_status": row.notification_status,
        "data": row.data,
    }


# ---------------------------------------------------------------------------
# POST /alerts — create alert rule
# ---------------------------------------------------------------------------


@router.post("", status_code=201)
async def create_alert_rule(body: CreateAlertRequest, request: Request) -> dict[str, Any]:
    """Create an alert rule."""
    store = _get_store(request)
    if store is None:
        raise HTTPException(status_code=503, detail="Store not available")

    rule = AlertRuleRecord(
        id=str(uuid4())[:26],
        name=body.name,
        signal_name=body.signal_name,
        mode=body.mode,
        config=body.config,
        notification_channel=body.notification_channel,
        enabled=body.enabled,
    )

    async with store._session_factory() as session:
        session.add(rule)
        await session.commit()
        await session.refresh(rule)

    return _serialize_rule(rule)


# ---------------------------------------------------------------------------
# GET /alerts — list alert rules
# ---------------------------------------------------------------------------


@router.get("")
async def list_alert_rules(
    request: Request,
    enabled: bool | None = Query(default=None),
    signal_name: str | None = Query(default=None),
) -> dict[str, Any]:
    """List alert rules with optional filters."""
    store = _get_store(request)
    if store is None:
        return {"rules": [], "total": 0}

    stmt = select(AlertRuleRecord)
    if enabled is not None:
        stmt = stmt.where(AlertRuleRecord.enabled == enabled)
    if signal_name is not None:
        stmt = stmt.where(AlertRuleRecord.signal_name == signal_name)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        rows = result.scalars().all()

    rules = [_serialize_rule(r) for r in rows]
    return {"rules": rules, "total": len(rules)}


# ---------------------------------------------------------------------------
# PUT /alerts/{alert_id} — update alert rule
# ---------------------------------------------------------------------------


@router.put("/{alert_id}")
async def update_alert_rule(
    alert_id: str, body: UpdateAlertRequest, request: Request
) -> dict[str, Any]:
    """Update an alert rule."""
    store = _get_store(request)
    if store is None:
        raise HTTPException(status_code=503, detail="Store not available")

    async with store._session_factory() as session:
        stmt = select(AlertRuleRecord).where(AlertRuleRecord.id == alert_id)
        result = await session.execute(stmt)
        rule = result.scalar_one_or_none()
        if rule is None:
            raise HTTPException(status_code=404, detail=f"Alert rule {alert_id} not found")

        # Apply partial updates
        update_data = body.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(rule, field, value)

        await session.commit()
        await session.refresh(rule)

    return _serialize_rule(rule)


# ---------------------------------------------------------------------------
# DELETE /alerts/{alert_id} — delete alert rule
# ---------------------------------------------------------------------------


@router.delete("/{alert_id}")
async def delete_alert_rule(alert_id: str, request: Request) -> dict[str, Any]:
    """Delete an alert rule."""
    store = _get_store(request)
    if store is None:
        raise HTTPException(status_code=503, detail="Store not available")

    async with store._session_factory() as session:
        stmt = select(AlertRuleRecord).where(AlertRuleRecord.id == alert_id)
        result = await session.execute(stmt)
        rule = result.scalar_one_or_none()
        if rule is None:
            raise HTTPException(status_code=404, detail=f"Alert rule {alert_id} not found")

        await session.delete(rule)
        await session.commit()

    return {"status": "deleted", "id": alert_id}


# ---------------------------------------------------------------------------
# GET /alerts/{alert_id}/events — list events for a rule
# ---------------------------------------------------------------------------


@router.get("/{alert_id}/events")
async def list_alert_events(alert_id: str, request: Request) -> dict[str, Any]:
    """Get alert events for a rule."""
    store = _get_store(request)
    if store is None:
        return {"events": [], "total": 0}

    stmt = select(AlertEventRecord).where(AlertEventRecord.rule_id == alert_id)

    async with store._session_factory() as session:
        result = await session.execute(stmt)
        rows = result.scalars().all()

    events = [_serialize_event(r) for r in rows]
    return {"events": events, "total": len(events)}
