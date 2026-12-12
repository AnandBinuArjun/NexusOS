from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import JournalEntry, JournalLine

router = APIRouter(tags=["Finance Ledger"])


class JournalLineInput(BaseModel):
    account_code: str = Field(..., min_length=2, max_length=64)
    currency: str = Field(default="GBP", min_length=3, max_length=3)
    debit: Decimal = Field(default=Decimal("0.0000"), ge=0)
    credit: Decimal = Field(default=Decimal("0.0000"), ge=0)
    memo: str = Field(default="", max_length=255)


class JournalEntryCreate(BaseModel):
    description: str = Field(..., min_length=3, max_length=1000)
    lines: list[JournalLineInput] = Field(..., min_length=2)


class JournalLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    account_code: str
    currency: str
    debit: Decimal
    credit: Decimal
    memo: str


class JournalEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    entry_number: str
    description: str
    status: str
    reversed_from_id: str | None
    posted_at: datetime | None
    lines: list[JournalLineResponse] = []


def _check_balanced_per_currency(lines: list[JournalLineInput]) -> None:
    totals: dict[str, tuple[Decimal, Decimal]] = {}
    for line in lines:
        if (line.debit > 0 and line.credit > 0) or (line.debit == 0 and line.credit == 0):
            raise ProblemError(
                status=422,
                title="Invalid Journal Line",
                detail="Each journal line must have strictly either debit > 0 or credit > 0.",
            )
        cur = line.currency.upper()
        d_sum, c_sum = totals.get(cur, (Decimal("0"), Decimal("0")))
        totals[cur] = (d_sum + line.debit, c_sum + line.credit)

    for cur, (d_sum, c_sum) in totals.items():
        if d_sum != c_sum:
            raise ProblemError(
                status=422,
                title="Unbalanced Journal Entry",
                detail=f"Journal is unbalanced for {cur}: debit={d_sum} != credit={c_sum}.",
                error_type="https://nexusos.invalid/problems/unbalanced-journal",
            )


def _entry_response(db: Session, entry: JournalEntry) -> JournalEntryResponse:
    lines = db.execute(
        select(JournalLine).where(JournalLine.tenant_id == entry.tenant_id, JournalLine.entry_id == entry.id)
    ).scalars().all()
    resp = JournalEntryResponse.model_validate(entry)
    resp.lines = [JournalLineResponse.model_validate(line) for line in lines]
    return resp


@router.post("/journals", response_model=JournalEntryResponse, status_code=201)
def post_journal_entry(
    body: JournalEntryCreate,
    principal: Principal = Depends(require_permission("finance:post")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    _check_balanced_per_currency(body.lines)

    entry = JournalEntry(
        tenant_id=principal.tenant_id,
        entry_number=f"JRN-{uuid.uuid4().hex[:8].upper()}",
        description=body.description.strip(),
        status="posted",
        posted_at=datetime.now(timezone.utc),
        created_by=principal.user_id,
    )
    db.add(entry)
    db.flush()

    for line in body.lines:
        db.add(
            JournalLine(
                tenant_id=principal.tenant_id,
                entry_id=entry.id,
                account_code=line.account_code.strip(),
                currency=line.currency.upper(),
                debit=line.debit,
                credit=line.credit,
                memo=line.memo.strip(),
            )
        )
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="journal.posted",
        event_type="journal.posted",
        resource_type="journal_entry",
        resource_id=entry.id,
        aggregate_version=entry.version,
        reason=entry.description,
        correlation_id=principal.correlation_id,
        after_snapshot={"entry_number": entry.entry_number, "status": "posted"},
        outbox_payload={"entry_id": entry.id, "entry_number": entry.entry_number},
    )
    db.commit()
    return _entry_response(db, entry)


@router.post("/journals/{entry_id}/reverse", response_model=JournalEntryResponse, status_code=201)
def reverse_journal_entry(
    entry_id: str,
    principal: Principal = Depends(require_permission("finance:post")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    """Immutable reversal: never delete posted entries; create offsetting swapped debit/credit entry."""
    orig = db.execute(
        select(JournalEntry).where(JournalEntry.tenant_id == principal.tenant_id, JournalEntry.id == entry_id)
    ).scalar_one_or_none()
    if orig is None:
        raise ProblemError(status=404, title="Not Found", detail="Journal entry not found.")
    if orig.status != "posted":
        raise ProblemError(status=409, title="Invalid State", detail="Only posted entries can be reversed.")

    orig_lines = db.execute(
        select(JournalLine).where(JournalLine.tenant_id == principal.tenant_id, JournalLine.entry_id == orig.id)
    ).scalars().all()

    rev = JournalEntry(
        tenant_id=principal.tenant_id,
        entry_number=f"REV-{uuid.uuid4().hex[:8].upper()}",
        description=f"Reversal of {orig.entry_number}",
        status="posted",
        reversed_from_id=orig.id,
        posted_at=datetime.now(timezone.utc),
        created_by=principal.user_id,
    )
    db.add(rev)
    db.flush()

    for line in orig_lines:
        db.add(
            JournalLine(
                tenant_id=principal.tenant_id,
                entry_id=rev.id,
                account_code=line.account_code,
                currency=line.currency,
                debit=line.credit,
                credit=line.debit,
                memo=f"Reversal: {line.memo}",
            )
        )
    orig.status = "reversed"
    orig.version += 1

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="journal.reversed",
        event_type="journal.reversed",
        resource_type="journal_entry",
        resource_id=rev.id,
        aggregate_version=1,
        reason=f"Reversed original entry {orig.entry_number}",
        correlation_id=principal.correlation_id,
        after_snapshot={"reversed_from_id": orig.id, "reversal_entry": rev.entry_number},
        outbox_payload={"original_entry_id": orig.id, "reversal_entry_id": rev.id},
    )
    db.commit()
    return _entry_response(db, rev)


@router.get("/journals/{entry_id}", response_model=JournalEntryResponse)
def get_journal_entry(
    entry_id: str,
    principal: Principal = Depends(require_permission("finance:read")),
    db: Session = Depends(get_db),
) -> JournalEntryResponse:
    entry = db.execute(
        select(JournalEntry).where(JournalEntry.tenant_id == principal.tenant_id, JournalEntry.id == entry_id)
    ).scalar_one_or_none()
    if entry is None:
        raise ProblemError(status=404, title="Not Found", detail="Journal entry not found.")
    return _entry_response(db, entry)
