# Functional Gap Matrix

| Domain | Implemented & Tested (API/DB) | Remaining Gaps | Priority |
|---|---|---|---|
| **Identity & Sessions** | OIDC JWKS verifier, `HttpOnly` cookie sessions (`0007`), CSRF, logout revocation, RBAC, tenant switch | Live IdP PKCE browser redirect flow; Redis-backed session/rate-limit store | P1 |
| **CRM** | Accounts, contacts, deduplicated leads, opportunities, stage history, activities, cursor pagination | Lead scoring, tasks/reminders, CSV import/export, account/contact/opp detail pages | P1 |
| **Sales** | Multi-line quotes (server `Decimal`), pricing/discount tiers (`pricing.py`), approval binding, idempotent orders | Product catalogue table, PDF quote generation, quote expiry column in router, credit notes | P1 |
| **Finance** | Draft invoices, balanced double-entry journals (`0005`), immutable reversals | Chart of accounts, vendor bills, payment tracking, invoice posting approval UI | P1 |
| **Inventory & Procurement** | SKUs, atomic reservation (no negative stock), draft POs | Warehouses/locations, stock movements, goods receipt, 3-way match, UI screens | P2 |
| **Projects & HR** | Compliance DSR + legal hold (`0006`) | Projects/tasks/timesheets module; segregated HR employee/leave/onboarding module | P3 |
| **Workflows** | Versioned recipes, DB state machine, kill switch, DAG validator (`POST /workflows/validate`) | Live Temporal worker process + crash-restart test + React Flow builder UI | P1 |
| **RAG & AI Gateway** | Quarantine scan (EICAR/PE), safe TXT/MD/CSV/HTML extractors, PII redaction, ACL pre-filter, revocation, RRF helpers, provider registry + circuit breakers, deterministic tool executor | Live `pgvector` `<=>` search, S3/MinIO uploads, ClamAV daemon, PDF/DOCX optional deps, live LLM HTTP adapters | P2 |
| **Contact Centre** | Per-tenant HMAC webhooks, replay guard, dedupe, conversations, takeover | Outbound sends (consent-gated), SLA timers, unified agent workspace UI | P2 |
