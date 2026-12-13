"""Idempotent synthetic demo data seed for NexusOS (two isolated tenants).

SYNTHETIC DEMO DATA ONLY — never contains production customer data.
Seeds:
  - Tenants: acme-demo, globex-demo
  - Roles & permissions: tenant_admin, salesperson, auditor, readonly_viewer
  - Users & memberships across both isolated tenants (including one multi-tenant admin)
  - Sample accounts, contacts, leads, opportunities, stage history, audit & outbox events
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.db.base import Base, SessionLocal, engine, set_tenant_context
from app.db.models import (
    Account,
    Contact,
    Lead,
    Membership,
    Opportunity,
    OpportunityStageHistory,
    Chunk,
    Document,
    DocumentACL,
    DocumentVersion,
    IntegrationConnection,
    Permission,
    Role,
    RolePermission,
    Tenant,
    Ticket,
    User,
    Workflow,
    WorkflowVersion,
)
from app.rag.service import chunk_document_text, compute_checksum

PERMISSIONS = [
    ("identity:read", "Read tenant members, roles, and security configuration"),
    ("identity:invite", "Invite new team members to the active workspace"),
    ("crm:read", "Read accounts, contacts, leads, opportunities, and activities"),
    ("crm:write", "Create and update accounts, contacts, leads, opportunities, and activities"),
    ("sales:read", "Read quotes and accepted orders"),
    ("sales:write", "Create quotes, submit for approval, and accept approved quotes"),
    ("finance:read", "Read draft invoices"),
    ("finance:draft", "Create draft invoices from accepted orders (no posting)"),
    ("finance:post", "Post balanced double-entry journals and reversals"),
    ("inventory:write", "Manage inventory SKUs and atomic reservations"),
    ("procurement:write", "Create draft purchase orders"),
    ("projects:write", "Manage projects and tasks"),
    ("hr:read", "Read segregated HR employee and leave records"),
    ("hr:write", "Manage employee onboarding and leave decisions"),
    ("compliance:write", "Manage marketing consents and GDPR/DPDP DSR workflows"),
    ("approvals:read", "View approval queue and bound action hashes"),
    ("approvals:decide", "Approve or reject R2/R3 requests (subject to segregation of duties)"),
    ("workflows:read", "View workflow recipes and run history"),
    ("workflows:run", "Trigger versioned workflow runs"),
    ("workflows:manage", "Enable or disable workflow kill switches"),
    ("support:read", "Read support tickets"),
    ("support:write", "Create and update support tickets"),
    ("rag:read", "List indexed documents and retrieve authorized chunks"),
    ("rag:write", "Ingest knowledge documents through quarantine scanning"),
    ("rag:manage", "Revoke documents and increment ACL versions"),
    ("ai:query", "Query permission-aware RAG gateway and propose tools"),
    ("ai:runs:read", "View AI agent run history"),
    ("contact_center:read", "View omnichannel conversations and messages"),
    ("contact_center:write", "Ingest mock webhooks and perform human agent takeover"),
    ("integrations:read", "View configured integration connections"),
    ("reports:read", "View tenant-scoped operational reports"),
    ("audit:read", "Read tenant audit logs and outbox event status"),
]

ROLES = {
    "tenant_admin": (
        "Tenant Administrator",
        "Full Phase 0–3 access within assigned tenant (still subject to SoD on approvals)",
        [
            "identity:read", "identity:invite", "crm:read", "crm:write",
            "sales:read", "sales:write", "finance:read", "finance:draft", "finance:post",
            "inventory:write", "procurement:write",
            "projects:write", "hr:read", "hr:write",
            "compliance:write",
            "approvals:read", "approvals:decide",
            "workflows:read", "workflows:run", "workflows:manage",
            "support:read", "support:write",
            "rag:read", "rag:write", "rag:manage",
            "ai:query", "ai:runs:read",
            "contact_center:read", "contact_center:write",
            "integrations:read", "reports:read",
            "audit:read",
        ],
    ),
    "finance_controller": (
        "Finance Controller",
        "Approve quotes, draft invoices, query finance docs, and review audit trail",
        [
            "crm:read", "sales:read", "finance:read", "finance:draft", "finance:post",
            "approvals:read", "approvals:decide",
            "workflows:read",
            "rag:read", "ai:query", "ai:runs:read",
            "reports:read",
            "audit:read",
        ],
    ),
    "salesperson": (
        "Salesperson",
        "Manage CRM, quotes, support tickets, and query customer-facing knowledge",
        [
            "crm:read", "crm:write", "sales:read", "sales:write",
            "approvals:read", "workflows:read", "workflows:run",
            "support:read", "support:write",
            "contact_center:read", "contact_center:write",
            "rag:read", "ai:query",
        ],
    ),
    "auditor": (
        "Auditor",
        "Read-only access to CRM, sales, finance drafts, approvals, workflows, AI runs, and audit trail",
        [
            "identity:read", "crm:read", "sales:read", "finance:read",
            "approvals:read", "workflows:read", "support:read",
            "contact_center:read", "integrations:read", "reports:read",
            "rag:read", "ai:runs:read", "audit:read",
        ],
    ),
    "readonly_viewer": (
        "Read-Only Viewer",
        "Read-only access to CRM and authorized knowledge",
        ["crm:read", "rag:read", "ai:query"],
    ),
}


def seed_database(db: Session) -> dict[str, str]:
    # Permissions
    perm_map: dict[str, Permission] = {}
    for code, desc in PERMISSIONS:
        perm = db.execute(select(Permission).where(Permission.code == code)).scalar_one_or_none()
        if perm is None:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # Roles & RolePermissions
    role_map: dict[str, Role] = {}
    for code, (name, desc, perm_codes) in ROLES.items():
        role = db.execute(select(Role).where(Role.code == code)).scalar_one_or_none()
        if role is None:
            role = Role(code=code, name=name, description=desc)
            db.add(role)
            db.flush()
        role_map[code] = role
        for pcode in perm_codes:
            exists = db.execute(
                select(RolePermission).where(
                    RolePermission.role_id == role.id,
                    RolePermission.permission_id == perm_map[pcode].id,
                )
            ).scalar_one_or_none()
            if exists is None:
                db.add(RolePermission(role_id=role.id, permission_id=perm_map[pcode].id))

    # Tenants
    def _ensure_tenant(slug: str, name: str) -> Tenant:
        t = db.execute(select(Tenant).where(Tenant.slug == slug)).scalar_one_or_none()
        if t is None:
            t = Tenant(slug=slug, name=name, status="active")
            db.add(t)
            db.flush()
        return t

    acme = _ensure_tenant("acme-demo", "Acme Manufacturing (Demo)")
    globex = _ensure_tenant("globex-demo", "Globex Logistics (Demo)")

    # Synthetic Users
    def _ensure_user(sub: str, email: str, full_name: str) -> User:
        u = db.execute(select(User).where(User.oidc_subject == sub)).scalar_one_or_none()
        if u is None:
            u = User(oidc_subject=sub, email=email, full_name=full_name, status="active")
            db.add(u)
            db.flush()
        return u

    alice = _ensure_user("dev|alice-acme", "alice@acme.demo.invalid", "Alice Vance")
    bob = _ensure_user("dev|bob-acme-sales", "bob@acme.demo.invalid", "Bob Mercer")
    carol = _ensure_user("dev|carol-acme-audit", "carol@acme.demo.invalid", "Carol Lin")
    frank = _ensure_user("dev|frank-acme-finance", "frank@acme.demo.invalid", "Frank O'Neill")
    dave = _ensure_user("dev|dave-globex", "dave@globex.demo.invalid", "Dave Patel")
    eva = _ensure_user("dev|eva-multi-admin", "eva@multi.demo.invalid", "Eva Brooks")

    def _ensure_membership(tenant: Tenant, user: User, role_code: str) -> None:
        set_tenant_context(db, tenant.id, user_id=user.id)
        m = db.execute(
            select(Membership).where(Membership.tenant_id == tenant.id, Membership.user_id == user.id)
        ).scalar_one_or_none()
        if m is None:
            db.add(
                Membership(
                    tenant_id=tenant.id,
                    user_id=user.id,
                    role_id=role_map[role_code].id,
                    status="active",
                )
            )
            db.flush()

    _ensure_membership(acme, alice, "tenant_admin")
    _ensure_membership(acme, bob, "salesperson")
    _ensure_membership(acme, carol, "auditor")
    _ensure_membership(acme, frank, "finance_controller")
    _ensure_membership(globex, dave, "tenant_admin")
    _ensure_membership(acme, eva, "tenant_admin")
    _ensure_membership(globex, eva, "auditor")

    def _ensure_default_workflow(tenant: Tenant) -> None:
        set_tenant_context(db, tenant.id)
        wf = db.execute(
            select(Workflow).where(Workflow.tenant_id == tenant.id, Workflow.slug == "enquiry-to-invoice")
        ).scalar_one_or_none()
        if wf is None:
            wf = Workflow(
                tenant_id=tenant.id,
                slug="enquiry-to-invoice",
                name="Enquiry to Draft Invoice",
                description="Validates quote, pauses at R2 human approval, enables order creation and draft invoicing.",
                enabled=True,
                active_version=1,
            )
            db.add(wf)
            db.flush()
            db.add(
                WorkflowVersion(
                    tenant_id=tenant.id,
                    workflow_id=wf.id,
                    version_number=1,
                    definition={
                        "steps": [
                            {"key": "validate_quote", "type": "check"},
                            {"key": "await_approval", "type": "approval", "risk_tier": "R2"},
                            {"key": "accept_order_and_draft_invoice", "type": "domain_contract"},
                        ]
                    },
                )
            )
            db.flush()

    _ensure_default_workflow(acme)
    _ensure_default_workflow(globex)

    # Restore Acme tenant context for Acme integrations, docs, ACLs, chunks, and tickets.
    set_tenant_context(db, acme.id, user_id=alice.id)

    # Seed Phase 4 mock integration connections (honestly labelled mode='mock')
    for provider, label in [
        ("email_sandbox", "SMTP Email Sandbox (Mock)"),
        ("whatsapp_mock", "WhatsApp Business Adapter (Mock)"),
        ("connect_voice_mock", "Amazon Connect / Lex Voice (Mock)"),
    ]:
        if (
            db.execute(
                select(IntegrationConnection).where(
                    IntegrationConnection.tenant_id == acme.id,
                    IntegrationConnection.provider == provider,
                )
            ).scalar_one_or_none()
            is None
        ):
            db.add(
                IntegrationConnection(
                    tenant_id=acme.id,
                    provider=provider,
                    display_name=label,
                    mode="mock",
                    status="active",
                    webhook_secret_ref="local-env://MOCK_WEBHOOK_SIGNING_SECRET",
                )
            )

    # Seed Phase 3 knowledge documents (ACL-segregated) & sample support ticket for Acme
    if db.execute(select(Document).where(Document.tenant_id == acme.id)).first() is None:
        def _seed_doc(tenant_id: str, owner_id: str, title: str, text: str, classification: str, roles: list[str]) -> None:
            csum = compute_checksum(text)
            doc = Document(
                tenant_id=tenant_id,
                title=title,
                object_key=f"tenants/{tenant_id}/seed/{csum[:12]}.txt",
                checksum=csum,
                classification=classification,
                status="indexed",
                acl_version=1,
                created_by=owner_id,
            )
            db.add(doc)
            db.flush()
            ver = DocumentVersion(
                tenant_id=tenant_id,
                document_id=doc.id,
                version_number=1,
                checksum=csum,
                content_text=text,
                scan_status="clean",
            )
            db.add(ver)
            db.flush()
            for r in roles:
                db.add(DocumentACL(tenant_id=tenant_id, document_id=doc.id, role_code=r))
            for idx, page_num, piece in chunk_document_text(text):
                db.add(
                    Chunk(
                        tenant_id=tenant_id,
                        document_id=doc.id,
                        version_id=ver.id,
                        chunk_index=idx,
                        page_number=page_num,
                        text=piece,
                        acl_version=1,
                        classification=classification,
                    )
                )

        _seed_doc(
            acme.id,
            alice.id,
            "Customer Support Refund & SLA Policy",
            "Standard support SLA response target is 4 business hours for high priority tickets and 1 business day for medium priority.\n\nRefunds for annual software plans may be requested within 30 calendar days of order acceptance with written justification.",
            "public",
            ["tenant_admin", "finance_controller", "salesperson", "auditor", "readonly_viewer"],
        )
        _seed_doc(
            acme.id,
            frank.id,
            "Internal Finance Approval Matrix",
            "Confidential finance policy: All R2 quotes require Finance Controller approval with zero self-approval allowed.\n\nDual control is mandatory for R3 disbursement actions above 10000 GBP.",
            "restricted",
            ["tenant_admin", "finance_controller", "auditor"],
        )
        db.add(
            Ticket(
                tenant_id=acme.id,
                subject="Requesting clarification on 30-day refund policy",
                body="Customer asked whether annual seats are eligible for refund within 30 days.",
                status="open",
                priority="medium",
                created_by=bob.id,
            )
        )

    # Seed Acme demo records (if empty)
    set_tenant_context(db, acme.id, user_id=alice.id)
    if db.execute(select(Account).where(Account.tenant_id == acme.id)).first() is None:
        a1 = Account(
            tenant_id=acme.id,
            name="Northwind Industrial",
            industry="Manufacturing",
            website="https://northwind.demo.invalid",
            status="active",
            owner_id=alice.id,
        )
        a2 = Account(
            tenant_id=acme.id,
            name="Helios Robotics",
            industry="Automation",
            website="https://helios.demo.invalid",
            status="prospect",
            owner_id=bob.id,
        )
        db.add_all([a1, a2])
        db.flush()

        db.add(
            Contact(
                tenant_id=acme.id,
                account_id=a1.id,
                email="maya@northwind.demo.invalid",
                full_name="Maya Singh",
                job_title="VP Operations",
            )
        )
        lead1 = Lead(
            tenant_id=acme.id,
            source="web_form",
            contact_email="liam@vertex.demo.invalid",
            contact_name="Liam Carter",
            company_name="Vertex Energy",
            intent="Interested in ERP consolidation for 3 UK sites",
            dedupe_key="liam@vertex.demo.invalid",
            status="qualified",
            owner_id=bob.id,
        )
        db.add(lead1)
        opp1 = Opportunity(
            tenant_id=acme.id,
            account_id=a1.id,
            title="Annual Plant ERP Rollout",
            stage="proposal",
            amount=Decimal("48500.0000"),
            currency="GBP",
            owner_id=bob.id,
        )
        db.add(opp1)
        db.flush()
        db.add(
            OpportunityStageHistory(
                tenant_id=acme.id,
                opportunity_id=opp1.id,
                from_stage=None,
                to_stage="proposal",
                changed_by=bob.id,
                reason="Seeded synthetic demo opportunity",
                correlation_id="seed-acme-001",
            )
        )
        record_audit_and_outbox(
            db,
            tenant_id=acme.id,
            actor_id=alice.id,
            action="seed.tenant_initialized",
            event_type="tenant.seeded",
            resource_type="tenant",
            resource_id=acme.id,
            aggregate_version=1,
            reason="Synthetic demo seed",
            correlation_id="seed-acme-001",
            after_snapshot={"slug": acme.slug},
            outbox_payload={"tenant_slug": acme.slug},
        )
        db.flush()

    # Seed Globex demo records (completely isolated second tenant)
    set_tenant_context(db, globex.id, user_id=dave.id)
    if db.execute(select(Account).where(Account.tenant_id == globex.id)).first() is None:
        g1 = Account(
            tenant_id=globex.id,
            name="Pacific Freight Corp",
            industry="Logistics",
            website="https://pacific-freight.demo.invalid",
            status="active",
            owner_id=dave.id,
        )
        db.add(g1)
        db.flush()
        db.add(
            Lead(
                tenant_id=globex.id,
                source="email",
                contact_email="nina@harbor.demo.invalid",
                contact_name="Nina Rao",
                company_name="Harbor Cold Chain",
                intent="Warehouse SLA visibility pilot",
                dedupe_key="nina@harbor.demo.invalid",
                status="new",
                owner_id=dave.id,
            )
        )
        opp_g = Opportunity(
            tenant_id=globex.id,
            account_id=g1.id,
            title="Fleet Tracking Expansion",
            stage="discovery",
            amount=Decimal("22000.0000"),
            currency="USD",
            owner_id=dave.id,
        )
        db.add(opp_g)
        db.flush()
        db.add(
            OpportunityStageHistory(
                tenant_id=globex.id,
                opportunity_id=opp_g.id,
                from_stage=None,
                to_stage="discovery",
                changed_by=dave.id,
                reason="Seeded synthetic demo opportunity",
                correlation_id="seed-globex-001",
            )
        )
        record_audit_and_outbox(
            db,
            tenant_id=globex.id,
            actor_id=dave.id,
            action="seed.tenant_initialized",
            event_type="tenant.seeded",
            resource_type="tenant",
            resource_id=globex.id,
            aggregate_version=1,
            reason="Synthetic demo seed",
            correlation_id="seed-globex-001",
            after_snapshot={"slug": globex.slug},
            outbox_payload={"tenant_slug": globex.slug},
        )
        db.flush()

    db.commit()
    return {"acme_id": acme.id, "globex_id": globex.id}


def main() -> None:
    if not str(engine.url).startswith("postgresql"):
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        result = seed_database(db)
    print(f"Seeded synthetic demo tenants: {result}")


if __name__ == "__main__":
    main()
