# API Coverage Matrix

Authoritative endpoint inventory is auto-generated from `packages/contracts/openapi.json` into [docs/API_REFERENCE.md](../API_REFERENCE.md) (**75 operations across 16 groups**).

| Group | Operations Verified | Auth / Isolation | Automated Test Suite |
|---|---|---|---|
| System (`/healthz`, `/readyz`) | 2 | Public probes | CI startup |
| Identity (`/auth/*`, `/tenants*`, `/roles`) | 7 | Cookie/CSRF or Bearer | `test_phase1_hardening_sessions.py`, `test_domain_sync.py` |
| CRM (`/dashboard/summary`, `/accounts*`, `/contacts`, `/leads*`, `/opportunities*`, `/activities`) | 15 | `crm:read`/`write` + `tenant_id` | `test_domain_sync.py` |
| Sales (`/quotes*`, `/orders*`) | 7 | `sales:read`/`write` + `tenant_id` | `test_phase2_enquiry_to_invoice.py` |
| Finance & Ledger (`/invoices*`, `/journals*`) | 6 | `finance:read`/`draft`/`post` | `test_phase2_enquiry_to_invoice.py`, `test_phase5_transactional_invariants.py` |
| Approvals (`/approvals*`) | 2 | `approvals:read`/`decide` + SoD | `test_phase2_enquiry_to_invoice.py` |
| Workflows (`/workflows*`, `/runs*`) | 6 | `workflows:read`/`run`/`manage` | `test_phase2_enquiry_to_invoice.py`, `test_dag_validator.py` |
| Support (`/tickets*`) | 4 | `support:read`/`write` | `test_phase3_rag_and_ai_governance.py` |
| Knowledge & RAG (`/documents*`) | 3 | `rag:read`/`write`/`manage` + ACL | `test_phase3_rag_and_ai_governance.py` |
| AI Gateway (`/ai/*`) | 4 | `ai:query`, `ai:runs:read` + policy | `test_phase3_rag_and_ai_governance.py`, `test_ai_providers.py` |
| Contact Centre & Integrations (`/webhooks/*`, `/conversations*`, `/integrations`) | 5 | HMAC + `contact_center:*` | `test_phase4_omnichannel_and_reports.py` |
| Inventory & Procurement (`/inventory*`, `/purchase-orders`) | 3 | `inventory:write`, `procurement:write` | `test_phase5_transactional_invariants.py` |
| Compliance & Marketing (`/marketing/*`, `/compliance/*`) | 4 | `compliance:write` | `test_phase6_compliance_and_marketing.py` |
| Reports & Observability (`/reports/overview`, `/observability/metrics`) | 2 | `reports:read`, `audit:read` | `test_phase4_omnichannel_and_reports.py` |
| Audit (`/audit`, `/audit/outbox`) | 2 | `audit:read` | `test_domain_sync.py`, `test_rls_postgres.py` (CI) |
