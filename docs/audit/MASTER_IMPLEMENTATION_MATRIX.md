# Master Implementation Matrix

- **Audited HEAD:** `c90004c` (CI `48997870760` **PASSED** 52s; Docs CI `48997870774` **PASSED** 17s)
- **Developer:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)

| Feature | Current State | Source Files | Missing Work | Priority | Acceptance Test |
|---|---|---|---|---|---|
| PostgreSQL 16 + `pgvector` Migrations `0001`–`0007` & `FORCE RLS` | **Verified working** (CI) | `migrations/sql/0001..0007.sql` | Forward-only rollback/upgrade docs | P1 | `test_rls_postgres.py` (CI green) |
| Server-Side Sessions, `HttpOnly` Cookies, CSRF, Logout Revocation | **Verified working** | `core/auth.py`, `domains/identity/router.py`, `apps/web/src/lib/api.ts` | Live browser E2E cookie test | P1 | `test_phase1_hardening_sessions.py` |
| OIDC PKCE Helpers (`S256`, `state`, `nonce`) | **Verified working** | `core/oidc_pkce.py` | Live IdP E2E verification | P0/P1 | `test_oidc_pkce.py` |
| OIDC Browser Login & Callback Endpoints | **Implementing now** | `core/config.py`, `domains/identity/router.py` | Live external IdP test | P0/P1 | `test_oidc_callback_flow.py` |
| Per-Tenant Webhook HMAC Signing & Replay Guard | **Verified working** | `integrations/contact_center_router.py` | Secrets Manager rotation | P1 | `test_phase4_omnichannel_and_reports.py` |
| SSRF Guard + DNS Check + Safe HTTP Client | **Verified working** | `core/ssrf.py` | Wire into all outbound connectors | P1 | `test_ssrf_guard.py` |
| Rate Limiting (Sliding Window) | **Partially implemented** | `core/rate_limit.py` | Redis-backed distributed backend | P1 | `test_rate_limit.py` |
| CRM (Accounts, Contacts, Leads, Opps, Activities) | **Verified working** (API/basic UI) | `domains/crm/*`, `apps/web/src/app/crm/*` | Detail pages, tasks, CSV import/export, lead scoring | P1 | `test_domain_sync.py` |
| Sales (Quotes, Pricing/Discounts, Orders) | **Verified working** (API/basic UI) | `domains/sales/*`, `apps/web/src/app/sales/*` | Catalogue UI, quote PDF, expiry wired in router | P1 | `test_phase2_enquiry_to_invoice.py`, `test_sales_pricing.py` |
| Finance (Draft Invoices, Balanced Ledger, Reversals) | **Verified working** (API) | `domains/finance/*` | GL/Payments/AR/AP UI workspaces | P1 | `test_phase5_transactional_invariants.py` |
| Approvals (`R2`/`R3`, `action_hash`, SoD, Expiry) | **Verified working** | `policy/approvals_router.py` | Dual-control UI | P1 | `test_phase2_enquiry_to_invoice.py` |
| Workflows (State Machine, Kill Switch, DAG Validator) | **Partially implemented** | `domains/workflows/*`, `services/worker/workflows.py` | Live Temporal worker process + React Flow UI | P1 | `test_dag_validator.py`, `test_phase2_enquiry_to_invoice.py` |
| RAG Ingestion, ACL, Revocation, Extractors, RRF | **Partially implemented** | `rag/*` | Live `pgvector` `<=>` SQL queries, S3/MinIO upload, ClamAV | P2 | `test_phase3_rag_and_ai_governance.py`, `test_rag_extractors.py`, `test_hybrid_rrf.py` |
| AI Gateway (Provider Registry, Circuit Breakers, Tool Executor) | **Mock/sandbox** | `ai/*`, `policy/executor.py` | Live HTTP invocation for Bedrock/OpenAI/Anthropic/Ollama | P2 | `test_ai_providers.py`, `test_phase3_rag_and_ai_governance.py` |
| Inventory & Procurement | **Verified working** (API) | `domains/inventory/router.py` | Warehouses, 3-way match, UI screens | P2 | `test_phase5_transactional_invariants.py` |
| Projects & Segregated HR | **Missing** | — | Bounded domain APIs, migrations, UI | P3 | New suites required |
| Contact Centre Outbound & Unified Workspace | **Mock/sandbox** | `integrations/contact_center_router.py` | Unified UI, sandbox outbound adapters | P2 | `test_phase4_omnichannel_and_reports.py` |
| Compliance (Consent/Suppression, DSR Legal Hold) | **Verified working** (API) | `domains/compliance/router.py` | Admin UI, formal legal review | P2 | `test_phase6_compliance_and_marketing.py` |
| Playwright E2E & Real Screenshots | **Scaffold only** | `playwright.config.ts`, `tests/e2e/smoke.spec.ts`, `scripts/capture_screenshots.ts` | Run with Chromium installed | P3 | `npx playwright test` |
| Software Licence (`LICENSE`) | **Blocked by external decision** | — | Repository owner licence choice | Low | Owner approval |
