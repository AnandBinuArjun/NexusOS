# NexusOS Repository Audit

- **Audit Date:** 2026-12-12
- **Repository:** `https://github.com/AnandBinuArjun/NexusOS`
- **Audited Commit:** `8722007` (`main`)
- **Latest CI Run Evidence:**
  - Run `48994888613`: `Web Lint, Typecheck & Build` **PASSED** (1m); `API Lint, Typecheck, Migrations, RLS & Tests` failed at `Ruff lint`.
  - Run `48995260414`: `Ruff lint` **PASSED**; `Initialize DB roles & run SQL migrations` (`0001`–`0006` on `pgvector/pgvector:pg16`) **PASSED**; `Verify OpenAPI contract has no drift` failed due to Pydantic `2.14.4` (local) vs `2.10.4` (CI) emitting `"additionalProperties": true`.

## 1. Inspected Scope
- `apps/web/` (Next.js 15 App Router, 14 pages, `AppShell.tsx`, `lib/api.ts`, `globals.css`)
- `services/api/app/` (FastAPI modular monolith: `core`, `db`, `audit`, `policy`, `rag`, `ai`, `integrations`, `domains/{identity,crm,sales,finance,support,workflows,reports,inventory,compliance}`)
- `services/worker/` (`README.md`, `workflows.py`)
- `migrations/sql/` (`0001` through `0006`)
- `packages/contracts/openapi.json`
- `infra/` (`compose/init-db.sql`, `terraform/main.tf`, `terraform/README.md`)
- `tests/` (`unit`, `integration`, `security`, `ai_eval`)
- `.github/workflows/ci.yml`, `compose.yaml`, `Makefile`, `scripts/`

## 2. Executive Summary
NexusOS has a **real, clean, modular-monolith codebase** covering core Identity, CRM, Sales (quotes/orders), Finance (draft invoices + balanced double-entry ledger), Approvals (SoD + `action_hash`), Workflows (versioned state machine + kill switch), Support Inbox, RAG ingestion/ACL/revocation, AI Gateway (local deterministic adapter + policy tool executor), Omnichannel Webhook ingestion, Reports, Inventory/Procurement, and Compliance DSR/Consent controls.

**Critical Hardening Gaps Identified Before Pilot/Production:**
1. **Browser Auth Storage (HIGH):** `apps/web/src/lib/api.ts` stores JWT bearer tokens in `localStorage` (`nexusos_token`), exposing sessions to XSS. Must move to `HttpOnly`, `SameSite`, `Secure` server-side session cookies with CSRF protection.
2. **Global Static Webhook Secret (HIGH):** `contact_center_router.py` uses a single hardcoded `MOCK_WEBHOOK_SIGNING_SECRET` across all tenants. Must resolve per-tenant secrets and fail closed in production.
3. **README Drift (LOW):** `README.md` still states *"This is a design specification, not implemented software."*
4. **OpenAPI Drift Check (MEDIUM):** Local Pydantic `2.14.4` vs CI `2.10.4` causes false-positive OpenAPI JSON diffs, blocking CI before `pytest` (and `test_rls_postgres.py`) can execute!
5. **CI Security Gates & AI Eval (MEDIUM):** `ci.yml` runs `pip-audit ... || true` and does not yet explicitly execute `tests/ai_eval/` or generate an SBOM / secret scan.
6. **Temporal Execution (MEDIUM):** `services/worker/workflows.py` defines durable step/retry specs; a live Temporal worker process is not yet wired.
7. **RAG Vector Search (MEDIUM):** `migrations/sql/0003` creates `embedding vector(1536)` on PostgreSQL, while local retrieval (`rag/service.py`) uses deterministic lexical scoring only.
8. **Multi-Provider AI Gateway (MEDIUM):** Only `local-extractive-grounded-v1` is implemented; Bedrock/OpenAI-compatible/Anthropic-compatible/Ollama adapters are not yet implemented.
