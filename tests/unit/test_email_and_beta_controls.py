"""Unit tests for transactional email adapter, production config guards, and beta controls."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.integrations.email import render_invitation_email, send_transactional_email


def test_render_invitation_email_escapes_html():
    subject, text_body, html_body = render_invitation_email(
        workspace_name="Acme <Script>",
        role_code="auditor",
        invite_url="https://app.example.com/signup?invite=tok123",
        expires_days=7,
    )
    assert "Acme <Script>" in subject
    assert "tok123" in text_body
    assert "<Script>" not in html_body
    assert "&lt;Script&gt;" in html_body


def test_email_sandbox_and_fail_closed_disabled(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("EMAIL_PROVIDER", "sandbox")
    get_settings.cache_clear()
    res = send_transactional_email(
        to_email="user@example.com",
        subject="Test",
        text_body="Hello",
        html_body="<p>Hello</p>",
        event_tag="unit_test",
    )
    assert res.status == "sandbox_logged"

    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("ALLOW_LOCAL_DEV_AUTH", "false")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://app:pw@db.internal:5432/nexusos")
    monkeypatch.setenv("OIDC_ISSUER", "https://idp.example.com")
    monkeypatch.setenv("OIDC_JWKS_URL", "https://idp.example.com/.well-known/jwks.json")
    monkeypatch.setenv("OIDC_AUTHORIZATION_ENDPOINT", "https://idp.example.com/authorize")
    monkeypatch.setenv("OIDC_TOKEN_ENDPOINT", "https://idp.example.com/token")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "https://app.example.com/auth/callback")
    monkeypatch.setenv("OIDC_CLIENT_ID", "client-1")
    monkeypatch.setenv("PUBLIC_APP_URL", "https://app.example.com")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.example.com")
    monkeypatch.setenv("EMAIL_PROVIDER", "disabled")
    get_settings.cache_clear()
    res2 = send_transactional_email(
        to_email="user@example.com",
        subject="Test",
        text_body="Hello",
        html_body="<p>Hello</p>",
        event_tag="unit_test",
    )
    assert res2.status == "manual_only"
    get_settings.cache_clear()


def test_production_and_staging_config_reject_insecure_settings():
    for env_name in ("staging", "production"):
        base = dict(
            environment=env_name,
            allow_local_dev_auth=False,
            database_url="postgresql+psycopg://app:pw@db.internal:5432/nexusos",
            oidc_issuer="https://idp.example.com",
            oidc_jwks_url="https://idp.example.com/.well-known/jwks.json",
            oidc_authorization_endpoint="https://idp.example.com/authorize",
            oidc_token_endpoint="https://idp.example.com/token",
            oidc_redirect_uri="https://app.example.com/auth/callback",
            oidc_client_id="client-1",
            cors_allowed_origins="https://app.example.com",
            public_app_url="https://app.example.com",
        )
        # Valid HTTPS config passes.
        Settings(**base)

        with pytest.raises(ValidationError):
            Settings(**{**base, "allow_local_dev_auth": True})
        with pytest.raises(ValidationError):
            Settings(**{**base, "database_url": "sqlite:///./bad.db"})
        with pytest.raises(ValidationError):
            Settings(**{**base, "oidc_issuer": "http://idp.example.com"})
        with pytest.raises(ValidationError):
            Settings(**{**base, "cors_allowed_origins": "*"})
        with pytest.raises(ValidationError):
            Settings(**{**base, "public_app_url": "http://app.example.com"})
