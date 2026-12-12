from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Approval, Quote, StepRun, Workflow, WorkflowRun
from app.domains.workflows.dag_validator import WorkflowEdge, WorkflowNode, validate_workflow_dag
from app.policy.tiers import RiskTier, canonical_action_hash

router = APIRouter(tags=["Workflows"])


class WorkflowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    slug: str
    name: str
    description: str
    enabled: bool
    active_version: int
    version: int


class WorkflowToggleRequest(BaseModel):
    enabled: bool
    reason: str = Field(..., min_length=3, max_length=500)


class WorkflowRunRequest(BaseModel):
    version: int = Field(default=1, ge=1)
    input: dict[str, Any] = Field(default_factory=dict)


class StepRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    step_key: str
    attempt: int
    status: str
    output_ref: dict[str, Any] | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class WorkflowRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workflow_id: str
    workflow_version: int
    trigger_type: str
    idempotency_key: str | None
    status: str
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None
    error_message: str | None
    correlation_id: str
    created_at: datetime
    updated_at: datetime
    steps: list[StepRunResponse] = []


def _run_with_steps(db: Session, run: WorkflowRun) -> WorkflowRunResponse:
    steps = db.execute(
        select(StepRun)
        .where(StepRun.tenant_id == run.tenant_id, StepRun.workflow_run_id == run.id)
        .order_by(StepRun.started_at.asc())
    ).scalars().all()
    resp = WorkflowRunResponse.model_validate(run)
    resp.steps = [StepRunResponse.model_validate(s) for s in steps]
    return resp


class DAGValidateRequest(BaseModel):
    nodes: list[dict[str, Any]]
    edges: list[dict[str, str]]


@router.post("/workflows/validate")
def validate_dag_endpoint(
    body: DAGValidateRequest,
    _principal: Principal = Depends(require_permission("workflows:read")),
) -> dict[str, Any]:
    """Validate a workflow DAG before draft publication (cycles, triggers, R2/R3 approval gate)."""
    nodes = [
        WorkflowNode(
            id=str(n["id"]),
            node_type=n["node_type"],
            label=str(n.get("label", "")),
            risk_tier=n.get("risk_tier", "R0"),
        )
        for n in body.nodes
    ]
    edges = [WorkflowEdge(source=str(e["source"]), target=str(e["target"])) for e in body.edges]
    result = validate_workflow_dag(nodes, edges)
    return {
        "valid": result.valid,
        "errors": result.errors,
        "execution_order": result.execution_order,
    }


@router.get("/workflows", response_model=list[WorkflowResponse])
def list_workflows(
    principal: Principal = Depends(require_permission("workflows:read")),
    db: Session = Depends(get_db),
) -> list[WorkflowResponse]:
    rows = db.execute(
        select(Workflow).where(Workflow.tenant_id == principal.tenant_id).order_by(Workflow.slug.asc())
    ).scalars().all()
    return [WorkflowResponse.model_validate(w) for w in rows]


@router.post("/workflows/{workflow_id}/toggle", response_model=WorkflowResponse)
def toggle_workflow(
    workflow_id: str,
    body: WorkflowToggleRequest,
    principal: Principal = Depends(require_permission("workflows:manage")),
    db: Session = Depends(get_db),
) -> WorkflowResponse:
    wf = db.execute(
        select(Workflow).where(Workflow.tenant_id == principal.tenant_id, Workflow.id == workflow_id)
    ).scalar_one_or_none()
    if wf is None:
        raise ProblemError(status=404, title="Not Found", detail="Workflow not found.")
    wf.enabled = body.enabled
    wf.version += 1
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="workflow.enabled" if body.enabled else "workflow.disabled",
        event_type="workflow.toggled",
        resource_type="workflow",
        resource_id=wf.id,
        aggregate_version=wf.version,
        reason=body.reason,
        correlation_id=principal.correlation_id,
        after_snapshot={"slug": wf.slug, "enabled": wf.enabled},
        outbox_payload={"workflow_id": wf.id, "slug": wf.slug, "enabled": wf.enabled},
    )
    db.commit()
    return WorkflowResponse.model_validate(wf)


@router.post("/workflows/{workflow_id}/runs", response_model=WorkflowRunResponse, status_code=201)
def start_workflow_run(
    workflow_id: str,
    body: WorkflowRunRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    principal: Principal = Depends(require_permission("workflows:run")),
    db: Session = Depends(get_db),
) -> WorkflowRunResponse:
    wf = db.execute(
        select(Workflow).where(Workflow.tenant_id == principal.tenant_id, Workflow.id == workflow_id)
    ).scalar_one_or_none()
    if wf is None:
        raise ProblemError(status=404, title="Not Found", detail="Workflow not found.")
    if not wf.enabled:
        raise ProblemError(
            status=409,
            title="Workflow Disabled",
            detail=f"Workflow '{wf.slug}' is disabled via its kill switch.",
            error_type="https://nexusos.invalid/problems/workflow-disabled",
        )

    # Dedupe duplicate trigger using (tenant_id, workflow_id, idempotency_key).
    if idempotency_key:
        existing_run = db.execute(
            select(WorkflowRun).where(
                WorkflowRun.tenant_id == principal.tenant_id,
                WorkflowRun.workflow_id == wf.id,
                WorkflowRun.idempotency_key == idempotency_key,
            )
        ).scalar_one_or_none()
        if existing_run is not None:
            return _run_with_steps(db, existing_run)

    now = datetime.now(timezone.utc)
    run = WorkflowRun(
        tenant_id=principal.tenant_id,
        workflow_id=wf.id,
        workflow_version=body.version,
        trigger_type="manual",
        idempotency_key=idempotency_key,
        status="running",
        input_payload=body.input,
        started_by=principal.user_id,
        correlation_id=principal.correlation_id,
    )
    db.add(run)
    db.flush()

    quote_id = str(body.input.get("quote_id") or "")
    if quote_id:
        quote = db.execute(
            select(Quote).where(Quote.tenant_id == principal.tenant_id, Quote.id == quote_id)
        ).scalar_one_or_none()
        if quote is None:
            run.status = "failed"
            run.error_message = f"Quote {quote_id} not found in tenant."
            db.add(
                StepRun(
                    tenant_id=principal.tenant_id,
                    workflow_run_id=run.id,
                    step_key="validate_quote",
                    attempt=1,
                    status="failed",
                    error_message=run.error_message,
                    finished_at=now,
                )
            )
            db.commit()
            return _run_with_steps(db, run)

        db.add(
            StepRun(
                tenant_id=principal.tenant_id,
                workflow_run_id=run.id,
                step_key="validate_quote",
                attempt=1,
                status="succeeded",
                output_ref={"quote_id": quote.id, "total": str(quote.total), "currency": quote.currency},
                finished_at=now,
            )
        )

        # Ensure quote is submitted and paused at waiting_approval if still draft.
        if quote.status == "draft":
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
                expires_at=now + timedelta(days=7),
            )
            db.add(approval)
            db.flush()
            run.status = "waiting_approval"
            run.output_payload = {"quote_id": quote.id, "approval_id": approval.id, "action_hash": action_hash}
            db.add(
                StepRun(
                    tenant_id=principal.tenant_id,
                    workflow_run_id=run.id,
                    step_key="await_approval",
                    attempt=1,
                    status="waiting_approval",
                    output_ref={"approval_id": approval.id},
                )
            )
        else:
            run.status = "succeeded"
            run.output_payload = {"quote_id": quote.id, "quote_status": quote.status}
    else:
        run.status = "succeeded"
        run.output_payload = {"note": "Dry-run completed (no quote_id supplied)"}
        db.add(
            StepRun(
                tenant_id=principal.tenant_id,
                workflow_run_id=run.id,
                step_key="dry_run",
                attempt=1,
                status="succeeded",
                output_ref={"dry_run": True},
                finished_at=now,
            )
        )

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="workflow.run_started",
        event_type="workflow.run_started",
        resource_type="workflow_run",
        resource_id=run.id,
        aggregate_version=run.version,
        reason=f"Triggered workflow {wf.slug} v{body.version}",
        correlation_id=principal.correlation_id,
        after_snapshot={"workflow": wf.slug, "status": run.status},
        outbox_payload={"workflow_run_id": run.id, "workflow_slug": wf.slug, "status": run.status},
    )
    db.commit()
    return _run_with_steps(db, run)


@router.get("/runs", response_model=list[WorkflowRunResponse])
def list_workflow_runs(
    principal: Principal = Depends(require_permission("workflows:read")),
    db: Session = Depends(get_db),
) -> list[WorkflowRunResponse]:
    rows = db.execute(
        select(WorkflowRun)
        .where(WorkflowRun.tenant_id == principal.tenant_id)
        .order_by(WorkflowRun.created_at.desc())
        .limit(50)
    ).scalars().all()
    return [_run_with_steps(db, r) for r in rows]


@router.get("/runs/{run_id}", response_model=WorkflowRunResponse)
def get_workflow_run(
    run_id: str,
    principal: Principal = Depends(require_permission("workflows:read")),
    db: Session = Depends(get_db),
) -> WorkflowRunResponse:
    run = db.execute(
        select(WorkflowRun).where(WorkflowRun.tenant_id == principal.tenant_id, WorkflowRun.id == run_id)
    ).scalar_one_or_none()
    if run is None:
        raise ProblemError(status=404, title="Not Found", detail="Workflow run not found.")
    return _run_with_steps(db, run)
