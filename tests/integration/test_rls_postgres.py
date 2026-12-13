"""Real PostgreSQL Row-Level Security (RLS) verification tests.

Executed automatically in CI (.github/workflows/ci.yml) against pgvector/pgvector:pg16
and locally whenever Docker/PostgreSQL is available.
Marked @pytest.mark.postgres so local zero-dependency runs skip honestly without
fabricating passing RLS results.
"""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.postgres


def _app_engine():
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        pytest.skip("PostgreSQL DATABASE_URL not configured.")
    return create_engine(url, future=True)


def test_rls_denies_default_and_isolates_two_tenants():
    engine = _app_engine()
    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    acct_a = str(uuid.uuid4())
    acct_b = str(uuid.uuid4())

    with engine.begin() as conn:
        # Role must NOT bypass RLS.
        rolbypassrls = conn.execute(
            text("SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).scalar_one()
        assert rolbypassrls is False

        conn.execute(
            text("INSERT INTO tenants (id, slug, name) VALUES (:a, :sa, 'A'), (:b, :sb, 'B')"),
            {"a": tenant_a, "sa": f"rls-a-{tenant_a[:8]}", "b": tenant_b, "sb": f"rls-b-{tenant_b[:8]}"},
        )

        # Set context to tenant A and insert account A.
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_a})
        conn.execute(
            text("INSERT INTO accounts (id, tenant_id, name) VALUES (:id, :tid, 'Tenant A Co')"),
            {"id": acct_a, "tid": tenant_a},
        )

        # Switch context to tenant B and insert account B.
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_b})
        conn.execute(
            text("INSERT INTO accounts (id, tenant_id, name) VALUES (:id, :tid, 'Tenant B Co')"),
            {"id": acct_b, "tid": tenant_b},
        )

        # While in tenant B context, tenant A account must be invisible.
        visible = conn.execute(text("SELECT id::text FROM accounts")).scalars().all()
        assert acct_b in visible
        assert acct_a not in visible

        # Reset context to empty: default deny must return zero rows.
        conn.execute(text("SELECT set_config('app.current_tenant_id', '', true)"))
        assert conn.execute(text("SELECT id FROM accounts")).all() == []


def test_audit_events_is_append_only_for_app_role():
    engine = _app_engine()
    with engine.begin() as conn:
        with pytest.raises(SQLAlchemyError):
            conn.execute(text("UPDATE audit_events SET reason = 'tampered'"))
    with engine.begin() as conn:
        with pytest.raises(SQLAlchemyError):
            conn.execute(text("DELETE FROM audit_events"))


def test_rls_isolates_tenant_invitations():
    engine = _app_engine()
    tenant_a = str(uuid.uuid4())
    tenant_b = str(uuid.uuid4())
    user_a = str(uuid.uuid4())
    inv_a = str(uuid.uuid4())
    inv_b = str(uuid.uuid4())
    tok_a = uuid.uuid4().hex + uuid.uuid4().hex
    tok_b = uuid.uuid4().hex + uuid.uuid4().hex

    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO tenants (id, slug, name) VALUES (:a, :sa, 'Inv A'), (:b, :sb, 'Inv B')"),
            {"a": tenant_a, "sa": f"inv-a-{tenant_a[:8]}", "b": tenant_b, "sb": f"inv-b-{tenant_b[:8]}"},
        )
        conn.execute(
            text(
                "INSERT INTO users (id, oidc_subject, email, full_name, status) "
                "VALUES (:u, :sub, :em, 'Inviter', 'active')"
            ),
            {"u": user_a, "sub": f"oidc|{user_a}", "em": f"inv-{user_a[:8]}@example.com"},
        )
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_a})
        conn.execute(
            text(
                "INSERT INTO tenant_invitations (id, tenant_id, email, role_code, token_hash, invited_by, status, expires_at) "
                "VALUES (:id, :tid, 'a@example.com', 'auditor', :th, :ub, 'pending', now() + interval '7 days')"
            ),
            {"id": inv_a, "tid": tenant_a, "th": tok_a, "ub": user_a},
        )
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_b})
        conn.execute(
            text(
                "INSERT INTO tenant_invitations (id, tenant_id, email, role_code, token_hash, invited_by, status, expires_at) "
                "VALUES (:id, :tid, 'b@example.com', 'auditor', :th, :ub, 'pending', now() + interval '7 days')"
            ),
            {"id": inv_b, "tid": tenant_b, "th": tok_b, "ub": user_a},
        )

        visible = conn.execute(text("SELECT id::text FROM tenant_invitations")).scalars().all()
        assert inv_b in visible
        assert inv_a not in visible

        conn.execute(text("SELECT set_config('app.current_tenant_id', '', true)"))
        assert conn.execute(text("SELECT id FROM tenant_invitations")).all() == []


def test_postgres_atomic_invitation_redemption_single_use():
    engine = _app_engine()
    tenant_id = str(uuid.uuid4())
    user_id = str(uuid.uuid4())
    inv_id = str(uuid.uuid4())
    tok_hash = uuid.uuid4().hex + uuid.uuid4().hex

    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO tenants (id, slug, name) VALUES (:id, :slug, 'Atomic Org')"),
            {"id": tenant_id, "slug": f"atom-{tenant_id[:8]}"},
        )
        conn.execute(
            text(
                "INSERT INTO users (id, oidc_subject, email, full_name, status) "
                "VALUES (:id, :sub, :em, 'Atomic User', 'active')"
            ),
            {"id": user_id, "sub": f"oidc|{user_id}", "em": f"atom-{user_id[:8]}@example.com"},
        )
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_id})
        conn.execute(
            text(
                "INSERT INTO tenant_invitations (id, tenant_id, email, role_code, token_hash, invited_by, status, expires_at) "
                "VALUES (:id, :tid, 'target@example.com', 'auditor', :th, :ub, 'pending', now() + interval '7 days')"
            ),
            {"id": inv_id, "tid": tenant_id, "th": tok_hash, "ub": user_id},
        )

        # First conditional redemption succeeds exactly once.
        first = conn.execute(
            text(
                "UPDATE tenant_invitations SET status = 'accepted', accepted_by = :ub, accepted_at = now() "
                "WHERE token_hash = :th AND status = 'pending' RETURNING id::text"
            ),
            {"th": tok_hash, "ub": user_id},
        ).scalar_one_or_none()
        assert first == inv_id

        # Second conditional redemption updates 0 rows (single-use enforced in DB).
        second = conn.execute(
            text(
                "UPDATE tenant_invitations SET status = 'accepted', accepted_by = :ub, accepted_at = now() "
                "WHERE token_hash = :th AND status = 'pending' RETURNING id::text"
            ),
            {"th": tok_hash, "ub": user_id},
        ).scalar_one_or_none()
        assert second is None
