"""Public SaaS Onboarding & Single-Use Hashed Team Invitation Tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.auth import create_local_dev_token, get_current_user, get_principal, require_permission
from app.core.errors import ProblemError
from app.db.models import TenantInvitation
from app.domains.onboarding.router import (
    InvitationAcceptRequest,
    InvitationCreateRequest,
    WorkspaceCreateRequest,
    accept_invitation,
    create_invitation,
    create_workspace,
)


def _req(corr_id: str = "p8-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _user(db, subject: str, email: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    return get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)


def _principal(db, subject: str, email: str, tenant_slug: str):
    u = _user(db, subject, email)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=u, db=db)


def test_self_service_workspace_provisioning_and_duplicate_slug(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        alice = _user(db, "dev|alice-acme", "alice@acme.demo.invalid")
        ws = create_workspace(
            request=_req(),
            body=WorkspaceCreateRequest(name="New Beta Org", slug="new-beta-org"),
            user=alice,
            db=db,
        )
        assert ws.slug == "new-beta-org"
        assert ws.role_code == "tenant_admin"

        # Duplicate slug rejected (409)
        with pytest.raises(ProblemError) as dup:
            create_workspace(
                request=_req(),
                body=WorkspaceCreateRequest(name="Another Org", slug="new-beta-org"),
                user=alice,
                db=db,
            )
        assert dup.value.status == 409

        # Invalid slug rejected (422)
        with pytest.raises(ProblemError) as bad:
            create_workspace(
                request=_req(),
                body=WorkspaceCreateRequest(name="Bad", slug="INVALID SLUG!"),
                user=alice,
                db=db,
            )
        assert bad.value.status == 422


def test_invitation_hashed_single_use_replay_and_rbac(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        sales = _principal(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        dave = _user(db, "dev|dave-globex", "dave@globex.demo.invalid")

        # Salesperson cannot invite members (403).
        with pytest.raises(ProblemError) as deny:
            require_permission("identity:invite")(sales)
        assert deny.value.status == 403

        inv = create_invitation(
            body=InvitationCreateRequest(email="invitee@example.com", role_code="auditor", expires_days=7),
            principal=admin,
            db=db,
        )
        raw_token = inv.invitation_token
        assert len(raw_token) >= 32

        # Plaintext token must NEVER be stored in the DB.
        row = db.execute(select(TenantInvitation).where(TenantInvitation.id == inv.id)).scalar_one()
        assert row.token_hash != raw_token
        assert len(row.token_hash) == 64

        # First accept succeeds.
        accepted = accept_invitation(
            request=_req(),
            body=InvitationAcceptRequest(invitation_token=raw_token),
            user=dave,
            db=db,
        )
        assert accepted.tenant_slug == "acme-demo"
        assert accepted.role_code == "auditor"

        # Second accept (replay) rejected (409).
        with pytest.raises(ProblemError) as replay:
            accept_invitation(
                request=_req(),
                body=InvitationAcceptRequest(invitation_token=raw_token),
                user=dave,
                db=db,
            )
        assert replay.value.status == 409


def test_expired_invitation_is_rejected(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        dave = _user(db, "dev|dave-globex", "dave@globex.demo.invalid")

        inv = create_invitation(
            body=InvitationCreateRequest(email="late@example.com", role_code="readonly_viewer"),
            principal=admin,
            db=db,
        )
        row = db.execute(select(TenantInvitation).where(TenantInvitation.id == inv.id)).scalar_one()
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()

        with pytest.raises(ProblemError) as exp:
            accept_invitation(
                request=_req(),
                body=InvitationAcceptRequest(invitation_token=inv.invitation_token),
                user=dave,
                db=db,
            )
        assert exp.value.status == 409
