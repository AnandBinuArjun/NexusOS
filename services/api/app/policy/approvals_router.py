from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Approval, Quote, StepRun, WorkflowRun

router = APIRouter(tags=["Approvals"])


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    resource_type: str
    resource_id: str
    resource_version: int
    risk_tier: str
    action_type: str
    action_hash: str
    requested_by: str
    approver_id: str | None
    status: str
    decision_reason: str | None
    expires_at: datetime
    decided_at: datetime | None
    created_at: datetime


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reason: str = Field(..., min_length=3, max_length=1000)
    action_hash: str = Field(..., min_length=64, max_length=64)


@router.get("/approvals", response_model=list[ApprovalResponse])
def list_approvals(
    status: str | None = Query(default=None),
    principal: Principal = Depends(require_permission("approvals:read")),
    db: Session = Depends(get_db),
) -> list[ApprovalResponse]:
    stmt = select(Approval).where(Approval.tenant_id == principal.tenant_id)
    if status:
        stmt = stmt.where(Approval.status == status)
    rows = db.execute(stmt.order_by(Approval.created_at.desc()).limit(100)).scalars().all()
    return [ApprovalResponse.model_validate(r) for r in rows]


@router.post("/approvals/{approval_id}/decisions", response_model=ApprovalResponse)
def decide_approval(
    approval_id: str,
    body: ApprovalDecisionRequest,
    principal: Principal = Depends(require_permission("approvals:decide")),
    db: Session = Depends(get_db),
) -> ApprovalResponse:
    approval = db.execute(
        select(Approval).where(Approval.tenant_id == principal.tenant_id, Approval.id == approval_id)
    ).scalar_one_or_none()
    if approval is None:
        raise ProblemError(status=404, title="Not Found", detail="Approval record not found.")

    if approval.status != "pending":
        raise ProblemError(
            status=409,
            title="Already Decided",
            detail=f"Approval is already in status '{approval.status}'.",
        )

    # Segregation of duties: requester cannot self-approve R2/R3 actions.
    if approval.risk_tier in {"R2", "R3"} and approval.requested_by == principal.user_id:
        raise ProblemError(
            status=403,
            title="Segregation of Duties Violation",
            detail="Approver cannot self-approve restricted R2/R3 actions.",
            error_type="https://nexusos.invalid/problems/self-approval-denied",
        )

    # Expiry check.
    now = datetime.now(timezone.utc)
    expires = approval.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if now > expires:
        approval.status = "expired"
        approval.version += 1
        db.commit()
        raise ProblemError(status=409, title="Approval Expired", detail="Approval request has expired.")

    # Canonical action_hash verification.
    if body.action_hash != approval.action_hash:
        approval.status = "invalidated"
        approval.decision_reason = "Action hash mismatch detected on decision attempt"
        approval.version += 1
        record_audit_and_outbox(
            db,
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="approval.invalidated",
            event_type="approval.decided",
            resource_type="approval",
            resource_id=approval.id,
            aggregate_version=approval.version,
            reason="Canonical action_hash mismatch",
            correlation_id=principal.correlation_id,
            after_snapshot={"status": "invalidated"},
            outbox_payload={"approval_id": approval.id, "status": "invalidated"},
        )
        db.commit()
        raise ProblemError(
            status=409,
            title="Action Hash Mismatch",
            detail="Approval invalidated because provided action_hash does not match the bound action.",
            error_type="https://nexusos.invalid/problems/approval-hash-mismatch",
        )

    # Resource version integrity check for quotes.
    quote: Quote | None = None
    if approval.resource_type == "quote":
        quote = db.execute(
            select(Quote).where(Quote.tenant_id == principal.tenant_id, Quote.id == approval.resource_id)
        ).scalar_one_or_none()
        if quote is None or quote.version != approval.resource_version:
            approval.status = "invalidated"
            approval.decision_reason = "Underlying quote version changed after approval request"
            approval.version += 1
            db.commit()
            raise ProblemError(
                status=409,
                title="Resource Version Changed",
                detail="Approval invalidated because the quote was modified after submission.",
            )

    approval.status = body.decision
    approval.approver_id = principal.user_id
    approval.decision_reason = body.reason.strip()
    approval.decided_at = now
    approval.version += 1

    if quote is not None:
        quote.status = "approved" if body.decision == "approved" else "rejected"
        quote.version += 1

    # Resume any durable workflow run waiting on this approval.
    waiting_runs = db.execute(
        select(WorkflowRun).where(
            WorkflowRun.tenant_id == principal.tenant_id,
            WorkflowRun.status == "waiting_approval",
        )
    ).scalars().all()
    for run in waiting_runs:
        if (run.output_payload or {}).get("approval_id") == approval.id:
            if body.decision == "approved":
                run.status = "succeeded"
                run.output_payload = {
                    **(run.output_payload or {}),
                    "approval_decision": "approved",
                    "approved_by": principal.user_id,
                }
                db.add(
                    StepRun(
                        tenant_id=principal.tenant_id,
                        workflow_run_id=run.id,
                        step_key="await_approval",
                        attempt=1,
                        status="succeeded",
                        output_ref={"approval_id": approval.id, "decision": "approved"},
                        finished_at=now,
                    )
                )
            else:
                run.status = "failed"
                run.error_message = f"Approval rejected: {body.reason.strip()}"
                db.add(
                    StepRun(
                        tenant_id=principal.tenant_id,
                        workflow_run_id=run.id,
                        step_key="await_approval",
                        attempt=1,
                        status="failed",
                        error_message=run.error_message,
                        finished_at=now,
                    )
                )
            run.version += 1

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action=f"approval.{body.decision}",
        event_type="approval.decided",
        resource_type="approval",
        resource_id=approval.id,
        aggregate_version=approval.version,
        reason=body.reason.strip(),
        correlation_id=principal.correlation_id,
        after_snapshot={
            "decision": body.decision,
            "resource_type": approval.resource_type,
            "resource_id": approval.resource_id,
            "action_hash": approval.action_hash,
        },
        outbox_payload={
            "approval_id": approval.id,
            "decision": body.decision,
            "resource_type": approval.resource_type,
            "resource_id": approval.resource_id,
        },
    )
    db.commit()
    return ApprovalResponse.model_validate(approval)
