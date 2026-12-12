from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging import redact_value
from app.core.pagination import decode_cursor, encode_cursor
from app.policy.tiers import RiskTier, canonical_action_hash


def test_redact_sensitive_keys_and_emails():
    raw = {
        "authorization": "Bearer super-secret-jwt",
        "nested": {"password": "pw", "api_key": "k-123", "email": "alice@example.com"},
        "safe": "hello",
    }
    cleaned = redact_value(raw, redact_emails=True)
    assert cleaned["authorization"] == "[REDACTED]"
    assert cleaned["nested"]["password"] == "[REDACTED]"
    assert cleaned["nested"]["api_key"] == "[REDACTED]"
    assert cleaned["nested"]["email"] == "al***@example.com"
    assert cleaned["safe"] == "hello"


def test_canonical_action_hash_is_deterministic_and_version_bound():
    h1 = canonical_action_hash(
        tenant_id="t1",
        tool="quote.approve",
        resource_id="q1",
        resource_version=1,
        arguments={"b": 2, "a": 1},
    )
    h2 = canonical_action_hash(
        tenant_id="t1",
        tool="quote.approve",
        resource_id="q1",
        resource_version=1,
        arguments={"a": 1, "b": 2},
    )
    h3 = canonical_action_hash(
        tenant_id="t1",
        tool="quote.approve",
        resource_id="q1",
        resource_version=2,
        arguments={"a": 1, "b": 2},
    )
    assert h1 == h2
    assert h1 != h3
    assert RiskTier.R3_HIGH_RISK.value == "R3"


def test_cursor_roundtrip_and_invalid_cursor():
    from datetime import datetime, timezone

    now = datetime(2026, 12, 12, 12, 0, 0, tzinfo=timezone.utc)
    cursor = encode_cursor(now, "abc-123")
    ts, rec_id = decode_cursor(cursor)
    assert ts == now
    assert rec_id == "abc-123"
    with pytest.raises(ValueError):
        decode_cursor("not-a-valid-cursor!!!")


def test_production_config_rejects_dev_auth_and_sqlite():
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            allow_local_dev_auth=True,
            database_url="postgresql+psycopg://nexusos_app:pw@db:5432/nexusos",
            oidc_issuer="https://idp.example.com",
            oidc_jwks_url="https://idp.example.com/.well-known/jwks.json",
        )
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            allow_local_dev_auth=False,
            database_url="sqlite:///./prod.db",
            oidc_issuer="https://idp.example.com",
            oidc_jwks_url="https://idp.example.com/.well-known/jwks.json",
        )
