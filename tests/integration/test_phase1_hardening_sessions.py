"""Phase 1 Hardening Tests: Server-side sessions, CSRF protection, revocation & per-tenant webhooks."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.auth import (
    create_server_session,
    get_current_user,
    revoke_server_session,
)
from app.core.errors import ProblemError
from app.db.models import Tenant, User
from app.integrations.contact_center_router import resolve_webhook_secret
from sqlalchemy import select


def _req(method: str = "GET", corr_id: str = "h1"):
    return SimpleNamespace(method=method, state=SimpleNamespace(correlation_id=corr_id))


def test_session_cookie_csrf_enforcement_and_revocation(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        user = db.execute(select(User).where(User.oidc_subject == "dev|alice-acme")).scalar_one()
        tenant = db.execute(select(Tenant).where(Tenant.slug == "acme-demo")).scalar_one()

        raw_sess, raw_csrf, _row = create_server_session(
            db, user_id=user.id, active_tenant_id=tenant.id, auth_method="local_dev"
        )
        db.commit()

        # GET with valid session cookie succeeds without CSRF header.
        resolved = get_current_user(
            request=_req("GET"),
            authorization=None,
            session_cookie=raw_sess,
            x_csrf_token=None,
            db=db,
        )
        assert resolved.id == user.id

        # POST with valid session cookie and NO CSRF header MUST fail (403).
        with pytest.raises(ProblemError) as csrf_err:
            get_current_user(
                request=_req("POST"),
                authorization=None,
                session_cookie=raw_sess,
                x_csrf_token=None,
                db=db,
            )
        assert csrf_err.value.status == 403

        # POST with wrong CSRF token MUST fail (403).
        with pytest.raises(ProblemError) as csrf_bad:
            get_current_user(
                request=_req("POST"),
                authorization=None,
                session_cookie=raw_sess,
                x_csrf_token="wrong-csrf-token",
                db=db,
            )
        assert csrf_bad.value.status == 403

        # POST with matching CSRF token succeeds.
        ok = get_current_user(
            request=_req("POST"),
            authorization=None,
            session_cookie=raw_sess,
            x_csrf_token=raw_csrf,
            db=db,
        )
        assert ok.id == user.id

        # Logout revokes server-side session immediately (401 on next request).
        assert revoke_server_session(db, raw_sess) is True
        with pytest.raises(ProblemError) as rev_err:
            get_current_user(
                request=_req("GET"),
                authorization=None,
                session_cookie=raw_sess,
                x_csrf_token=None,
                db=db,
            )
        assert rev_err.value.status == 401


def test_webhook_secrets_are_tenant_scoped(test_db_session):
    _session, ids = test_db_session
    sec_a = resolve_webhook_secret(ids["acme_id"], "whatsapp_mock")
    sec_b = resolve_webhook_secret(ids["globex_id"], "whatsapp_mock")
    assert sec_a != sec_b
    assert len(sec_a) == 64
