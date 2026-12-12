from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.auth import Principal, require_permission
from app.db.base import get_db
from app.db.models import AgentRun, AuditEvent, Invoice, Opportunity, OutboxEvent, Quote, Ticket, WebhookReceipt, WorkflowRun

router = APIRouter(tags=["Reports & Observability"])


class ReportsOverviewResponse(BaseModel):
    tenant_slug: str
    generated_at: datetime
    pipeline_value_by_currency: dict[str, str]
    quotes_total: int
    quotes_accepted: int
    quote_conversion_rate: float
    draft_invoices_count: int
    draft_invoice_totals_by_currency: dict[str, str]
    open_tickets_count: int
    workflow_runs_by_status: dict[str, int]
    ai_queries_total: int
    ai_abstention_rate: float
    data_freshness: str = "live"


class ObservabilityMetricsResponse(BaseModel):
    generated_at: datetime
    audit_events_total: int
    outbox_by_status: dict[str, int]
    webhook_receipts_by_status: dict[str, int]


@router.get("/reports/overview", response_model=ReportsOverviewResponse)
def get_reports_overview(
    principal: Principal = Depends(require_permission("reports:read")),
    db: Session = Depends(get_db),
) -> ReportsOverviewResponse:
    tid = principal.tenant_id

    opps = db.execute(
        select(Opportunity).where(Opportunity.tenant_id == tid, Opportunity.stage.notin_(["closed_won", "closed_lost"]))
    ).scalars().all()
    pipeline: dict[str, Decimal] = {}
    for o in opps:
        pipeline[o.currency] = pipeline.get(o.currency, Decimal("0")) + Decimal(str(o.amount))

    quotes = db.execute(select(Quote.status).where(Quote.tenant_id == tid)).scalars().all()
    quotes_total = len(quotes)
    quotes_accepted = sum(1 for s in quotes if s == "accepted")
    conv_rate = round(quotes_accepted / quotes_total, 4) if quotes_total else 0.0

    invoices = db.execute(select(Invoice).where(Invoice.tenant_id == tid)).scalars().all()
    inv_totals: dict[str, Decimal] = {}
    for inv in invoices:
        inv_totals[inv.currency] = inv_totals.get(inv.currency, Decimal("0")) + Decimal(str(inv.total))

    open_tickets = db.execute(
        select(func.count(Ticket.id)).where(Ticket.tenant_id == tid, Ticket.status.in_(["open", "pending", "escalated"]))
    ).scalar_one()

    wf_rows = db.execute(select(WorkflowRun.status).where(WorkflowRun.tenant_id == tid)).scalars().all()
    wf_by_status: dict[str, int] = {}
    for s in wf_rows:
        wf_by_status[s] = wf_by_status.get(s, 0) + 1

    ai_rows = db.execute(select(AgentRun.abstained).where(AgentRun.tenant_id == tid)).scalars().all()
    ai_total = len(ai_rows)
    abstain_rate = round(sum(1 for a in ai_rows if a) / ai_total, 4) if ai_total else 0.0

    return ReportsOverviewResponse(
        tenant_slug=principal.tenant_slug,
        generated_at=datetime.now(timezone.utc),
        pipeline_value_by_currency={k: f"{v:.2f}" for k, v in sorted(pipeline.items())},
        quotes_total=quotes_total,
        quotes_accepted=quotes_accepted,
        quote_conversion_rate=conv_rate,
        draft_invoices_count=len(invoices),
        draft_invoice_totals_by_currency={k: f"{v:.2f}" for k, v in sorted(inv_totals.items())},
        open_tickets_count=int(open_tickets),
        workflow_runs_by_status=wf_by_status,
        ai_queries_total=ai_total,
        ai_abstention_rate=abstain_rate,
    )


@router.get("/observability/metrics", response_model=ObservabilityMetricsResponse)
def get_observability_metrics(
    principal: Principal = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> ObservabilityMetricsResponse:
    tid = principal.tenant_id
    audit_total = db.execute(select(func.count(AuditEvent.id)).where(AuditEvent.tenant_id == tid)).scalar_one()

    outbox_rows = db.execute(select(OutboxEvent.status).where(OutboxEvent.tenant_id == tid)).scalars().all()
    outbox_counts: dict[str, int] = {}
    for s in outbox_rows:
        outbox_counts[s] = outbox_counts.get(s, 0) + 1

    wh_rows = db.execute(select(WebhookReceipt.status).where(WebhookReceipt.tenant_id == tid)).scalars().all()
    wh_counts: dict[str, int] = {}
    for s in wh_rows:
        wh_counts[s] = wh_counts.get(s, 0) + 1

    return ObservabilityMetricsResponse(
        generated_at=datetime.now(timezone.utc),
        audit_events_total=int(audit_total),
        outbox_by_status=outbox_counts,
        webhook_receipts_by_status=wh_counts,
    )
