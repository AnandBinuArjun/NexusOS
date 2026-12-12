"""Unit tests for OIDC Authorization Code Flow with PKCE (RFC 7636)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from app.core.oidc_pkce import (
    build_oidc_authorization_request,
    generate_code_challenge_s256,
    verify_oidc_state,
)


def test_pkce_authorization_request_uses_s256_and_unique_secrets():
    r1 = build_oidc_authorization_request(
        authorization_endpoint="https://idp.example.com/oauth2/authorize",
        client_id="nexusos-web",
        redirect_uri="https://app.example.com/auth/callback",
    )
    r2 = build_oidc_authorization_request(
        authorization_endpoint="https://idp.example.com/oauth2/authorize",
        client_id="nexusos-web",
        redirect_uri="https://app.example.com/auth/callback",
    )

    assert r1.code_verifier != r2.code_verifier
    assert r1.state != r2.state
    assert r1.nonce != r2.nonce
    assert r1.code_challenge == generate_code_challenge_s256(r1.code_verifier)

    qs = parse_qs(urlparse(r1.authorization_url).query)
    assert qs["code_challenge_method"] == ["S256"]
    assert qs["code_challenge"] == [r1.code_challenge]
    assert qs["response_type"] == ["code"]
    assert qs["state"] == [r1.state]
    assert qs["nonce"] == [r1.nonce]


def test_verify_oidc_state_constant_time():
    assert verify_oidc_state("abc123", "abc123") is True
    assert verify_oidc_state("abc123", "xyz789") is False
    assert verify_oidc_state("", "abc") is False
