from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import JSONResponse
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.audit.service import check_idempotency, record_audit_and_outbox, save_idempotency
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.core.pagination import decode_cursor, encode_cursor
from app.db.base import get_db
from app.db.models import Account, Activity, AuditEvent, Contact, Lead, Opportunity, OpportunityStageHistory
from app.domains.crm.schemas import (
    AccountCreate,
    AccountResponse,
    AccountUpdate,
    ActivityCreate,
    ActivityResponse,
    ContactCreate,
    ContactResponse,
    CursorPage,
    DashboardSummaryResponse,
    LeadCreate,
    LeadResponse,
    LeadUpdate,
    OpportunityCreate,
    OpportunityHistoryResponse,
    OpportunityResponse,
    OpportunityUpdate,
)

router = APIRouter(tags=["CRM"])


def _parse_if_match(if_match: str | None) -> int | None:
    if not if_match:
        return None
    cleaned = if_match.strip().strip('"').strip("'")
    if cleaned.startswith("W/"):
        cleaned = cleaned[2:].strip().strip('"')
    try:
        return int(cleaned)
    except ValueError as exc:
        raise ProblemError(
            status=422,
            title="Invalid If-Match Header",
            detail="If-Match must be an integer record version.",
        ) from exc


def _check_version(expected: int | None, actual: int) -> None:
    if expected is not None and expected != actual:
        raise ProblemError(
            status=409,
            title="Version Conflict",
            detail=f"Expected version {expected}, but current version is {actual}.",
            error_type="https://nexusos.invalid/problems/version-conflict",
        )


def _apply_cursor(stmt, model, cursor: str | None):
    if not cursor:
        return stmt
    try:
        ts, rec_id = decode_cursor(cursor)
    except ValueError as exc:
        raise ProblemError(status=422, title="Invalid Cursor", detail=str(exc)) from exc
    return stmt.where(
        or_(
            model.created_at < ts,
            and_(model.created_at == ts, model.id < rec_id),
        )
    )


# ----------------------------------------------------------------------------
# Dashboard Summary (real live DB aggregates only — zero fake metrics)
# ----------------------------------------------------------------------------
@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    tid = principal.tenant_id
    accounts_count = db.execute(select(func.count(Account.id)).where(Account.tenant_id == tid)).scalar_one()
    contacts_count = db.execute(select(func.count(Contact.id)).where(Contact.tenant_id == tid)).scalar_one()
    leads_count = db.execute(select(func.count(Lead.id)).where(Lead.tenant_id == tid)).scalar_one()
    open_opps = db.execute(
        select(Opportunity).where(
            Opportunity.tenant_id == tid,
            Opportunity.stage.notin_(["closed_won", "closed_lost"]),
        )
    ).scalars().all()
    totals: dict[str, Decimal] = {}
    for opp in open_opps:
        totals[opp.currency] = totals.get(opp.currency, Decimal("0.0000")) + Decimal(str(opp.amount))
    audit_count = db.execute(select(func.count(AuditEvent.id)).where(AuditEvent.tenant_id == tid)).scalar_one()
    return DashboardSummaryResponse(
        tenant_slug=principal.tenant_slug,
        tenant_name=principal.tenant_name,
        generated_at=datetime.now(timezone.utc),
        accounts_count=int(accounts_count),
        contacts_count=int(contacts_count),
        leads_count=int(leads_count),
        open_opportunities_count=len(open_opps),
        pipeline_totals_by_currency={k: f"{v:.2f}" for k, v in sorted(totals.items())},
        recent_audit_events_count=int(audit_count),
    )


# ----------------------------------------------------------------------------
# Accounts
# ----------------------------------------------------------------------------
@router.post("/accounts", response_model=AccountResponse, status_code=201)
def create_account(
    body: AccountCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/accounts",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    account = Account(
        tenant_id=principal.tenant_id,
        name=body.name.strip(),
        industry=body.industry,
        website=body.website,
        status=body.status,
        owner_id=principal.user_id,
    )
    db.add(account)
    db.flush()

    resp_dict = AccountResponse.model_validate(account).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="account.created",
        event_type="account.created",
        resource_type="account",
        resource_id=account.id,
        aggregate_version=account.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot=resp_dict,
        outbox_payload={"account_id": account.id, "name": account.name, "status": account.status},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/accounts",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp_dict,
    )
    db.commit()
    return resp_dict


@router.get("/accounts", response_model=CursorPage)
def list_accounts(
    status: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> CursorPage:
    stmt = select(Account).where(Account.tenant_id == principal.tenant_id)
    if status:
        stmt = stmt.where(Account.status == status)
    if q:
        stmt = stmt.where(Account.name.ilike(f"%{q.strip()}%"))
    stmt = _apply_cursor(stmt, Account, cursor).order_by(Account.created_at.desc(), Account.id.desc()).limit(limit + 1)
    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = encode_cursor(last.created_at, last.id)
        rows = rows[:limit]
    return CursorPage(items=[AccountResponse.model_validate(r).model_dump(mode="json") for r in rows], next_cursor=next_cursor)


@router.get("/accounts/{account_id}", response_model=AccountResponse)
def get_account(
    account_id: str,
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> AccountResponse:
    account = db.execute(
        select(Account).where(Account.tenant_id == principal.tenant_id, Account.id == account_id)
    ).scalar_one_or_none()
    if account is None:
        raise ProblemError(status=404, title="Not Found", detail="Account not found.")
    return AccountResponse.model_validate(account)


@router.patch("/accounts/{account_id}", response_model=AccountResponse)
def update_account(
    account_id: str,
    body: AccountUpdate,
    if_match: str | None = Header(default=None, alias="If-Match"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
) -> AccountResponse:
    account = db.execute(
        select(Account).where(Account.tenant_id == principal.tenant_id, Account.id == account_id)
    ).scalar_one_or_none()
    if account is None:
        raise ProblemError(status=404, title="Not Found", detail="Account not found.")
    _check_version(_parse_if_match(if_match), account.version)

    before = AccountResponse.model_validate(account).model_dump(mode="json")
    if body.name is not None:
        account.name = body.name.strip()
    if body.industry is not None:
        account.industry = body.industry
    if body.website is not None:
        account.website = body.website
    if body.status is not None:
        account.status = body.status
    account.version += 1
    db.flush()

    after = AccountResponse.model_validate(account).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="account.updated",
        event_type="account.updated",
        resource_type="account",
        resource_id=account.id,
        aggregate_version=account.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        before_snapshot=before,
        after_snapshot=after,
        outbox_payload={"account_id": account.id, "version": account.version},
    )
    db.commit()
    return AccountResponse.model_validate(account)


# ----------------------------------------------------------------------------
# Contacts
# ----------------------------------------------------------------------------
@router.post("/contacts", response_model=ContactResponse, status_code=201)
def create_contact(
    body: ContactCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/contacts",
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
            raise ProblemError(status=404, title="Not Found", detail="Referenced account not found in tenant.")

    email_norm = str(body.email).strip().lower()
    dup = db.execute(
        select(Contact.id).where(Contact.tenant_id == principal.tenant_id, Contact.email == email_norm)
    ).scalar_one_or_none()
    if dup is not None:
        raise ProblemError(status=409, title="Conflict", detail="A contact with this email already exists.")

    contact = Contact(
        tenant_id=principal.tenant_id,
        account_id=body.account_id,
        email=email_norm,
        full_name=body.full_name.strip(),
        phone=body.phone,
        job_title=body.job_title,
    )
    db.add(contact)
    db.flush()

    resp_dict = ContactResponse.model_validate(contact).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="contact.created",
        event_type="contact.created",
        resource_type="contact",
        resource_id=contact.id,
        aggregate_version=contact.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot=resp_dict,
        outbox_payload={"contact_id": contact.id, "account_id": contact.account_id},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/contacts",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp_dict,
    )
    db.commit()
    return resp_dict


@router.get("/contacts", response_model=CursorPage)
def list_contacts(
    account_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> CursorPage:
    stmt = select(Contact).where(Contact.tenant_id == principal.tenant_id)
    if account_id:
        stmt = stmt.where(Contact.account_id == account_id)
    stmt = _apply_cursor(stmt, Contact, cursor).order_by(Contact.created_at.desc(), Contact.id.desc()).limit(limit + 1)
    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = encode_cursor(last.created_at, last.id)
        rows = rows[:limit]
    return CursorPage(items=[ContactResponse.model_validate(r).model_dump(mode="json") for r in rows], next_cursor=next_cursor)


# ----------------------------------------------------------------------------
# Leads (deduplicated per tenant by normalized email)
# ----------------------------------------------------------------------------
@router.post("/leads", response_model=LeadResponse, status_code=201)
def create_lead(
    body: LeadCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/leads",
        idempotency_key=idempotency_key,
        request_payload=payload,
    )
    if replay is not None:
        return JSONResponse(status_code=replay[0], content=replay[1])

    dedupe_key = str(body.contact_email).strip().lower()
    existing = db.execute(
        select(Lead).where(Lead.tenant_id == principal.tenant_id, Lead.dedupe_key == dedupe_key)
    ).scalar_one_or_none()
    if existing is not None:
        resp_existing = LeadResponse.model_validate(existing).model_dump(mode="json")
        resp_existing["deduplicated"] = True
        save_idempotency(
            db,
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            route_key="POST /api/v1/leads",
            idempotency_key=idempotency_key,
            request_payload=payload,
            response_status=200,
            response_body=resp_existing,
        )
        db.commit()
        return JSONResponse(status_code=200, content=resp_existing)

    lead = Lead(
        tenant_id=principal.tenant_id,
        source=body.source.strip(),
        contact_email=dedupe_key,
        contact_name=body.contact_name.strip(),
        company_name=body.company_name.strip() if body.company_name else None,
        intent=body.intent.strip(),
        dedupe_key=dedupe_key,
        status="new",
        owner_id=principal.user_id,
    )
    db.add(lead)
    db.flush()

    resp_dict = LeadResponse.model_validate(lead).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="lead.created",
        event_type="lead.created",
        resource_type="lead",
        resource_id=lead.id,
        aggregate_version=lead.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot=resp_dict,
        outbox_payload={"lead_id": lead.id, "source": lead.source, "status": lead.status},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/leads",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp_dict,
    )
    db.commit()
    return resp_dict


@router.get("/leads", response_model=CursorPage)
def list_leads(
    status: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> CursorPage:
    stmt = select(Lead).where(Lead.tenant_id == principal.tenant_id)
    if status:
        stmt = stmt.where(Lead.status == status)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(Lead.contact_name.ilike(pattern), Lead.contact_email.ilike(pattern), Lead.company_name.ilike(pattern))
        )
    stmt = _apply_cursor(stmt, Lead, cursor).order_by(Lead.created_at.desc(), Lead.id.desc()).limit(limit + 1)
    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = encode_cursor(last.created_at, last.id)
        rows = rows[:limit]
    return CursorPage(items=[LeadResponse.model_validate(r).model_dump(mode="json") for r in rows], next_cursor=next_cursor)


@router.get("/leads/{lead_id}", response_model=LeadResponse)
def get_lead(
    lead_id: str,
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> LeadResponse:
    lead = db.execute(select(Lead).where(Lead.tenant_id == principal.tenant_id, Lead.id == lead_id)).scalar_one_or_none()
    if lead is None:
        raise ProblemError(status=404, title="Not Found", detail="Lead not found.")
    return LeadResponse.model_validate(lead)


@router.patch("/leads/{lead_id}", response_model=LeadResponse)
def update_lead(
    lead_id: str,
    body: LeadUpdate,
    if_match: str | None = Header(default=None, alias="If-Match"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
) -> LeadResponse:
    lead = db.execute(select(Lead).where(Lead.tenant_id == principal.tenant_id, Lead.id == lead_id)).scalar_one_or_none()
    if lead is None:
        raise ProblemError(status=404, title="Not Found", detail="Lead not found.")
    _check_version(_parse_if_match(if_match), lead.version)

    before = LeadResponse.model_validate(lead).model_dump(mode="json")
    if body.status is not None:
        lead.status = body.status
    if body.intent is not None:
        lead.intent = body.intent.strip()
    if body.company_name is not None:
        lead.company_name = body.company_name.strip()
    lead.version += 1
    db.flush()

    after = LeadResponse.model_validate(lead).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="lead.updated",
        event_type="lead.updated",
        resource_type="lead",
        resource_id=lead.id,
        aggregate_version=lead.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        before_snapshot=before,
        after_snapshot=after,
        outbox_payload={"lead_id": lead.id, "status": lead.status, "version": lead.version},
    )
    db.commit()
    return LeadResponse.model_validate(lead)


# ----------------------------------------------------------------------------
# Opportunities (with explicit stage history & decimal money)
# ----------------------------------------------------------------------------
@router.post("/opportunities", response_model=OpportunityResponse, status_code=201)
def create_opportunity(
    body: OpportunityCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
):
    payload = body.model_dump(mode="json")
    replay = check_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/opportunities",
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
            raise ProblemError(status=404, title="Not Found", detail="Referenced account not found in tenant.")

    opp = Opportunity(
        tenant_id=principal.tenant_id,
        account_id=body.account_id,
        title=body.title.strip(),
        stage=body.stage,
        amount=body.amount,
        currency=body.currency.upper(),
        expected_close_date=body.expected_close_date,
        owner_id=principal.user_id,
    )
    db.add(opp)
    db.flush()

    db.add(
        OpportunityStageHistory(
            tenant_id=principal.tenant_id,
            opportunity_id=opp.id,
            from_stage=None,
            to_stage=opp.stage,
            changed_by=principal.user_id,
            reason=body.reason,
            correlation_id=principal.correlation_id,
        )
    )

    resp_dict = OpportunityResponse.model_validate(opp).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="opportunity.created",
        event_type="opportunity.created",
        resource_type="opportunity",
        resource_id=opp.id,
        aggregate_version=opp.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot=resp_dict,
        outbox_payload={"opportunity_id": opp.id, "stage": opp.stage, "amount": str(opp.amount), "currency": opp.currency},
    )
    save_idempotency(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        route_key="POST /api/v1/opportunities",
        idempotency_key=idempotency_key,
        request_payload=payload,
        response_status=201,
        response_body=resp_dict,
    )
    db.commit()
    return resp_dict


@router.get("/opportunities", response_model=CursorPage)
def list_opportunities(
    stage: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> CursorPage:
    stmt = select(Opportunity).where(Opportunity.tenant_id == principal.tenant_id)
    if stage:
        stmt = stmt.where(Opportunity.stage == stage)
    if account_id:
        stmt = stmt.where(Opportunity.account_id == account_id)
    stmt = _apply_cursor(stmt, Opportunity, cursor).order_by(Opportunity.created_at.desc(), Opportunity.id.desc()).limit(limit + 1)
    rows = db.execute(stmt).scalars().all()
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = encode_cursor(last.created_at, last.id)
        rows = rows[:limit]
    return CursorPage(items=[OpportunityResponse.model_validate(r).model_dump(mode="json") for r in rows], next_cursor=next_cursor)


@router.get("/opportunities/{opportunity_id}", response_model=OpportunityResponse)
def get_opportunity(
    opportunity_id: str,
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> OpportunityResponse:
    opp = db.execute(
        select(Opportunity).where(Opportunity.tenant_id == principal.tenant_id, Opportunity.id == opportunity_id)
    ).scalar_one_or_none()
    if opp is None:
        raise ProblemError(status=404, title="Not Found", detail="Opportunity not found.")
    return OpportunityResponse.model_validate(opp)


@router.get("/opportunities/{opportunity_id}/history", response_model=list[OpportunityHistoryResponse])
def get_opportunity_history(
    opportunity_id: str,
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> list[OpportunityHistoryResponse]:
    rows = db.execute(
        select(OpportunityStageHistory)
        .where(
            OpportunityStageHistory.tenant_id == principal.tenant_id,
            OpportunityStageHistory.opportunity_id == opportunity_id,
        )
        .order_by(OpportunityStageHistory.occurred_at.desc())
    ).scalars().all()
    return [OpportunityHistoryResponse.model_validate(r) for r in rows]


@router.patch("/opportunities/{opportunity_id}", response_model=OpportunityResponse)
def update_opportunity(
    opportunity_id: str,
    body: OpportunityUpdate,
    if_match: str | None = Header(default=None, alias="If-Match"),
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
) -> OpportunityResponse:
    opp = db.execute(
        select(Opportunity).where(Opportunity.tenant_id == principal.tenant_id, Opportunity.id == opportunity_id)
    ).scalar_one_or_none()
    if opp is None:
        raise ProblemError(status=404, title="Not Found", detail="Opportunity not found.")
    _check_version(_parse_if_match(if_match), opp.version)

    before = OpportunityResponse.model_validate(opp).model_dump(mode="json")
    old_stage = opp.stage
    if body.title is not None:
        opp.title = body.title.strip()
    if body.stage is not None:
        opp.stage = body.stage
    if body.amount is not None:
        opp.amount = body.amount
    if body.currency is not None:
        opp.currency = body.currency.upper()
    if body.expected_close_date is not None:
        opp.expected_close_date = body.expected_close_date
    opp.version += 1

    if body.stage is not None and body.stage != old_stage:
        db.add(
            OpportunityStageHistory(
                tenant_id=principal.tenant_id,
                opportunity_id=opp.id,
                from_stage=old_stage,
                to_stage=opp.stage,
                changed_by=principal.user_id,
                reason=body.reason,
                correlation_id=principal.correlation_id,
            )
        )
    db.flush()

    after = OpportunityResponse.model_validate(opp).model_dump(mode="json")
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="opportunity.updated" if old_stage == opp.stage else "opportunity.stage_changed",
        event_type="opportunity.updated" if old_stage == opp.stage else "opportunity.stage_changed",
        resource_type="opportunity",
        resource_id=opp.id,
        aggregate_version=opp.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        before_snapshot=before,
        after_snapshot=after,
        outbox_payload={"opportunity_id": opp.id, "from_stage": old_stage, "to_stage": opp.stage, "version": opp.version},
    )
    db.commit()
    return OpportunityResponse.model_validate(opp)


# ----------------------------------------------------------------------------
# Activities
# ----------------------------------------------------------------------------
@router.post("/activities", response_model=ActivityResponse, status_code=201)
def create_activity(
    body: ActivityCreate,
    principal: Principal = Depends(require_permission("crm:write")),
    db: Session = Depends(get_db),
) -> ActivityResponse:
    model_map = {"account": Account, "contact": Contact, "lead": Lead, "opportunity": Opportunity}
    model = model_map[body.entity_type]
    target = db.execute(
        select(model.id).where(model.tenant_id == principal.tenant_id, model.id == body.entity_id)
    ).scalar_one_or_none()
    if target is None:
        raise ProblemError(status=404, title="Not Found", detail=f"Target {body.entity_type} not found in tenant.")

    act = Activity(
        tenant_id=principal.tenant_id,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
        activity_type=body.activity_type,
        summary=body.summary.strip(),
        actor_id=principal.user_id,
    )
    db.add(act)
    db.flush()

    resp = ActivityResponse.model_validate(act)
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="activity.created",
        event_type="activity.created",
        resource_type=body.entity_type,
        resource_id=body.entity_id,
        aggregate_version=1,
        reason=f"Logged {body.activity_type} activity",
        correlation_id=principal.correlation_id,
        after_snapshot=resp.model_dump(mode="json"),
        outbox_payload={"activity_id": act.id, "entity_type": act.entity_type, "entity_id": act.entity_id},
    )
    db.commit()
    return resp


@router.get("/activities", response_model=list[ActivityResponse])
def list_activities(
    entity_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> list[ActivityResponse]:
    stmt = select(Activity).where(Activity.tenant_id == principal.tenant_id)
    if entity_type:
        stmt = stmt.where(Activity.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(Activity.entity_id == entity_id)
    rows = db.execute(stmt.order_by(Activity.created_at.desc()).limit(limit)).scalars().all()
    return [ActivityResponse.model_validate(r) for r in rows]
