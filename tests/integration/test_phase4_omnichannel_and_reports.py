"""Phase 4 Gate: Signed Webhooks, Omnichannel Dedupe, Replay Rejection, Takeover & Reports."""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from app.core.auth import create_local_dev_token, get_current_user, get_principal
from app.core.errors import ProblemError
from app.domains.reports.router import get_observability_metrics, get_reports_overview
from app.integrations.contact_center_router import (
    InboundWebhookPayload,
    agent_takeover,
    compute_webhook_signature,
    list_conversation_messages,
    receive_signed_webhook,
    resolve_webhook_secret,
)


def _req(corr_id: str = "p4-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal(db, subject: str, email: str, tenant_slug: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=user, db=db)


def test_signed_webhook_dedupe_replay_and_takeover(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        sales = _principal(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        payload = InboundWebhookPayload(
            delivery_id="deliv-001",
            channel="whatsapp",
            external_thread_id="wa-thread-42",
            provider_message_id="wamid-1001",
            body="Hello, I need an update on my quote.",
            consent_recorded=True,
            customer_verified=False,
        )
        raw = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode("utf-8")
        ts_now = str(int(time.time()))
        acme_secret = resolve_webhook_secret(sales.tenant_id, "whatsapp_mock")
        sig = compute_webhook_signature(acme_secret, ts_now, raw)

        # Invalid signature rejected (401)
        with pytest.raises(ProblemError) as bad_sig:
            receive_signed_webhook(
                provider="whatsapp_mock",
                payload=payload,
                x_webhook_timestamp=ts_now,
                x_webhook_signature="deadbeef",
                principal=sales,
                db=db,
            )
        assert bad_sig.value.status == 401

        # Expired timestamp rejected (401)
        old_ts = str(int(time.time()) - 999)
        old_sig = compute_webhook_signature(acme_secret, old_ts, raw)
        with pytest.raises(ProblemError) as exp_err:
            receive_signed_webhook(
                provider="whatsapp_mock",
                payload=payload,
                x_webhook_timestamp=old_ts,
                x_webhook_signature=old_sig,
                principal=sales,
                db=db,
            )
        assert exp_err.value.status == 401

        # Valid signed webhook accepted
        r1 = receive_signed_webhook(
            provider="whatsapp_mock",
            payload=payload,
            x_webhook_timestamp=ts_now,
            x_webhook_signature=sig,
            principal=sales,
            db=db,
        )
        assert r1.status == "accepted"
        assert r1.simulated_adapter is True
        assert r1.conversation_id is not None

        # Replay exact delivery_id -> duplicate (no duplicate message)
        r_dup = receive_signed_webhook(
            provider="whatsapp_mock",
            payload=payload,
            x_webhook_timestamp=ts_now,
            x_webhook_signature=sig,
            principal=sales,
            db=db,
        )
        assert r_dup.status == "duplicate"

        msgs = list_conversation_messages(conversation_id=r1.conversation_id, principal=sales, db=db)
        assert len(msgs) == 1

        # Cross-tenant cannot view conversation messages
        with pytest.raises(ProblemError) as xconv:
            list_conversation_messages(conversation_id=r1.conversation_id, principal=globex, db=db)
        assert xconv.value.status == 404

        # Human takeover succeeds
        taken = agent_takeover(conversation_id=r1.conversation_id, principal=sales, db=db)
        assert taken.status == "human_takeover"
        assert taken.assigned_to == sales.user_id

        # Reports & Observability reflect real DB counts
        overview = get_reports_overview(principal=admin, db=db)
        assert overview.data_freshness == "live"
        assert overview.open_tickets_count >= 1

        obs = get_observability_metrics(principal=admin, db=db)
        assert obs.webhook_receipts_by_status.get("accepted", 0) == 1
        assert obs.webhook_receipts_by_status.get("rejected", 0) >= 1
