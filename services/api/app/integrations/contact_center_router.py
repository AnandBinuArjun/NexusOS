from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Conversation, IntegrationConnection, Message, WebhookReceipt

router = APIRouter(tags=["Contact Centre & Integrations"])

# Local/test fallback ONLY. Production requires per-tenant secrets in environment/Secrets Manager.
DEV_FALLBACK_WEBHOOK_SECRET_PREFIX = "local-dev-only-webhook-secret"
MAX_WEBHOOK_AGE_SECONDS = 300


def resolve_webhook_secret(tenant_id: str, provider: str) -> str:
    """Resolve a per-tenant webhook signing secret. Fails closed outside local/test."""
    env_key = f"WEBHOOK_SECRET_{tenant_id.replace('-', '_').upper()}_{provider.upper()}"
    configured = os.environ.get(env_key, "").strip()
    if configured:
        return configured
    settings = get_settings()
    if settings.environment in {"local", "test"}:
        # Derive a tenant-scoped dev secret so one tenant cannot forge another tenant's webhooks.
        return hashlib.sha256(f"{DEV_FALLBACK_WEBHOOK_SECRET_PREFIX}:{tenant_id}:{provider}".encode("utf-8")).hexdigest()
    raise ProblemError(
        status=503,
        title="Webhook Secret Not Configured",
        detail=f"Per-tenant signing secret is not configured for provider '{provider}'.",
        error_type="https://nexusos.invalid/problems/webhook-secret-missing",
    )


def compute_webhook_signature(secret: str, timestamp: str, raw_body: bytes) -> str:
    msg = f"{timestamp}.".encode("utf-8") + raw_body
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def verify_webhook_signature(secret: str, timestamp: str, raw_body: bytes, signature: str) -> bool:
    try:
        ts_int = int(timestamp)
    except ValueError:
        return False
    if abs(int(time.time()) - ts_int) > MAX_WEBHOOK_AGE_SECONDS:
        return False
    expected = compute_webhook_signature(secret, timestamp, raw_body)
    return hmac.compare_digest(expected, signature.strip().lower())


class InboundWebhookPayload(BaseModel):
    delivery_id: str = Field(..., min_length=3, max_length=200)
    channel: Literal["web_chat", "email", "whatsapp", "voice"]
    external_thread_id: str = Field(..., min_length=1, max_length=200)
    provider_message_id: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1, max_length=5000)
    consent_recorded: bool = False
    customer_verified: bool = False


class WebhookResponse(BaseModel):
    receipt_id: str
    status: str
    conversation_id: str | None = None
    message_id: str | None = None
    simulated_adapter: bool = True


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    channel: str
    external_thread_id: str
    customer_verified: bool
    consent_recorded: bool
    status: str
    assigned_to: str | None
    version: int
    created_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    conversation_id: str
    direction: str
    sender_type: str
    provider_message_id: str
    body: str
    created_at: datetime


class IntegrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    provider: str
    display_name: str
    mode: str
    status: str
    version: int


@router.post("/webhooks/{provider}", response_model=WebhookResponse, status_code=202)
def receive_signed_webhook(
    provider: str,
    payload: InboundWebhookPayload,
    x_webhook_timestamp: str = Header(..., alias="X-Webhook-Timestamp"),
    x_webhook_signature: str = Header(..., alias="X-Webhook-Signature"),
    principal: Principal = Depends(require_permission("contact_center:write")),
    db: Session = Depends(get_db),
) -> WebhookResponse:
    """Ingest a signed inbound omnichannel message with replay and dedupe protection."""
    raw_bytes = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8")
    checksum = hashlib.sha256(raw_bytes).hexdigest()

    signing_secret = resolve_webhook_secret(principal.tenant_id, provider)
    if not verify_webhook_signature(signing_secret, x_webhook_timestamp, raw_bytes, x_webhook_signature):
        db.add(
            WebhookReceipt(
                tenant_id=principal.tenant_id,
                provider=provider,
                delivery_id=f"rej-{payload.delivery_id}-{uuid.uuid4().hex[:8]}",
                payload_checksum=checksum,
                signature_valid=False,
                status="rejected",
            )
        )
        db.commit()
        raise ProblemError(
            status=401,
            title="Invalid Webhook Signature",
            detail="Webhook HMAC signature or timestamp window verification failed.",
            error_type="https://nexusos.invalid/problems/webhook-signature-invalid",
        )

    # Dedupe by (tenant_id, provider, delivery_id).
    existing_receipt = db.execute(
        select(WebhookReceipt).where(
            WebhookReceipt.tenant_id == principal.tenant_id,
            WebhookReceipt.provider == provider,
            WebhookReceipt.delivery_id == payload.delivery_id,
        )
    ).scalar_one_or_none()
    if existing_receipt is not None:
        return WebhookResponse(receipt_id=existing_receipt.id, status="duplicate")

    receipt = WebhookReceipt(
        tenant_id=principal.tenant_id,
        provider=provider,
        delivery_id=payload.delivery_id,
        payload_checksum=checksum,
        signature_valid=True,
        status="accepted",
    )
    db.add(receipt)
    db.flush()

    conv = db.execute(
        select(Conversation).where(
            Conversation.tenant_id == principal.tenant_id,
            Conversation.channel == payload.channel,
            Conversation.external_thread_id == payload.external_thread_id,
        )
    ).scalar_one_or_none()
    if conv is None:
        conv = Conversation(
            tenant_id=principal.tenant_id,
            channel=payload.channel,
            external_thread_id=payload.external_thread_id,
            customer_verified=payload.customer_verified,
            consent_recorded=payload.consent_recorded,
            status="open",
        )
        db.add(conv)
        db.flush()

    existing_msg = db.execute(
        select(Message).where(
            Message.tenant_id == principal.tenant_id,
            Message.provider_message_id == payload.provider_message_id,
        )
    ).scalar_one_or_none()
    if existing_msg is not None:
        receipt.status = "duplicate"
        db.commit()
        return WebhookResponse(
            receipt_id=receipt.id,
            status="duplicate",
            conversation_id=conv.id,
            message_id=existing_msg.id,
        )

    msg = Message(
        tenant_id=principal.tenant_id,
        conversation_id=conv.id,
        direction="inbound",
        sender_type="customer",
        provider_message_id=payload.provider_message_id,
        body=payload.body.strip(),
        channel_metadata={"provider": provider, "simulated": True},
    )
    db.add(msg)
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="webhook.message_ingested",
        event_type="conversation.message_received",
        resource_type="conversation",
        resource_id=conv.id,
        aggregate_version=conv.version,
        reason=f"Signed inbound webhook from {provider} (mock adapter)",
        correlation_id=principal.correlation_id,
        after_snapshot={"channel": payload.channel, "provider": provider, "verified": payload.customer_verified},
        outbox_payload={"conversation_id": conv.id, "message_id": msg.id, "channel": payload.channel},
    )
    db.commit()
    return WebhookResponse(receipt_id=receipt.id, status="accepted", conversation_id=conv.id, message_id=msg.id)


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(
    principal: Principal = Depends(require_permission("contact_center:read")),
    db: Session = Depends(get_db),
) -> list[ConversationResponse]:
    rows = db.execute(
        select(Conversation).where(Conversation.tenant_id == principal.tenant_id).order_by(Conversation.created_at.desc())
    ).scalars().all()
    return [ConversationResponse.model_validate(c) for c in rows]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageResponse])
def list_conversation_messages(
    conversation_id: str,
    principal: Principal = Depends(require_permission("contact_center:read")),
    db: Session = Depends(get_db),
) -> list[MessageResponse]:
    conv = db.execute(
        select(Conversation).where(Conversation.tenant_id == principal.tenant_id, Conversation.id == conversation_id)
    ).scalar_one_or_none()
    if conv is None:
        raise ProblemError(status=404, title="Not Found", detail="Conversation not found.")
    rows = db.execute(
        select(Message)
        .where(Message.tenant_id == principal.tenant_id, Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
    ).scalars().all()
    return [MessageResponse.model_validate(m) for m in rows]


@router.post("/conversations/{conversation_id}/takeover", response_model=ConversationResponse)
def agent_takeover(
    conversation_id: str,
    principal: Principal = Depends(require_permission("contact_center:write")),
    db: Session = Depends(get_db),
) -> ConversationResponse:
    conv = db.execute(
        select(Conversation).where(Conversation.tenant_id == principal.tenant_id, Conversation.id == conversation_id)
    ).scalar_one_or_none()
    if conv is None:
        raise ProblemError(status=404, title="Not Found", detail="Conversation not found.")
    conv.status = "human_takeover"
    conv.assigned_to = principal.user_id
    conv.version += 1
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="conversation.human_takeover",
        event_type="conversation.human_takeover",
        resource_type="conversation",
        resource_id=conv.id,
        aggregate_version=conv.version,
        reason="Human agent took over conversation",
        correlation_id=principal.correlation_id,
        after_snapshot={"status": conv.status, "assigned_to": principal.user_id},
        outbox_payload={"conversation_id": conv.id, "assigned_to": principal.user_id},
    )
    db.commit()
    return ConversationResponse.model_validate(conv)


@router.get("/integrations", response_model=list[IntegrationResponse])
def list_integrations(
    principal: Principal = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[IntegrationResponse]:
    rows = db.execute(
        select(IntegrationConnection)
        .where(IntegrationConnection.tenant_id == principal.tenant_id)
        .order_by(IntegrationConnection.provider.asc())
    ).scalars().all()
    return [IntegrationResponse.model_validate(i) for i in rows]
