from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import check_idempotency, record_audit_and_outbox, save_idempotency
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Account, Ticket

router = APIRouter(tags=["Support"])

TicketStatus = Literal["open", "pending", "escalated", "resolved", "closed"]
TicketPriority = Literal["low", "medium", "high", "urgent"]


class TicketCreate(BaseModel):
    account_id: str | None = None
    subject: str = Field(..., min_length=3, max_length=255)
    body: str = Field(..., min_length=3, max_length=10000)
    priority: TicketPriority = "medium"
    reason: str = Field(default="Support ticket opened", max_length=500)


class TicketUpdate(BaseModel):
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assigned_to: str | None = None
    reason: str = Field(default="Updated ticket", max_length=500)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    account_id: str | None
    subject: str
    body: str
    status: str
    priority: str
    assigned_to: str | None
    created_by: str
    version: int
    created_at: datetime
    updated_at: datetime


@router.post("/tickets", response_model=TicketResponse, status_code=201)
def create_ticket(
    body: TicketCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("support:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/tickets",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    if body.account_id:
        acct = db.execute(
            select(Account.id).where(Account.tenant_id == principal.tenant_id, Account.id == body.account_id)
        ).scalar_one_or_none()
        if acct is None:
            raise ProblemError(status=404, title="Not Found", detail="Account not found in tenant.")

    ticket = Ticket(
        tenant_id=principal.tenant_id,
        account_id=body.account_id,
        subject=body.subject.strip(),
        body=body.body.strip(),
        priority=body.priority,
        status="open",
        created_by=principal.user_id,
    )
    db.add(ticket)
    db.flush()

    resp = TicketResponse.model_validate(ticket).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="ticket.created",
        event_type="ticket.created",
        resource_type="ticket",
        resource_id=ticket.id,
        aggregate_version=ticket.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"subject": ticket.subject, "priority": ticket.priority, "status": ticket.status},
        outbox_payload={"ticket_id": ticket.id, "priority": ticket.priority, "status": ticket.status},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/tickets",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp,
    )
    db.commit()
    return resp


@router.get("/tickets", response_model=list[TicketResponse])
def list_tickets(
    status: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("support:read")),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    stmt = select(Ticket).where(Ticket.tenant_id == principal.tenant_id)
    if status:
        stmt = stmt.where(Ticket.status == status)
    rows = db.execute(stmt.order_by(Ticket.created_at.desc()).limit(100)).scalars().all()
    return [TicketResponse.model_validate(r) for r in rows]


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: str,
    principal: Principal = Depends(require_permission("support:read")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    t = db.execute(
        select(Ticket).where(Ticket.tenant_id == principal.tenant_id, Ticket.id == ticket_id)
    ).scalar_one_or_none()
    if t is None:
        raise ProblemError(status=404, title="Not Found", detail="Ticket not found.")
    return TicketResponse.model_validate(t)


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: str,
    body: TicketUpdate,
    if_match: str | None = Header(default=None, alias="If-Match"),
    principal: Principal = Depends(require_permission("support:write")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    t = db.execute(
        select(Ticket).where(Ticket.tenant_id == principal.tenant_id, Ticket.id == ticket_id)
    ).scalar_one_or_none()
    if t is None:
        raise ProblemError(status=404, title="Not Found", detail="Ticket not found.")
    if if_match:
        expected = int(if_match.strip().strip('"'))
        if expected != t.version:
            raise ProblemError(
                status=409,
                title="Version Conflict",
                detail=f"Expected ticket version {expected}, current version is {t.version}.",
            )

    before = {"status": t.status, "priority": t.priority, "assigned_to": t.assigned_to}
    if body.status is not None:
        t.status = body.status
    if body.priority is not None:
        t.priority = body.priority
    if body.assigned_to is not None:
        t.assigned_to = body.assigned_to
    t.version += 1

    after = {"status": t.status, "priority": t.priority, "assigned_to": t.assigned_to}
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="ticket.updated",
        event_type="ticket.updated",
        resource_type="ticket",
        resource_id=t.id,
        aggregate_version=t.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        before_snapshot=before,
        after_snapshot=after,
        outbox_payload={"ticket_id": t.id, "status": t.status, "priority": t.priority},
    )
    db.commit()
    return TicketResponse.model_validate(t)
