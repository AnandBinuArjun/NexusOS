"""Phase 2 Gate: Enquiry-to-Draft-Invoice with Approvals, Retry, Dedupe & Isolation."""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.audit.router import list_outbox_events
from app.core.auth import create_local_dev_token, get_current_user, get_principal
from app.core.errors import ProblemError
from app.domains.crm.router import create_lead, create_opportunity
from app.domains.crm.schemas import LeadCreate, OpportunityCreate
from app.domains.finance.router import InvoiceCreate, create_draft_invoice, get_invoice
from app.domains.sales.router import (
    QuoteAcceptRequest,
    QuoteCreate,
    QuoteLineInput,
    QuoteSubmitRequest,
    accept_quote,
    create_quote,
    get_quote,
    submit_quote,
)
from app.domains.workflows.router import (
    WorkflowRunRequest,
    WorkflowToggleRequest,
    get_workflow_run,
    list_workflows,
    start_workflow_run,
    toggle_workflow,
)
from app.policy.approvals_router import ApprovalDecisionRequest, decide_approval


def _req(corr_id: str = "p2-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal(db, subject: str, email: str, tenant_slug: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=user, db=db)


def test_full_enquiry_to_draft_invoice_with_sod_retry_and_dedupe(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        sales = _principal(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        finance = _principal(db, "dev|frank-acme-finance", "frank@acme.demo.invalid", "acme-demo")
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        # 1. Lead -> Opportunity
        lead = create_lead(
            body=LeadCreate(
                source="web_form",
                contact_email="buyer@northstar.example.com",
                contact_name="Chris Shaw",
                company_name="Northstar",
                intent="Need 5 ERP seats",
            ),
            idempotency_key="p2-lead-1",
            principal=sales,
            db=db,
        )
        assert lead["id"]

        opp = create_opportunity(
            body=OpportunityCreate(
                title="Northstar ERP Deal",
                stage="proposal",
                amount=Decimal("600.0000"),
                currency="GBP",
            ),
            idempotency_key="p2-opp-1",
            principal=sales,
            db=db,
        )

        # 2. Multi-line Quote (server-calculated Decimal subtotal=600, tax=120, total=720)
        quote = create_quote(
            body=QuoteCreate(
                opportunity_id=opp["id"],
                currency="GBP",
                lines=[
                    QuoteLineInput(
                        sku="SEAT-PRO",
                        description="Pro Seat",
                        quantity=Decimal("5"),
                        unit_price=Decimal("100.00"),
                        tax_rate=Decimal("0.20"),
                    ),
                    QuoteLineInput(
                        sku="ONBOARD",
                        description="Onboarding",
                        quantity=Decimal("1"),
                        unit_price=Decimal("100.00"),
                        tax_rate=Decimal("0.20"),
                    ),
                ],
            ),
            idempotency_key="p2-quote-1",
            principal=sales,
            db=db,
        )
        assert Decimal(quote["subtotal"]) == Decimal("600.0000")
        assert Decimal(quote["tax_total"]) == Decimal("120.0000")
        assert Decimal(quote["total"]) == Decimal("720.0000")

        # Cross-tenant cannot view quote
        with pytest.raises(ProblemError) as xc:
            get_quote(quote_id=quote["id"], principal=globex, db=db)
        assert xc.value.status == 404

        # 3. Cannot accept an unapproved draft quote
        with pytest.raises(ProblemError) as unapproved:
            accept_quote(
                quote_id=quote["id"],
                body=QuoteAcceptRequest(version=quote["version"], acceptance_evidence="PO-001"),
                idempotency_key="p2-acc-fail",
                principal=sales,
                db=db,
            )
        assert unapproved.value.status == 409

        # 4. Submit quote -> creates bound R2 approval
        sub = submit_quote(
            quote_id=quote["id"],
            body=QuoteSubmitRequest(version=quote["version"]),
            principal=sales,
            db=db,
        )
        assert sub.status == "pending_approval"
        assert sub.risk_tier == "R2"

        # 5. Segregation of duties: requester (even if admin) cannot self-approve R2
        # Give test check using admin who owns a separate submitted quote
        q_admin = create_quote(
            body=QuoteCreate(
                currency="GBP",
                lines=[QuoteLineInput(sku="X", description="Self", quantity=Decimal("1"), unit_price=Decimal("10"))],
            ),
            idempotency_key="p2-q-self",
            principal=admin,
            db=db,
        )
        sub_self = submit_quote(
            quote_id=q_admin["id"],
            body=QuoteSubmitRequest(version=q_admin["version"]),
            principal=admin,
            db=db,
        )
        with pytest.raises(ProblemError) as sod:
            decide_approval(
                approval_id=sub_self.approval_id,
                body=ApprovalDecisionRequest(
                    decision="approved",
                    reason="Trying self approval",
                    action_hash=sub_self.action_hash,
                ),
                principal=admin,
                db=db,
            )
        assert sod.value.status == 403

        # 6. Tampered action_hash invalidates approval (409)
        with pytest.raises(ProblemError) as mismatch:
            decide_approval(
                approval_id=sub_self.approval_id,
                body=ApprovalDecisionRequest(
                    decision="approved",
                    reason="Tampered hash",
                    action_hash="0" * 64,
                ),
                principal=finance,
                db=db,
            )
        assert mismatch.value.status == 409

        # 7. Valid Finance Controller approval on Bob's quote
        decided = decide_approval(
            approval_id=sub.approval_id,
            body=ApprovalDecisionRequest(
                decision="approved",
                reason="Commercial terms verified",
                action_hash=sub.action_hash,
            ),
            principal=finance,
            db=db,
        )
        assert decided.status == "approved"

        # 8. Accept approved quote -> Order (retry/duplicate creates NO duplicate order)
        refreshed_q = get_quote(quote_id=quote["id"], principal=sales, db=db)
        order1 = accept_quote(
            quote_id=quote["id"],
            body=QuoteAcceptRequest(version=refreshed_q["version"], acceptance_evidence="PO-NS-2026-01"),
            idempotency_key="p2-acc-1",
            principal=sales,
            db=db,
        )
        order_retry = accept_quote(
            quote_id=quote["id"],
            body=QuoteAcceptRequest(version=refreshed_q["version"], acceptance_evidence="PO-NS-2026-01"),
            idempotency_key="p2-acc-2",
            principal=sales,
            db=db,
        )
        assert order_retry.status_code == 200
        assert json.loads(order_retry.body.decode("utf-8"))["id"] == order1["id"]

        # 9. Draft Invoice from accepted order (retry/duplicate creates NO duplicate invoice)
        inv1 = create_draft_invoice(
            body=InvoiceCreate(order_id=order1["id"]),
            idempotency_key="p2-inv-1",
            principal=finance,
            db=db,
        )
        assert inv1["status"] == "draft"
        assert Decimal(inv1["total"]) == Decimal("720.0000")

        inv_retry = create_draft_invoice(
            body=InvoiceCreate(order_id=order1["id"]),
            idempotency_key="p2-inv-2",
            principal=finance,
            db=db,
        )
        assert inv_retry.status_code == 200
        inv_retry_data = json.loads(inv_retry.body.decode("utf-8"))
        assert inv_retry_data["id"] == inv1["id"]
        assert inv_retry_data["deduplicated"] is True

        # Cross-tenant cannot read draft invoice
        with pytest.raises(ProblemError) as xinv:
            get_invoice(invoice_id=inv1["id"], principal=globex, db=db)
        assert xinv.value.status == 404

        # Verify outbox emitted the complete chain
        event_types = {e.event_type for e in list_outbox_events(limit=100, principal=admin, db=db)}
        assert {"lead.created", "quote.created", "quote.submitted", "approval.decided", "quote.accepted", "order.created", "invoice.drafted"}.issubset(
            event_types
        )


def test_workflow_pause_resume_dedupe_and_kill_switch(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        sales = _principal(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        finance = _principal(db, "dev|frank-acme-finance", "frank@acme.demo.invalid", "acme-demo")
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")

        wf = list_workflows(principal=sales, db=db)[0]
        assert wf.slug == "enquiry-to-invoice"

        quote = create_quote(
            body=QuoteCreate(
                currency="GBP",
                lines=[QuoteLineInput(sku="WF-1", description="Workflow test", quantity=Decimal("2"), unit_price=Decimal("50"))],
            ),
            idempotency_key="p2-wf-q1",
            principal=sales,
            db=db,
        )

        # Trigger workflow run with idempotency key -> pauses at waiting_approval
        run1 = start_workflow_run(
            workflow_id=wf.id,
            body=WorkflowRunRequest(version=1, input={"quote_id": quote["id"]}),
            idempotency_key="wf-trigger-1",
            principal=sales,
            db=db,
        )
        assert run1.status == "waiting_approval"

        # Duplicate trigger returns exact same run
        run_dup = start_workflow_run(
            workflow_id=wf.id,
            body=WorkflowRunRequest(version=1, input={"quote_id": quote["id"]}),
            idempotency_key="wf-trigger-1",
            principal=sales,
            db=db,
        )
        assert run_dup.id == run1.id

        # Approve bound request -> workflow automatically resumes to succeeded
        decide_approval(
            approval_id=run1.output_payload["approval_id"],
            body=ApprovalDecisionRequest(
                decision="approved",
                reason="Resume workflow",
                action_hash=run1.output_payload["action_hash"],
            ),
            principal=finance,
            db=db,
        )
        resumed = get_workflow_run(run_id=run1.id, principal=sales, db=db)
        assert resumed.status == "succeeded"

        # Kill switch disables future runs (409)
        toggle_workflow(
            workflow_id=wf.id,
            body=WorkflowToggleRequest(enabled=False, reason="Maintenance pause"),
            principal=admin,
            db=db,
        )
        with pytest.raises(ProblemError) as disabled:
            start_workflow_run(
                workflow_id=wf.id,
                body=WorkflowRunRequest(version=1, input={}),
                idempotency_key="wf-trigger-2",
                principal=sales,
                db=db,
            )
        assert disabled.value.status == 409
