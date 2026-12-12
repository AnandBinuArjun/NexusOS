from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import check_idempotency, record_audit_and_outbox, save_idempotency
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Invoice, Order

router = APIRouter(tags=["Finance"])


class InvoiceCreate(BaseModel):
    order_id: str
    due_date: date | None = None
    reason: str = Field(default="Created draft invoice from accepted order", max_length=500)


class InvoiceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    order_id: str
    account_id: str | None
    invoice_number: str
    status: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    currency: str
    due_date: date | None
    created_by: str
    version: int
    created_at: datetime
    updated_at: datetime
    deduplicated: bool = False


@router.post("/invoices", response_model=InvoiceResponse, status_code=201)
def create_draft_invoice(
    body: InvoiceCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("finance:draft")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/invoices",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    order = db.execute(
        select(Order).where(Order.tenant_id == principal.tenant_id, Order.id == body.order_id)
    ).scalar_one_or_none()
    if order is None:
        raise ProblemError(status=404, title="Not Found", detail="Order not found in tenant.")

    # Never create duplicate invoices for the same order (crash/retry safe).
    existing = db.execute(
        select(Invoice).where(Invoice.tenant_id == principal.tenant_id, Invoice.order_id == order.id)
    ).scalar_one_or_none()
    if existing is not None:
        resp_existing = InvoiceResponse.model_validate(existing).model_dump(mode="json")
        resp_existing["deduplicated"] = True
        save_idempotency(
            db,
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            route_key="POST /api/v1/invoices",
            idempotency_key=idempotency_key,
            request_payload=payload,
            response_status=200,
            response_body=resp_existing,
        )
        db.commit()
        return JSONResponse(status_code=200, content=resp_existing)

    invoice = Invoice(
        tenant_id=principal.tenant_id,
        order_id=order.id,
        account_id=order.account_id,
        invoice_number=f"INV-DRAFT-{uuid.uuid4().hex[:8].upper()}",
        status="draft",
        subtotal=order.subtotal,
        tax_total=order.tax_total,
        total=order.total,
        currency=order.currency,
        due_date=body.due_date or (date.today() + timedelta(days=30)),
        created_by=principal.user_id,
    )
    db.add(invoice)
    db.flush()

    resp = InvoiceResponse.model_validate(invoice).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="invoice.drafted",
        event_type="invoice.drafted",
        resource_type="invoice",
        resource_id=invoice.id,
        aggregate_version=invoice.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot=resp,
        outbox_payload={"invoice_id": invoice.id, "order_id": order.id, "total": str(invoice.total)},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/invoices",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp,
    )
    db.commit()
    return resp


@router.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices(
    principal: Principal = Depends(require_permission("finance:read")),
    db: Session = Depends(get_db),
) -> list[InvoiceResponse]:
    rows = db.execute(
        select(Invoice).where(Invoice.tenant_id == principal.tenant_id).order_by(Invoice.created_at.desc()).limit(100)
    ).scalars().all()
    return [InvoiceResponse.model_validate(r) for r in rows]


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
    invoice_id: str,
    principal: Principal = Depends(require_permission("finance:read")),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    inv = db.execute(
        select(Invoice).where(Invoice.tenant_id == principal.tenant_id, Invoice.id == invoice_id)
    ).scalar_one_or_none()
    if inv is None:
        raise ProblemError(status=404, title="Not Found", detail="Invoice not found.")
    return InvoiceResponse.model_validate(inv)
