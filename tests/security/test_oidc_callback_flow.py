"""Security regression tests for OIDC PKCE login & callback endpoints."""

from __future__ import annotations

import pytest
from fastapi import Response

from app.core.errors import ProblemError
from app.domains.identity.router import oidc_callback, oidc_login


def test_oidc_login_fails_closed_when_unconfigured(monkeypatch):
    monkeypatch.delenv("OIDC_AUTHORIZATION_ENDPOINT", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_ID", raising=False)
    monkeypatch.delenv("OIDC_REDIRECT_URI", raising=False)
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(ProblemError) as exc:
        oidc_login(response=Response())
    assert exc.value.status == 503


def test_oidc_callback_rejects_missing_cookie_and_invalid_state(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        # Missing PKCE transaction cookie -> 401
        with pytest.raises(ProblemError) as missing:
            oidc_callback(response=Response(), code="abc", state="s1", pkce_cookie=None, db=db)
        assert missing.value.status == 401

        # Mismatched / replayed state -> 403
        with pytest.raises(ProblemError) as bad_state:
            oidc_callback(
                response=Response(),
                code="abc",
                state="wrong-state",
                pkce_cookie="expected-state:expected-nonce:verifier123",
                db=db,
            )
        assert bad_state.value.status == 403
