"""Synchronous in-process tests calling FastAPI route handlers & dependencies directly.

Verifies tenant isolation, RBAC, lead deduplication, idempotency, If-Match version
conflicts, opportunity stage history, audit logging, and transactional outbox without
requiring an asyncio socketpair/loop. HTTP-level middleware & serialization are also
covered by test_crm_and_contracts.py and test_tenant_isolation.py in CI.
"""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.audit.router import list_audit_events, list_outbox_events
from app.core.auth import create_local_dev_token, get_current_user, get_principal, require_permission
from app.core.errors import ProblemError
from app.domains.crm.router import (
    create_account,
    create_contact,
    create_lead,
    create_opportunity,
    get_account,
    get_opportunity_history,
    list_accounts,
    update_opportunity,
)
from app.domains.crm.schemas import AccountCreate, ContactCreate, LeadCreate, OpportunityCreate, OpportunityUpdate


def _req(corr_id: str = "test-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal_for(db, subject: str, email: str, tenant_slug: str, corr_id: str = "test-corr-1"):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(corr_id), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(corr_id), x_tenant_id=tenant_slug, user=user, db=db)


def test_sync_tenant_isolation_and_spoof_rejection(test_db_session):
    TestingSession, ids = test_db_session
    with TestingSession() as db:
        # Alice belongs ONLY to acme-demo; spoofing globex-demo must raise 403.
        with pytest.raises(ProblemError) as exc:
            _principal_for(db, "dev|alice-acme", "alice@acme.demo.invalid", "globex-demo")
        assert exc.value.status == 403

        with pytest.raises(ProblemError) as exc2:
            _principal_for(db, "dev|alice-acme", "alice@acme.demo.invalid", ids["globex_id"])
        assert exc2.value.status == 403

        acme = _principal_for(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal_for(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        g_acct = create_account(
            body=AccountCreate(name="Globex Isolated Subsidiary"),
            idempotency_key="g-acct-1",
            principal=globex,
            db=db,
        )
        g_acct_id = g_acct["id"]

        # Acme cannot read, list, or link a contact to Globex's account.
        with pytest.raises(ProblemError) as exc3:
            get_account(account_id=g_acct_id, principal=acme, db=db)
        assert exc3.value.status == 404

        acme_list = list_accounts(status=None, q=None, limit=50, cursor=None, principal=acme, db=db)
        assert all(item["id"] != g_acct_id for item in acme_list.items)

        with pytest.raises(ProblemError) as exc4:
            create_contact(
                body=ContactCreate(account_id=g_acct_id, email="bad@cross.example.com", full_name="Evil"),
                idempotency_key=None,
                principal=acme,
                db=db,
            )
        assert exc4.value.status == 404


def test_sync_rbac_and_multi_tenant_scoped_roles(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        sales = _principal_for(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        auditor = _principal_for(db, "dev|carol-acme-audit", "carol@acme.demo.invalid", "acme-demo")
        eva_acme = _principal_for(db, "dev|eva-multi-admin", "eva@multi.demo.invalid", "acme-demo")
        eva_globex = _principal_for(db, "dev|eva-multi-admin", "eva@multi.demo.invalid", "globex-demo")

        # Salesperson denied audit:read
        with pytest.raises(ProblemError) as exc:
            require_permission("audit:read")(sales)
        assert exc.value.status == 403

        # Auditor denied crm:write, allowed audit:read
        with pytest.raises(ProblemError) as exc2:
            require_permission("crm:write")(auditor)
        assert exc2.value.status == 403
        assert require_permission("audit:read")(auditor).role_code == "auditor"

        # Eva has write in acme-demo, read-only in globex-demo
        assert require_permission("crm:write")(eva_acme).tenant_slug == "acme-demo"
        with pytest.raises(ProblemError) as exc3:
            require_permission("crm:write")(eva_globex)
        assert exc3.value.status == 403


def test_sync_lead_dedupe_and_idempotency_conflict(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        sales = _principal_for(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        body = LeadCreate(
            source="web_form",
            contact_email="Sync.Lead@Example.Com",
            contact_name="Jordan Blake",
            company_name="Blake Co",
            intent="ERP pilot",
        )
        r1 = create_lead(body=body, idempotency_key="sync-k1", principal=sales, db=db)
        lead_id = r1["id"]
        assert r1["deduplicated"] is False

        # Replay exact key returns JSONResponse with same id
        r2 = create_lead(body=body, idempotency_key="sync-k1", principal=sales, db=db)
        assert r2.status_code == 201
        assert f'"{lead_id}"' in r2.body.decode("utf-8")

        # Same key, different payload -> 409 Conflict
        with pytest.raises(ProblemError) as exc:
            create_lead(
                body=LeadCreate(
                    source="web_form",
                    contact_email="Sync.Lead@Example.Com",
                    contact_name="Different Name",
                    company_name="Blake Co",
                    intent="ERP pilot",
                ),
                idempotency_key="sync-k1",
                principal=sales,
                db=db,
            )
        assert exc.value.status == 409

        # Different key, same email -> deduplicated 200
        r3 = create_lead(body=body, idempotency_key="sync-k2", principal=sales, db=db)
        assert r3.status_code == 200
        assert '"deduplicated":true' in r3.body.decode("utf-8").replace(" ", "")


def test_sync_opportunity_if_match_history_audit_and_outbox(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal_for(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo", corr_id="corr-opp-1")
        opp = create_opportunity(
            body=OpportunityCreate(
                title="UK Site Rollout",
                stage="qualification",
                amount=Decimal("25000.5000"),
                currency="GBP",
                reason="Qualified enquiry",
            ),
            idempotency_key="opp-sync-1",
            principal=admin,
            db=db,
        )
        assert opp["version"] == 1
        assert opp["amount"] == "25000.5000"

        # Stale If-Match -> 409
        with pytest.raises(ProblemError) as exc:
            update_opportunity(
                opportunity_id=opp["id"],
                body=OpportunityUpdate(stage="proposal"),
                if_match='"99"',
                principal=admin,
                db=db,
            )
        assert exc.value.status == 409

        # Matching If-Match advances stage + history + audit + outbox
        updated = update_opportunity(
            opportunity_id=opp["id"],
            body=OpportunityUpdate(stage="proposal", reason="Sent draft proposal"),
            if_match='"1"',
            principal=admin,
            db=db,
        )
        assert updated.version == 2
        assert updated.stage == "proposal"

        history = get_opportunity_history(opportunity_id=opp["id"], principal=admin, db=db)
        assert len(history) == 2
        assert {h.to_stage for h in history} == {"qualification", "proposal"}

        audits = list_audit_events(resource_type="opportunity", action=None, limit=50, principal=admin, db=db)
        assert {"opportunity.created", "opportunity.stage_changed"}.issubset({a.action for a in audits})

        outbox = list_outbox_events(limit=50, principal=admin, db=db)
        assert {"opportunity.created", "opportunity.stage_changed"}.issubset({o.event_type for o in outbox})
