from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ProblemError
from app.core.logging import redact_value
from app.db.models import AuditEvent, IdempotencyKey, OutboxEvent


def compute_request_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def check_idempotency(
    db: Session,
    *,
    tenant_id: str,
    actor_id: str,
    route_key: str,
    idempotency_key: str | None,
    request_payload: dict[str, Any],
) -> tuple[int, dict[str, Any]] | None:
    if not idempotency_key:
        return None
    req_hash = compute_request_hash(request_payload)
    existing = db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.tenant_id == tenant_id,
            IdempotencyKey.actor_id == actor_id,
            IdempotencyKey.route_key == route_key,
            IdempotencyKey.idempotency_key == idempotency_key,
        )
    ).scalar_one_or_none()
    if existing is None:
        return None
    if existing.request_hash != req_hash:
        raise ProblemError(
            status=409,
            title="Idempotency Conflict",
            detail="Idempotency-Key was already used with a different request payload.",
            error_type="https://nexusos.invalid/problems/idempotency-conflict",
        )
    return existing.response_status, existing.response_body


def save_idempotency(
    db: Session,
    *,
    tenant_id: str,
    actor_id: str,
    route_key: str,
    idempotency_key: str | None,
    request_payload: dict[str, Any],
    response_status: int,
    response_body: dict[str, Any],
) -> None:
    if not idempotency_key:
        return
    record = IdempotencyKey(
        tenant_id=tenant_id,
        actor_id=actor_id,
        route_key=route_key,
        idempotency_key=idempotency_key,
        request_hash=compute_request_hash(request_payload),
        response_status=response_status,
        response_body=response_body,
    )
    db.add(record)


def record_audit_and_outbox(
    db: Session,
    *,
    tenant_id: str,
    actor_id: str,
    action: str,
    event_type: str,
    resource_type: str,
    resource_id: str,
    aggregate_version: int,
    reason: str,
    correlation_id: str,
    before_snapshot: dict[str, Any] | None = None,
    after_snapshot: dict[str, Any] | None = None,
    outbox_payload: dict[str, Any] | None = None,
) -> tuple[AuditEvent, OutboxEvent]:
    """Write immutable audit event and transactional outbox event inside the active DB transaction."""
    audit = AuditEvent(
        tenant_id=tenant_id,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        reason=reason,
        correlation_id=correlation_id,
        before_snapshot=redact_value(before_snapshot) if before_snapshot is not None else None,
        after_snapshot=redact_value(after_snapshot) if after_snapshot is not None else None,
    )
    outbox = OutboxEvent(
        event_type=event_type,
        schema_version=1,
        tenant_id=tenant_id,
        aggregate_id=resource_id,
        aggregate_version=aggregate_version,
        actor_id=actor_id,
        correlation_id=correlation_id,
        payload=redact_value(outbox_payload or {}),
    )
    db.add(audit)
    db.add(outbox)
    return audit, outbox
