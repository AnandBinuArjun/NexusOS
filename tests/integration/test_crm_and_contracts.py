from __future__ import annotations

from conftest import auth_headers


def test_lead_deduplication_and_idempotency_key(test_db_and_client):
    client, _session, _ids = test_db_and_client
    headers = auth_headers("dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")

    payload = {
        "source": "web_form",
        "contact_email": "Unique.Lead@Example.Com",
        "contact_name": "Sam Reed",
        "company_name": "Reed Systems",
        "intent": "Evaluate CRM + ERP",
    }
    r1 = client.post("/api/v1/leads", headers={**headers, "Idempotency-Key": "lead-key-1"}, json=payload)
    assert r1.status_code == 201
    lead_id = r1.json()["id"]
    assert r1.json()["deduplicated"] is False

    # Exact idempotency replay returns same response.
    r2 = client.post("/api/v1/leads", headers={**headers, "Idempotency-Key": "lead-key-1"}, json=payload)
    assert r2.status_code == 201
    assert r2.json()["id"] == lead_id

    # Same idempotency key with different payload returns 409 Conflict.
    r_conflict = client.post(
        "/api/v1/leads",
        headers={**headers, "Idempotency-Key": "lead-key-1"},
        json={**payload, "contact_name": "Different Person"},
    )
    assert r_conflict.status_code == 409

    # Different idempotency key with same email deduplicates cleanly (200, deduplicated=True).
    r_dup = client.post("/api/v1/leads", headers={**headers, "Idempotency-Key": "lead-key-2"}, json=payload)
    assert r_dup.status_code == 200
    assert r_dup.json()["id"] == lead_id
    assert r_dup.json()["deduplicated"] is True


def test_opportunity_stage_history_if_match_and_audit_outbox(test_db_and_client):
    client, _session, _ids = test_db_and_client
    admin_h = auth_headers("dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")

    create_resp = client.post(
        "/api/v1/opportunities",
        headers={**admin_h, "Idempotency-Key": "opp-key-1"},
        json={
            "title": "Enterprise Rollout",
            "stage": "qualification",
            "amount": "12345.6700",
            "currency": "GBP",
            "reason": "Initial qualification",
        },
    )
    assert create_resp.status_code == 201
    opp = create_resp.json()
    assert opp["version"] == 1
    assert opp["amount"] == "12345.6700"

    # Wrong If-Match returns 409 Conflict.
    stale = client.patch(
        f"/api/v1/opportunities/{opp['id']}",
        headers={**admin_h, "If-Match": '"99"'},
        json={"stage": "discovery"},
    )
    assert stale.status_code == 409

    # Correct If-Match advances stage and records history + audit + outbox.
    updated = client.patch(
        f"/api/v1/opportunities/{opp['id']}",
        headers={**admin_h, "If-Match": '"1"'},
        json={"stage": "discovery", "reason": "Discovery call scheduled"},
    )
    assert updated.status_code == 200
    assert updated.json()["version"] == 2
    assert updated.json()["stage"] == "discovery"

    history = client.get(f"/api/v1/opportunities/{opp['id']}/history", headers=admin_h).json()
    assert len(history) == 2
    assert history[0]["from_stage"] == "qualification"
    assert history[0]["to_stage"] == "discovery"

    audits = client.get("/api/v1/audit?resource_type=opportunity", headers=admin_h).json()
    actions = {a["action"] for a in audits}
    assert "opportunity.created" in actions
    assert "opportunity.stage_changed" in actions

    outbox = client.get("/api/v1/audit/outbox", headers=admin_h).json()
    event_types = {e["event_type"] for e in outbox}
    assert "opportunity.created" in event_types
    assert "opportunity.stage_changed" in event_types
