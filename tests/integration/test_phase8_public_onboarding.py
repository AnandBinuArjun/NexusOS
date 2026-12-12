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

        # Wrong recipient email MUST be rejected (403).
        with pytest.raises(ProblemError) as wrong_user:
            accept_invitation(
                request=_req(),
                body=InvitationAcceptRequest(invitation_token=raw_token),
                user=_user(db, "dev|bob-acme-sales", "bob@acme.demo.invalid"),
                db=db,
            )
        assert wrong_user.value.status == 403

        # Matching recipient accept succeeds.
        row.email = dave.email
        db.commit()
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
        row.email = dave.email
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


def test_member_role_controls_revoke_and_account_lifecycle(test_db_session):
    from fastapi import Response

    from app.core.auth import create_server_session
    from app.db.models import User, UserSession
    from app.domains.identity.router import (
        SwitchTenantRequest,
        deactivate_my_account,
        delete_my_account,
        get_auth_config,
        list_my_sessions,
        revoke_all_sessions,
        switch_tenant,
    )
    from app.domains.onboarding.router import (
        UpdateMemberRoleRequest,
        deactivate_member,
        list_invitations,
        revoke_invitation,
        update_member_role,
    )

    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        cfg = get_auth_config()
        assert cfg.dev_auth_enabled is True

        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        sales_user = _user(db, "dev|bob-acme-sales", "bob@acme.demo.invalid")
        dave = _user(db, "dev|dave-globex", "dave@globex.demo.invalid")

        # List & revoke pending invitation
        inv = create_invitation(
            body=InvitationCreateRequest(email="revoke-me@example.com", role_code="auditor"),
            principal=admin,
            db=db,
        )
        listed = list_invitations(principal=admin, db=db)
        assert any(i.id == inv.id and i.status == "pending" for i in listed)
        revoked = revoke_invitation(invitation_id=inv.id, principal=admin, db=db)
        assert revoked["status"] == "revoked"

        # Update Bob's role in acme-demo
        updated = update_member_role(
            user_id=sales_user.id,
            body=UpdateMemberRoleRequest(role_code="auditor"),
            principal=admin,
            db=db,
        )
        assert updated["role_code"] == "auditor"

        # Verify last-admin protection in a brand-new single-owner workspace
        solo_ws = create_workspace(
            request=_req(),
            body=WorkspaceCreateRequest(name="Solo Admin Org", slug="solo-admin-org"),
            user=dave,
            db=db,
        )
        solo_admin = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", solo_ws.slug)
        with pytest.raises(ProblemError) as last_admin:
            update_member_role(
                user_id=solo_admin.user_id,
                body=UpdateMemberRoleRequest(role_code="auditor"),
                principal=solo_admin,
                db=db,
            )
        assert last_admin.value.status == 409
        with pytest.raises(ProblemError) as last_admin_rm:
            deactivate_member(user_id=solo_admin.user_id, principal=solo_admin, db=db)
        assert last_admin_rm.value.status == 409

        # Cross-tenant switch denied for Bob (no membership in globex-demo)
        with pytest.raises(ProblemError) as deny_switch:
            switch_tenant(
                body=SwitchTenantRequest(tenant_slug="globex-demo"),
                session_cookie=None,
                user=sales_user,
                db=db,
            )
        assert deny_switch.value.status == 403

        # Session listing and revoke-all
        raw_sess, _csrf, _row = create_server_session(
            db, user_id=sales_user.id, active_tenant_id=admin.tenant_id, auth_method="oidc"
        )
        db.commit()
        assert len(list_my_sessions(user=sales_user, db=db)) >= 1
        res = revoke_all_sessions(response=Response(), user=sales_user, db=db)
        assert res["revoked_count"] >= 1

        # Deactivate member revokes active tenant session
        create_server_session(db, user_id=sales_user.id, active_tenant_id=admin.tenant_id, auth_method="oidc")
        db.commit()
        deact = deactivate_member(user_id=sales_user.id, principal=admin, db=db)
        assert deact["status"] == "inactive"
        active_sessions = db.execute(
            select(UserSession).where(UserSession.user_id == sales_user.id, UserSession.revoked_at.is_(None))
        ).scalars().all()
        assert active_sessions == []

        # Self-service account deactivation for non-sole-admin (Bob)
        sales_user.status = "active"
        db.commit()
        assert deactivate_my_account(request=_req(), response=Response(), user=sales_user, db=db)["status"] == "disabled"

        # Self-service account deletion anonymises PII
        sales_user.status = "active"
        db.commit()
        assert delete_my_account(request=_req(), response=Response(), user=sales_user, db=db)["status"] == "deleted"
        deleted_row = db.execute(select(User).where(User.id == sales_user.id)).scalar_one()
        assert deleted_row.full_name == "Deleted User"
        assert deleted_row.email.endswith("@deleted.invalid")
        assert deleted_row.status == "deleted"
        # Ensure dave's globex membership is unaffected
        assert dave.status == "active"
