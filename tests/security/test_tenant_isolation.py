"""Application-layer two-tenant isolation and RBAC security tests.

NOTE: These tests run against SQLite in local zero-dependency mode and verify
application-layer tenant scoping, membership validation, and RBAC checks.
They do NOT replace PostgreSQL Row-Level Security (RLS) verification in
tests/integration/test_rls_postgres.py (marked @pytest.mark.postgres).
"""

from __future__ import annotations

from conftest import auth_headers


def test_unauthenticated_request_returns_401_rfc9457(test_db_and_client):
    client, _session, _ids = test_db_and_client
    resp = client.get("/api/v1/accounts")
    assert resp.status_code == 401
    assert resp.headers["content-type"].startswith("application/problem+json")
    body = resp.json()
    assert body["status"] == 401
    assert body["correlation_id"]
    assert body["instance"] == "/api/v1/accounts"


def test_tenant_a_cannot_spoof_tenant_b_header(test_db_and_client):
    client, _session, ids = test_db_and_client
    # Alice belongs ONLY to acme-demo, tries to access globex-demo by slug and by ID.
    h_slug = auth_headers("dev|alice-acme", "alice@acme.demo.invalid", "globex-demo")
    assert client.get("/api/v1/accounts", headers=h_slug).status_code == 403

    h_id = auth_headers("dev|alice-acme", "alice@acme.demo.invalid", ids["globex_id"])
    assert client.get("/api/v1/accounts", headers=h_id).status_code == 403


def test_tenant_a_cannot_read_or_update_tenant_b_records_by_id(test_db_and_client):
    client, _session, _ids = test_db_and_client
    acme_h = auth_headers("dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
    globex_h = auth_headers("dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

    created = client.post(
        "/api/v1/accounts",
        headers={**globex_h, "Idempotency-Key": "globex-secret-acct-1"},
        json={"name": "Globex Secret Subsidiary"},
    )
    assert created.status_code == 201
    globex_acct_id = created.json()["id"]

    # Acme cannot GET, list, PATCH, or link a contact/opportunity to Globex's account.
    assert client.get(f"/api/v1/accounts/{globex_acct_id}", headers=acme_h).status_code == 404
    acme_list = client.get("/api/v1/accounts", headers=acme_h).json()["items"]
    assert all(item["id"] != globex_acct_id for item in acme_list)
    assert (
        client.patch(
            f"/api/v1/accounts/{globex_acct_id}",
            headers=acme_h,
            json={"name": "Tampered"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/contacts",
            headers=acme_h,
            json={"account_id": globex_acct_id, "email": "x@cross.example.com", "full_name": "Cross Tenant"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/opportunities",
            headers=acme_h,
            json={"account_id": globex_acct_id, "title": "Cross Tenant Opp", "amount": "100.0000", "currency": "USD"},
        ).status_code
        == 404
    )


def test_rbac_blocks_salesperson_from_audit_and_auditor_from_writes(test_db_and_client):
    client, _session, _ids = test_db_and_client
    sales_h = auth_headers("dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
    auditor_h = auth_headers("dev|carol-acme-audit", "carol@acme.demo.invalid", "acme-demo")

    # Salesperson can read/write CRM but cannot read audit logs or tenant members.
    assert client.get("/api/v1/leads", headers=sales_h).status_code == 200
    assert client.get("/api/v1/audit", headers=sales_h).status_code == 403
    assert client.get("/api/v1/tenants/current/members", headers=sales_h).status_code == 403

    # Auditor can read audit logs and CRM but cannot mutate CRM records.
    assert client.get("/api/v1/audit", headers=auditor_h).status_code == 200
    assert client.get("/api/v1/leads", headers=auditor_h).status_code == 200
    assert (
        client.post(
            "/api/v1/leads",
            headers=auditor_h,
            json={"source": "web", "contact_email": "new@example.com", "contact_name": "Test User"},
        ).status_code
        == 403
    )


def test_multi_tenant_user_receives_scoped_role_per_tenant(test_db_and_client):
    client, _session, _ids = test_db_and_client
    # Eva is tenant_admin in acme-demo and auditor (read-only) in globex-demo.
    eva_acme = auth_headers("dev|eva-multi-admin", "eva@multi.demo.invalid", "acme-demo")
    eva_globex = auth_headers("dev|eva-multi-admin", "eva@multi.demo.invalid", "globex-demo")

    assert client.post("/api/v1/accounts", headers=eva_acme, json={"name": "Acme Write OK"}).status_code == 201
    assert client.post("/api/v1/accounts", headers=eva_globex, json={"name": "Globex Write Denied"}).status_code == 403
