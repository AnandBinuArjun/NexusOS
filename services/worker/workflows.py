"""Temporal-compatible durable workflow contract for Phase 2 (enquiry-to-invoice).

Uses deterministic step keys, bounded transient retries, and idempotency keys so
worker crashes or duplicate triggers never create duplicate orders or draft invoices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RetryPolicySpec:
    max_attempts: int = 3
    initial_interval_seconds: int = 2
    backoff_coefficient: float = 2.0
    non_retryable_errors: tuple[str, ...] = (
        "VersionConflict",
        "ApprovalHashMismatch",
        "SegregationOfDutiesViolation",
        "WorkflowDisabled",
    )


@dataclass(frozen=True)
class WorkflowStepSpec:
    step_key: str
    risk_tier: str
    idempotent: bool = True
    retry_policy: RetryPolicySpec = field(default_factory=RetryPolicySpec)


ENQUIRY_TO_INVOICE_V1: tuple[WorkflowStepSpec, ...] = (
    WorkflowStepSpec(step_key="validate_quote", risk_tier="R0", idempotent=True),
    WorkflowStepSpec(step_key="await_approval", risk_tier="R2", idempotent=True),
    WorkflowStepSpec(step_key="accept_order_and_draft_invoice", risk_tier="R1", idempotent=True),
)


def describe_recipe() -> dict[str, Any]:
    return {
        "slug": "enquiry-to-invoice",
        "version": 1,
        "task_queue": "nexusos-workflows",
        "steps": [
            {
                "step_key": s.step_key,
                "risk_tier": s.risk_tier,
                "idempotent": s.idempotent,
                "max_attempts": s.retry_policy.max_attempts,
            }
            for s in ENQUIRY_TO_INVOICE_V1
        ],
    }
