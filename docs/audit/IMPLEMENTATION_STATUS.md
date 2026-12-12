# NexusOS Implementation Status Matrix

Status taxonomy: **Production-verified** | **Implemented but unverified** | **Partially implemented** | **Mock/sandbox only** | **Contract or scaffold only** | **Missing** | **Broken**.

| Area / Feature | Status | Source Evidence | Verification Evidence |
|---|---|---|---|
| **Monorepo & Docker Compose** | Implemented but unverified | `compose.yaml`, `infra/compose/init-db.sql`, `Makefile`, `scripts/dev.ps1` | Docker not installed locally; CI ran Postgres 16 + `pgvector` migrations successfully |
| **PostgreSQL Migrations `0001`–`0007` + `FORCE RLS`** | **Production-verified (CI)** | `migrations/sql/0001..0007.sql` | All 7 SQL migrations + `test_rls_postgres.py` **PASSED** on `pgvector/pgvector:pg16` in CI run `48995888513` |
| **OpenAPI Structural Drift Check** | **Production-verified (CI)** | `scripts/check_openapi_paths.py`, `packages/contracts/openapi.json` | **PASSED** in CI run `48995888513` (`73` ops; now `74` with `/ai/providers`) |
| **Browser Session (HttpOnly Cookie + CSRF)** | Implemented (CI green) | `services/api/app/core/auth.py`, `apps/web/src/lib/api.ts` | Server-side `sessions` table, CSRF header check, logout revocation **PASSED** locally & in CI |
| **Per-Tenant Webhook Signing Secrets** | Implemented (CI green) | `services/api/app/integrations/contact_center_router.py` | Tenant-scoped secrets, fail-closed (`503`) outside `local`/`test` **PASSED** |
| **Multi-Provider AI Gateway Abstraction** | Partially implemented | `services/api/app/ai/providers.py`, `GET /ai/providers` | Bedrock/OpenAI-compatible/Anthropic-compatible/Ollama discovery, circuit breakers, cost estimation; local fallback active |
| **Multi-Format RAG Extractors & PII Redaction** | Partially implemented | `services/api/app/rag/extractors.py` | Safe TXT/MD/CSV/HTML extraction + PII redaction; PDF/DOCX require optional `pypdf`/`python-docx` |
| **CRM (Accounts, Contacts, Leads, Opps, Activities)** | Implemented but unverified | `services/api/app/domains/crm/router.py`, `apps/web/src/app/crm/*` | Sync pytest passing (SQLite); frontend built cleanly in CI; Playwright E2E missing |
| **Sales (Quotes, Server Decimal Calc, Orders)** | Implemented but unverified | `services/api/app/domains/sales/router.py`, `apps/web/src/app/sales/*` | Sync pytest passing (dedupe, version check, unapproved block) |
| **Finance Draft Invoices & Double-Entry Ledger** | Implemented but unverified | `domains/finance/router.py`, `ledger_router.py` | Sync pytest passing (unbalanced `422`, immutable reversal, no negative stock) |
| **Approvals (SoD, `action_hash`, Expiry)** | Implemented but unverified | `services/api/app/policy/approvals_router.py` | Sync pytest passing (SoD `403`, hash mismatch `409`) |
| **Workflow Engine (DB State Machine + Kill Switch)** | Partially implemented | `services/api/app/domains/workflows/router.py` | Sync pytest passing (pause/resume/dedupe/kill switch) |
| **Temporal Worker Process** | Contract or scaffold only | `services/worker/workflows.py` | No running Temporal worker process or crash-restart test |
| **Visual Workflow Builder (React Flow)** | Missing | — | Scheduled for Phase 3 |
| **Support Inbox (`tickets`)** | Implemented but unverified | `services/api/app/domains/support/router.py`, `apps/web/src/app/support/inbox/page.tsx` | Sync pytest passing (isolation + CRUD) |
| **RAG Ingestion, Quarantine, ACL & Revocation** | Partially implemented | `services/api/app/rag/service.py`, `router.py` | EICAR rejection, ACL pre-filter, revocation tested; uses lexical scoring + regex injection check, not pgvector/AV daemon |
| **AI Gateway & Tool Executor** | Mock/sandbox only | `services/api/app/ai/router.py`, `policy/executor.py` | `local-extractive-grounded-v1` only; SQL/shell ban & allowlists tested; multi-LLM adapters missing |
| **Contact Centre Webhooks & Takeover** | Mock/sandbox only | `integrations/contact_center_router.py` | Static dev secret being replaced in Phase 1; mock providers only |
| **Inventory & Procurement** | Implemented but unverified | `domains/inventory/router.py` | Sync pytest passing (atomic reserve, no negative stock); UI screens missing |
| **Marketing Consent & GDPR/DPDP DSR** | Implemented but unverified | `domains/compliance/router.py` | Sync pytest passing (suppression & legal hold `409`); legal review pending |
| **Reports & Observability Endpoints** | Partially implemented | `domains/reports/router.py` | Live DB counts working; full OTel exporter/Grafana/alerting missing |
| **Playwright E2E Tests** | Missing | — | Scheduled for Phase 7 |
| **AWS Terraform** | Contract or scaffold only | `infra/terraform/main.tf` | KMS + S3 skeleton only; NOT applied |
| **Documentation (`README.md`)** | Broken *(out of date)* | `README.md` | Still describes repo as unimplemented spec pack |
