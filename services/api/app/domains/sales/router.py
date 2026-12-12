from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import check_idempotency, record_audit_and_outbox, save_idempotency
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Account, Approval, Opportunity, Order, Quote, QuoteLine
from app.policy.tiers import RiskTier, canonical_action_hash

router = APIRouter(tags=["Sales"])

QUANT = Decimal("0.0001")


def _q4(val: Decimal) -> Decimal:
    return val.quantize(QUANT, rounding=ROUND_HALF_UP)


class QuoteLineInput(BaseModel):
    sku: str = Field(..., min_length=1, max_length=80)
    description: str = Field(..., min_length=1, max_length=255)
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    tax_rate: Decimal = Field(default=Decimal("0.2000"), ge=0, le=1)


class QuoteCreate(BaseModel):
    opportunity_id: str | None = None
    account_id: str | None = None
    currency: str = Field(default="GBP", min_length=3, max_length=3)
    notes: str = Field(default="", max_length=2000)
    lines: list[QuoteLineInput] = Field(..., min_length=1)
    reason: str = Field(default="Created draft quote", max_length=500)


class QuoteLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sku: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    line_subtotal: Decimal
    line_tax: Decimal
    line_total: Decimal


class QuoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    opportunity_id: str | None
    account_id: str | None
    quote_number: str
    quote_version: int
    status: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    currency: str
    notes: str
    accepted_evidence: str | None
    accepted_at: datetime | None
    created_by: str
    version: int
    created_at: datetime
    updated_at: datetime
    lines: list[QuoteLineResponse] = []


class QuoteSubmitRequest(BaseModel):
    version: int = Field(..., ge=1)
    reason: str = Field(default="Submitted quote for approval", max_length=500)


class QuoteSubmitResponse(BaseModel):
    quote_id: str
    status: str
    approval_id: str
    action_hash: str
    risk_tier: str


class QuoteAcceptRequest(BaseModel):
    version: int = Field(..., ge=1)
    acceptance_evidence: str = Field(..., min_length=3, max_length=1000)
    reason: str = Field(default="Customer accepted quote", max_length=500)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    quote_id: str
    quote_version: int
    account_id: str | None
    order_number: str
    status: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    currency: str
    accepted_evidence: str
    created_by: str
    version: int
    created_at: datetime
    updated_at: datetime


def _quote_with_lines(db: Session, quote: Quote) -> dict:
    lines = db.execute(
        select(QuoteLine).where(QuoteLine.tenant_id == quote.tenant_id, QuoteLine.quote_id == quote.id)
    ).scalars().all()
    data = QuoteResponse.model_validate(quote).model_dump(mode="json")
    data["lines"] = [QuoteLineResponse.model_validate(line).model_dump(mode="json") for line in lines]
    return data


@router.post("/quotes", response_model=QuoteResponse, status_code=201)
def create_quote(
    body: QuoteCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/quotes",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    if body.opportunity_id:
        opp = db.execute(
            select(Opportunity.id).where(
                Opportunity.tenant_id == principal.tenant_id, Opportunity.id == body.opportunity_id
            )
        ).scalar_one_or_none()
        if opp is None:
            raise ProblemError(status=404, title="Not Found", detail="Opportunity not found in tenant.")
    if body.account_id:
        acct = db.execute(
            select(Account.id).where(Account.tenant_id == principal.tenant_id, Account.id == body.account_id)
        ).scalar_one_or_none()
        if acct is None:
            raise ProblemError(status=404, title="Not Found", detail="Account not found in tenant.")

    # Server-calculated Decimal totals (never trust client-computed totals).
    subtotal = Decimal("0.0000")
    tax_total = Decimal("0.0000")
    computed_lines: list[QuoteLine] = []

    quote_number = f"QT-{uuid.uuid4().hex[:8].upper()}"
    quote = Quote(
        tenant_id=principal.tenant_id,
        opportunity_id=body.opportunity_id,
        account_id=body.account_id,
        quote_number=quote_number,
        quote_version=1,
        status="draft",
        currency=body.currency.upper(),
        notes=body.notes.strip(),
        created_by=principal.user_id,
    )
    db.add(quote)
    db.flush()

    for line_in in body.lines:
        l_sub = _q4(line_in.quantity * line_in.unit_price)
        l_tax = _q4(l_sub * line_in.tax_rate)
        l_tot = _q4(l_sub + l_tax)
        subtotal += l_sub
        tax_total += l_tax
        computed_lines.append(
            QuoteLine(
                tenant_id=principal.tenant_id,
                quote_id=quote.id,
                sku=line_in.sku.strip(),
                description=line_in.description.strip(),
                quantity=_q4(line_in.quantity),
                unit_price=_q4(line_in.unit_price),
                tax_rate=_q4(line_in.tax_rate),
                line_subtotal=l_sub,
                line_tax=l_tax,
                line_total=l_tot,
            )
        )

    quote.subtotal = _q4(subtotal)
    quote.tax_total = _q4(tax_total)
    quote.total = _q4(subtotal + tax_total)
    db.add_all(computed_lines)
    db.flush()

    resp = _quote_with_lines(db, quote)
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="quote.created",
        event_type="quote.created",
        resource_type="quote",
        resource_id=quote.id,
        aggregate_version=quote.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"quote_number": quote.quote_number, "total": str(quote.total), "currency": quote.currency},
        outbox_payload={"quote_id": quote.id, "quote_number": quote.quote_number, "total": str(quote.total)},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/quotes",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp,
    )
    db.commit()
    return resp


@router.get("/quotes", response_model=list[QuoteResponse])
def list_quotes(
    status: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(Quote).where(Quote.tenant_id == principal.tenant_id)
    if status:
        stmt = stmt.where(Quote.status == status)
    rows = db.execute(stmt.order_by(Quote.created_at.desc()).limit(100)).scalars().all()
    return [_quote_with_lines(db, q) for q in rows]


@router.get("/quotes/{quote_id}", response_model=QuoteResponse)
def get_quote(
    quote_id: str,
    principal: Principal = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> dict:
    quote = db.execute(
        select(Quote).where(Quote.tenant_id == principal.tenant_id, Quote.id == quote_id)
    ).scalar_one_or_none()
    if quote is None:
        raise ProblemError(status=404, title="Not Found", detail="Quote not found.")
    return _quote_with_lines(db, quote)


@router.post("/quotes/{quote_id}/submit", response_model=QuoteSubmitResponse)
def submit_quote(
    quote_id: str,
    body: QuoteSubmitRequest,
    principal: Principal = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
) -> QuoteSubmitResponse:
    quote = db.execute(
        select(Quote).where(Quote.tenant_id == principal.tenant_id, Quote.id == quote_id)
    ).scalar_one_or_none()
    if quote is None:
        raise ProblemError(status=404, title="Not Found", detail="Quote not found.")
    if quote.version != body.version:
        raise ProblemError(
            status=409,
            title="Version Conflict",
            detail=f"Expected quote version {body.version}, current version is {quote.version}.",
        )
    if quote.status != "draft":
        raise ProblemError(status=409, title="Invalid State", detail=f"Only draft quotes can be submitted (status={quote.status}).")

    quote.status = "pending_approval"
    quote.version += 1
    db.flush()

    action_hash = canonical_action_hash(
        tenant_id=principal.tenant_id,
        tool="quote.approve",
        resource_id=quote.id,
        resource_version=quote.version,
        arguments={
            "quote_number": quote.quote_number,
            "quote_version": quote.quote_version,
            "total": str(quote.total),
            "currency": quote.currency,
        },
    )
    approval = Approval(
        tenant_id=principal.tenant_id,
        resource_type="quote",
        resource_id=quote.id,
        resource_version=quote.version,
        risk_tier=RiskTier.R2_CONSEQUENTIAL.value,
        action_type="quote.approve",
        action_hash=action_hash,
        requested_by=principal.user_id,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(approval)
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="quote.submitted",
        event_type="quote.submitted",
        resource_type="quote",
        resource_id=quote.id,
        aggregate_version=quote.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"status": quote.status, "approval_id": approval.id, "action_hash": action_hash},
        outbox_payload={"quote_id": quote.id, "approval_id": approval.id, "action_hash": action_hash},
    )
    db.commit()
    return QuoteSubmitResponse(
        quote_id=quote.id,
        status=quote.status,
        approval_id=approval.id,
        action_hash=action_hash,
        risk_tier=approval.risk_tier,
    )


@router.post("/quotes/{quote_id}/accept", response_model=OrderResponse, status_code=201)
def accept_quote(
    quote_id: str,
    body: QuoteAcceptRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("sales:write")),
    db: Session = Depends(get_db),
):
    payload = {"quote_id": quote_id, **body.model_dump(mode="json")}
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key=f"POST /api/v1/quotes/{quote_id}/accept",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    quote = db.execute(
        select(Quote).where(Quote.tenant_id == principal.tenant_id, Quote.id == quote_id)
    ).scalar_one_or_none()
    if quote is None:
        raise ProblemError(status=404, title="Not Found", detail="Quote not found.")

    # Idempotent safety: if an order already exists for this exact quote version, return it (200).
    existing_order = db.execute(
        select(Order).where(
            Order.tenant_id == principal.tenant_id,
            Order.quote_id == quote.id,
            Order.quote_version == quote.quote_version,
        )
    ).scalar_one_or_none()
    if existing_order is not None:
        resp_existing = OrderResponse.model_validate(existing_order).model_dump(mode="json")
        return JSONResponse(status_code=200, content=resp_existing)

    if quote.version != body.version:
        raise ProblemError(
            status=409,
            title="Version Conflict",
            detail=f"Expected quote version {body.version}, current version is {quote.version}.",
        )
    if quote.status != "approved":
        raise ProblemError(
            status=409,
            title="Approval Required",
            detail=f"Only approved quotes can be accepted (current status={quote.status}).",
        )

    quote.status = "accepted"
    quote.accepted_evidence = body.acceptance_evidence.strip()
    quote.accepted_at = datetime.now(timezone.utc)
    quote.version += 1

    order = Order(
        tenant_id=principal.tenant_id,
        quote_id=quote.id,
        quote_version=quote.quote_version,
        account_id=quote.account_id,
        order_number=f"ORD-{uuid.uuid4().hex[:8].upper()}",
        status="accepted",
        subtotal=quote.subtotal,
        tax_total=quote.tax_total,
        total=quote.total,
        currency=quote.currency,
        accepted_evidence=quote.accepted_evidence,
        created_by=principal.user_id,
    )
    db.add(order)
    db.flush()

    resp = OrderResponse.model_validate(order).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="quote.accepted",
        event_type="quote.accepted",
        resource_type="quote",
        resource_id=quote.id,
        aggregate_version=quote.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"order_id": order.id, "order_number": order.order_number, "evidence": quote.accepted_evidence},
        outbox_payload={"quote_id": quote.id, "order_id": order.id, "order_number": order.order_number},
    )
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="order.created",
        event_type="order.created",
        resource_type="order",
        resource_id=order.id,
        aggregate_version=order.version,
        reason=f"Created from accepted quote {quote.quote_number} v{quote.quote_version}",
        correlation_id=principal.correlation_id,
        after_snapshot=resp,
        outbox_payload={"order_id": order.id, "quote_id": quote.id, "total": str(order.total)},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key=f"POST /api/v1/quotes/{quote_id}/accept",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp,
    )
    db.commit()
    return resp


@router.get("/orders", response_model=list[OrderResponse])
def list_orders(
    principal: Principal = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> list[OrderResponse]:
    rows = db.execute(
        select(Order).where(Order.tenant_id == principal.tenant_id).order_by(Order.created_at.desc()).limit(100)
    ).scalars().all()
    return [OrderResponse.model_validate(r) for r in rows]


@router.get("/orders/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    principal: Principal = Depends(require_permission("sales:read")),
    db: Session = Depends(get_db),
) -> OrderResponse:
    order = db.execute(
        select(Order).where(Order.tenant_id == principal.tenant_id, Order.id == order_id)
    ).scalar_one_or_none()
    if order is None:
        raise ProblemError(status=404, title="Not Found", detail="Order not found.")
    return OrderResponse.model_validate(order)
