from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import DataSubjectRequest, MarketingConsent

router = APIRouter(tags=["Compliance & Marketing"])


class ConsentUpsertRequest(BaseModel):
    email: EmailStr
    channel: Literal["email", "whatsapp", "sms", "voice"]
    opted_in: bool
    suppressed: bool = False
    lawful_basis: str = Field(default="consent", max_length=64)


class ConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    channel: str
    opted_in: bool
    suppressed: bool
    lawful_basis: str


class DSRCreateRequest(BaseModel):
    subject_email: EmailStr
    request_type: Literal["export", "delete", "rectify"]
    regime: Literal["UK_GDPR", "EU_GDPR", "INDIA_DPDP"] = "UK_GDPR"
    legal_hold: bool = False


class DSRReviewRequest(BaseModel):
    decision: Literal["completed", "rejected"]
    notes: str = Field(..., min_length=3, max_length=1000)


class DSRResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject_email: str
    request_type: str
    regime: str
    legal_hold: bool
    status: str
    reviewer_notes: str | None
    created_at: datetime


@router.get("/marketing/consents", response_model=list[ConsentResponse])
def list_consents(
    principal: Principal = Depends(require_permission("compliance:write")),
    db: Session = Depends(get_db),
) -> list[ConsentResponse]:
    rows = db.execute(
        select(MarketingConsent)
        .where(MarketingConsent.tenant_id == principal.tenant_id)
        .order_by(MarketingConsent.email.asc())
    ).scalars().all()
    return [ConsentResponse.model_validate(c) for c in rows]


@router.post("/marketing/consents", response_model=ConsentResponse)
def upsert_consent(
    body: ConsentUpsertRequest,
    principal: Principal = Depends(require_permission("compliance:write")),
    db: Session = Depends(get_db),
) -> ConsentResponse:
    email_norm = str(body.email).strip().lower()
    row = db.execute(
        select(MarketingConsent).where(
            MarketingConsent.tenant_id == principal.tenant_id,
            MarketingConsent.email == email_norm,
            MarketingConsent.channel == body.channel,
        )
    ).scalar_one_or_none()
    if row is None:
        row = MarketingConsent(
            tenant_id=principal.tenant_id,
            email=email_norm,
            channel=body.channel,
            opted_in=body.opted_in,
            suppressed=body.suppressed,
            lawful_basis=body.lawful_basis,
        )
        db.add(row)
    else:
        row.opted_in = body.opted_in
        row.suppressed = body.suppressed
        row.lawful_basis = body.lawful_basis
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="marketing.consent_updated",
        event_type="marketing.consent_updated",
        resource_type="marketing_consent",
        resource_id=row.id,
        aggregate_version=1,
        reason=f"Consent updated ({body.channel})",
        correlation_id=principal.correlation_id,
        after_snapshot={"channel": body.channel, "opted_in": body.opted_in, "suppressed": body.suppressed},
        outbox_payload={"consent_id": row.id, "channel": body.channel, "suppressed": body.suppressed},
    )
    db.commit()
    return ConsentResponse.model_validate(row)


@router.get("/marketing/suppression-check")
def check_suppression(
    email: EmailStr = Query(...),
    channel: str = Query(...),
    principal: Principal = Depends(require_permission("crm:read")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    email_norm = str(email).strip().lower()
    row = db.execute(
        select(MarketingConsent).where(
            MarketingConsent.tenant_id == principal.tenant_id,
            MarketingConsent.email == email_norm,
            MarketingConsent.channel == channel,
        )
    ).scalar_one_or_none()
    if row is None:
        return {"email": email_norm, "channel": channel, "allowed_to_contact": False, "reason": "no_consent_record"}
    allowed = row.opted_in and not row.suppressed
    return {
        "email": email_norm,
        "channel": channel,
        "allowed_to_contact": allowed,
        "suppressed": row.suppressed,
        "lawful_basis": row.lawful_basis,
    }


@router.get("/compliance/dsr", response_model=list[DSRResponse])
def list_dsrs(
    principal: Principal = Depends(require_permission("compliance:write")),
    db: Session = Depends(get_db),
) -> list[DSRResponse]:
    rows = db.execute(
        select(DataSubjectRequest)
        .where(DataSubjectRequest.tenant_id == principal.tenant_id)
        .order_by(DataSubjectRequest.created_at.desc())
    ).scalars().all()
    return [DSRResponse.model_validate(d) for d in rows]


@router.post("/compliance/dsr", response_model=DSRResponse, status_code=201)
def create_dsr(
    body: DSRCreateRequest,
    principal: Principal = Depends(require_permission("compliance:write")),
    db: Session = Depends(get_db),
) -> DSRResponse:
    dsr = DataSubjectRequest(
        tenant_id=principal.tenant_id,
        subject_email=str(body.subject_email).strip().lower(),
        request_type=body.request_type,
        regime=body.regime,
        legal_hold=body.legal_hold,
        status="received",
        created_by=principal.user_id,
    )
    db.add(dsr)
    db.flush()
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="compliance.dsr_created",
        event_type="compliance.dsr_created",
        resource_type="dsr",
        resource_id=dsr.id,
        aggregate_version=dsr.version,
        reason=f"Created {body.regime} {body.request_type} request",
        correlation_id=principal.correlation_id,
        after_snapshot={"regime": body.regime, "request_type": body.request_type, "legal_hold": body.legal_hold},
        outbox_payload={"dsr_id": dsr.id, "regime": body.regime, "request_type": body.request_type},
    )
    db.commit()
    return DSRResponse.model_validate(dsr)


@router.post("/compliance/dsr/{dsr_id}/review", response_model=DSRResponse)
def review_dsr(
    dsr_id: str,
    body: DSRReviewRequest,
    principal: Principal = Depends(require_permission("compliance:write")),
    db: Session = Depends(get_db),
) -> DSRResponse:
    dsr = db.execute(
        select(DataSubjectRequest).where(
            DataSubjectRequest.tenant_id == principal.tenant_id,
            DataSubjectRequest.id == dsr_id,
        )
    ).scalar_one_or_none()
    if dsr is None:
        raise ProblemError(status=404, title="Not Found", detail="Data subject request not found.")

    if dsr.request_type == "delete" and dsr.legal_hold and body.decision == "completed":
        dsr.status = "blocked_legal_hold"
        dsr.reviewer_notes = body.notes.strip()
        dsr.version += 1
        db.commit()
        raise ProblemError(
            status=409,
            title="Blocked by Legal Hold",
            detail="Cannot complete deletion DSR while record is under an active legal hold.",
        )

    dsr.status = body.decision
    dsr.reviewer_notes = body.notes.strip()
    dsr.version += 1
    db.commit()
    return DSRResponse.model_validate(dsr)
