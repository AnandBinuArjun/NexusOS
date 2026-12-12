"""Phase 6 Gate: Marketing Suppression/Opt-Out & GDPR/DPDP DSR Legal Hold Controls."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.auth import create_local_dev_token, get_current_user, get_principal
from app.core.errors import ProblemError
from app.domains.compliance.router import (
    ConsentUpsertRequest,
    DSRCreateRequest,
    DSRReviewRequest,
    check_suppression,
    create_dsr,
    review_dsr,
    upsert_consent,
)


def _req(corr_id: str = "p6-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal(db, subject: str, email: str, tenant_slug: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=user, db=db)


def test_marketing_suppression_and_dsr_legal_hold(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        # Without consent record -> not allowed to contact
        c0 = check_suppression(email="prospect@example.com", channel="email", principal=admin, db=db)
        assert c0["allowed_to_contact"] is False

        # Opted in and not suppressed -> allowed
        upsert_consent(
            body=ConsentUpsertRequest(email="prospect@example.com", channel="email", opted_in=True, suppressed=False),
            principal=admin,
            db=db,
        )
        assert check_suppression(email="prospect@example.com", channel="email", principal=admin, db=db)["allowed_to_contact"] is True

        # Suppressed -> blocked
        upsert_consent(
            body=ConsentUpsertRequest(email="prospect@example.com", channel="email", opted_in=True, suppressed=True),
            principal=admin,
            db=db,
        )
        assert check_suppression(email="prospect@example.com", channel="email", principal=admin, db=db)["allowed_to_contact"] is False

        # DSR deletion under legal hold MUST be blocked (409)
        dsr = create_dsr(
            body=DSRCreateRequest(
                subject_email="subject@example.com",
                request_type="delete",
                regime="UK_GDPR",
                legal_hold=True,
            ),
            principal=admin,
            db=db,
        )
        with pytest.raises(ProblemError) as lh:
            review_dsr(
                dsr_id=dsr.id,
                body=DSRReviewRequest(decision="completed", notes="Attempt delete under hold"),
                principal=admin,
                db=db,
            )
        assert lh.value.status == 409

        # Cross-tenant cannot review DSR
        with pytest.raises(ProblemError) as xd:
            review_dsr(
                dsr_id=dsr.id,
                body=DSRReviewRequest(decision="rejected", notes="Cross tenant"),
                principal=globex,
                db=db,
            )
        assert xd.value.status == 404
