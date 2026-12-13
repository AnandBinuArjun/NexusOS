"""Security regression tests for OIDC PKCE login & callback endpoints.

Includes real RS256 ID-token signature, issuer, audience, expiry, nonce, MFA
(amr/acr), email_verified, JIT first-time provisioning, and silent-email-collision
verification using an ephemeral local RSA keypair (no external cloud IdP required).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Response
from sqlalchemy import select

from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.models import User, UserSession
from app.domains.identity.router import oidc_callback, oidc_login


def _make_rsa_pair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    return private_key, public_key


def _configure_oidc(monkeypatch, *, require_mfa: bool = True, allow_jit: bool = True):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("ALLOW_LOCAL_DEV_AUTH", "false")
    monkeypatch.setenv("OIDC_ISSUER", "https://idp.example.com")
    monkeypatch.setenv("OIDC_AUDIENCE", "nexusos-api")
    monkeypatch.setenv("OIDC_JWKS_URL", "https://idp.example.com/.well-known/jwks.json")
    monkeypatch.setenv("OIDC_AUTHORIZATION_ENDPOINT", "https://idp.example.com/authorize")
    monkeypatch.setenv("OIDC_TOKEN_ENDPOINT", "https://idp.example.com/token")
    monkeypatch.setenv("OIDC_CLIENT_ID", "nexusos-web-test")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "https://app.example.com/auth/callback")
    monkeypatch.setenv("PUBLIC_APP_URL", "https://app.example.com")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://nexusos_app:pw@db.internal:5432/nexusos")
    monkeypatch.setenv("OIDC_REQUIRE_EMAIL_VERIFIED", "true")
    monkeypatch.setenv("OIDC_REQUIRE_MFA", "true" if require_mfa else "false")
    monkeypatch.setenv("OIDC_ACR_VALUES", "urn:mfa:gold")
    monkeypatch.setenv("OIDC_ALLOW_JIT_PROVISIONING", "true" if allow_jit else "false")
    get_settings.cache_clear()


def _mock_token_client(id_token: str):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"id_token": id_token}
    mock_client = MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = False
    mock_client.post.return_value = mock_resp
    return mock_client


def _mock_jwks(public_key):
    jwks = MagicMock()
    jwks.get_signing_key_from_jwt.return_value = SimpleNamespace(key=public_key)
    return jwks


def _sign_id_token(private_key, *, nonce: str, **overrides) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "https://idp.example.com",
        "aud": "nexusos-api",
        "sub": "oidc|brand-new-user-1",
        "email": "new.founder@example.com",
        "email_verified": True,
        "name": "New Founder",
        "nonce": nonce,
        "amr": ["pwd", "mfa"],
        "acr": "urn:mfa:gold",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    payload.update(overrides)
    return jwt.encode(payload, private_key, algorithm="RS256", headers={"kid": "test-kid-1"})


def test_oidc_login_fails_closed_when_unconfigured(monkeypatch):
    monkeypatch.delenv("OIDC_AUTHORIZATION_ENDPOINT", raising=False)
    monkeypatch.delenv("OIDC_CLIENT_ID", raising=False)
    monkeypatch.delenv("OIDC_REDIRECT_URI", raising=False)
    get_settings.cache_clear()
    with pytest.raises(ProblemError) as exc:
        oidc_login(response=Response(), prompt=None)
    assert exc.value.status == 503


def test_oidc_callback_rejects_missing_cookie_and_invalid_state(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        with pytest.raises(ProblemError) as missing:
            oidc_callback(response=Response(), code="abc", state="s1", pkce_cookie=None, db=db)
        assert missing.value.status == 401

        with pytest.raises(ProblemError) as bad_state:
            oidc_callback(
                response=Response(),
                code="abc",
                state="wrong-state",
                pkce_cookie="expected-state:expected-nonce:verifier123",
                db=db,
            )
        assert bad_state.value.status == 403


def test_oidc_rs256_jit_provisioning_mfa_and_onboarding_session(monkeypatch, test_db_session):
    _configure_oidc(monkeypatch, require_mfa=True, allow_jit=True)
    priv, pub = _make_rsa_pair()
    TestingSession, _ids = test_db_session
    try:
        id_token = _sign_id_token(priv, nonce="expected-nonce")
        resp = Response()
        with (
            patch("app.domains.identity.router.build_safe_http_client", return_value=_mock_token_client(id_token)),
            patch("app.core.auth._get_jwks_client", return_value=_mock_jwks(pub)),
            TestingSession() as db,
        ):
            result = oidc_callback(
                response=resp,
                code="auth-code-1",
                state="expected-state",
                pkce_cookie="expected-state:expected-nonce:verifier123",
                db=db,
            )
            assert result["status"] == "authenticated"
            assert result["onboarding_required"] is True
            assert result["tenant_slug"] is None

            user = db.execute(select(User).where(User.oidc_subject == "oidc|brand-new-user-1")).scalar_one()
            assert user.email == "new.founder@example.com"
            sess = db.execute(select(UserSession).where(UserSession.user_id == user.id)).scalar_one()
            assert sess.active_tenant_id is None
            assert sess.auth_method == "oidc"
    finally:
        get_settings.cache_clear()


def test_oidc_rs256_rejects_bad_nonce_missing_mfa_unverified_email_and_collision(monkeypatch, test_db_session):
    _configure_oidc(monkeypatch, require_mfa=True, allow_jit=True)
    priv, pub = _make_rsa_pair()
    TestingSession, _ids = test_db_session
    try:
        cases = [
            ("bad_nonce", _sign_id_token(priv, nonce="WRONG"), 401),
            ("expired", _sign_id_token(priv, nonce="expected-nonce", exp=int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp())), 401),
            ("bad_aud", _sign_id_token(priv, nonce="expected-nonce", aud="wrong-audience"), 401),
            ("missing_mfa", _sign_id_token(priv, nonce="expected-nonce", amr=["pwd"], acr="urn:pwd"), 403),
            ("unverified_email", _sign_id_token(priv, nonce="expected-nonce", email_verified=False), 403),
            ("email_collision", _sign_id_token(priv, nonce="expected-nonce", sub="oidc|attacker", email="alice@acme.demo.invalid"), 409),
        ]
        for label, tok, expected_status in cases:
            with (
                patch("app.domains.identity.router.build_safe_http_client", return_value=_mock_token_client(tok)),
                patch("app.core.auth._get_jwks_client", return_value=_mock_jwks(pub)),
                TestingSession() as db,
            ):
                with pytest.raises(ProblemError) as exc:
                    oidc_callback(
                        response=Response(),
                        code=f"code-{label}",
                        state="expected-state",
                        pkce_cookie="expected-state:expected-nonce:verifier123",
                        db=db,
                    )
                assert exc.value.status == expected_status, f"{label}: expected {expected_status}, got {exc.value.status}"
    finally:
        get_settings.cache_clear()
