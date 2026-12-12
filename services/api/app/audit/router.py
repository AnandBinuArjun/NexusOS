from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_permission
from app.db.base import get_db
from app.db.models import AuditEvent, OutboxEvent

router = APIRouter(tags=["Audit"])


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    actor_id: str
    action: str
    resource_type: str
    resource_id: str
    reason: str
    correlation_id: str
    before_snapshot: dict[str, Any] | None
    after_snapshot: dict[str, Any] | None
    occurred_at: datetime


class OutboxEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: str
    event_type: str
    schema_version: int
    aggregate_id: str
    aggregate_version: int
    actor_id: str
    correlation_id: str
    status: str
    occurred_at: datetime


@router.get("/audit", response_model=list[AuditEventResponse])
def list_audit_events(
    resource_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    stmt = select(AuditEvent).where(AuditEvent.tenant_id == principal.tenant_id)
    if resource_type:
        stmt = stmt.where(AuditEvent.resource_type == resource_type)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    rows = db.execute(stmt.order_by(AuditEvent.occurred_at.desc()).limit(limit)).scalars().all()
    return [AuditEventResponse.model_validate(r) for r in rows]


@router.get("/audit/outbox", response_model=list[OutboxEventResponse])
def list_outbox_events(
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[OutboxEventResponse]:
    rows = db.execute(
        select(OutboxEvent)
        .where(OutboxEvent.tenant_id == principal.tenant_id)
        .order_by(OutboxEvent.occurred_at.desc())
        .limit(limit)
    ).scalars().all()
    return [OutboxEventResponse.model_validate(r) for r in rows]
