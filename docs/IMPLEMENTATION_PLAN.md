# NexusOS Implementation Plan (Pre-Implementation Analysis)

## 1. Repository Analysis
Before Phase 0 scaffolding, the repository (`c:\Users\Arun G\Downloads\NexusOS`) contained **only 24 Markdown specification files** (total ~22 KB). There was no source code, no `.git` repository, no database migrations, no tests, no Docker configuration, and no CI workflow.

**Detected Local Environment:**
- OS: Windows (PowerShell 5.1)
- Node.js: `v26.13.0` (`npm.cmd 11.20.0`; `pnpm` not installed)
- Python: `3.12.10` (`pip 25.0.1`; `uv` not installed)
- Docker / PostgreSQL / `make`: **Not installed on PATH** (recorded as an explicit verification blocker for live PostgreSQL RLS & container stack testing).

## 2. Missing Components & Architectural Conflicts

### Missing Components (All prior to Phase 0)
- Git repository initialization (`.gitignore`, `.git` left to user if desired)
- Monorepo scaffold (`apps/web/`, `services/api/`, `services/worker/`, `packages/contracts/`, `packages/ui/`, `infra/`, `migrations/`, `tests/`, `docs/`, `.github/workflows/`)
- Local infrastructure definition (`compose.yaml`, `infra/compose/init-db.sql`, `.env.example`)
- PostgreSQL migrations with `pgvector`, composite tenant FKs, RLS default deny, role separation
- FastAPI core (OIDC/dev auth, RBAC, tenant resolution, RFC 9457 errors, cursor pagination, `Idempotency-Key`, `If-Match`, correlation IDs, redacted logging, transactional outbox, audit log)
- Next.js frontend with `DESIGN_SYSTEM.md` tokens and Phase 1 screens
- Automated tests, OpenAPI contract export, and CI pipeline

### Architectural Conflicts & Resolutions (See ADRs)
1. **Root `compose.yaml` vs. `infra/compose/`** (`REPOSITORY_STRUCTURE.md`) → Root `compose.yaml` + DB init scripts under `infra/compose/` (`ADR-0001`).
2. **POSIX `Makefile` vs. Windows workstation** (`REPOSITORY_STRUCTURE.md`) → Both `Makefile` and `scripts/dev.ps1` (`ADR-0007`).
3. **PostgreSQL RLS requirement vs. no local Postgres/Docker** (`DATABASE_SCHEMA.md`, `SECURITY.md`) → Real PostgreSQL migrations & `@pytest.mark.postgres` RLS tests wired into CI; local tests run SQLite app-layer isolation tests clearly flagged as *not* verifying PostgreSQL RLS (`ADR-0002`, `ADR-0007`).
4. **OIDC requirement vs. no OIDC container in Compose** (`API_CONTRACTS.md`, `DEPLOYMENT.md`) → Standard JWKS/OIDC verifier + guarded local dev issuer disabled in production (`ADR-0003`).
5. **Immutable financial records vs. GDPR delete requests** (`DATABASE_SCHEMA.md`, `COMPLIANCE.md`) → Posted financial entries remain immutable; PII anonymisation/tombstoning respects legal holds (`ADR-0002`).
6. **Master scope vs. Phase 0–1 gate** (`ANTIGRAVITY_MASTER_PROMPT.md`, `ROADMAP.md`) → Strictly implement Phase 0 and Phase 1 only; future-phase modules stay as empty architectural boundaries with no fake UI/endpoints (`ADR-0001`, `ADR-0005`).

## 3. Phased Implementation Checklist

- [x] **Pre-Implementation:** Read all 24 specs, analyse environment, produce RTM, ADRs (0001–0007), Threat Model, and this Plan.
- [x] **Phase 0 — Foundation & Isolation** *(Implemented; Postgres RLS tests wired in CI, pending Docker/CI run)*
- [x] **Phase 1 — Identity, CRM & Audit** *(Implemented; sync unit/domain/security tests passing)*
- [x] **Phase 2 — Quotes, Orders, Draft Invoices, Approvals & Durable Workflows** *(Implemented; enquiry-to-draft-invoice, SoD, hash-binding, retry & dedupe tests passing)*
  - [x] PostgreSQL migration `migrations/sql/0002_phase2_sales_finance_workflows.sql` with `FORCE RLS`
  - [x] Sales API (`quotes`, `quote_lines`, `orders`), Finance draft invoice API (`invoices`), Approvals API (`approvals` with SoD + `action_hash` + expiry), Workflows API (`workflows`, `workflow_runs`, `step_runs` + kill switch)
  - [x] Temporal-compatible worker contract (`services/worker/workflows.py`)
  - [x] Next.js UI screens: `/sales/quotes`, `/sales/orders`, `/finance/invoices`, `/approvals`, `/automations/runs`
  - [x] Updated OpenAPI contract (`packages/contracts/openapi.json`) & Phase 2 seed (`finance_controller` persona + `enquiry-to-invoice` workflow)
  - [x] **Gate:** Enquiry-to-draft-invoice with retry, dedupe, SoD & workflow kill switch verified in `tests/integration/test_phase2_enquiry_to_invoice.py`
- [x] **Phase 3 — Support Inbox, Document Ingestion, Permission-Aware RAG & AI Gateway** *(Implemented; grounded citations, abstention, ACL isolation, revocation, EICAR quarantine, prompt-injection & tool-executor tests passing)*
  - [x] PostgreSQL migration `migrations/sql/0003_phase3_support_rag_ai.sql` (`pgvector` `vector(1536)` + `FORCE RLS`)
  - [x] Support Inbox API (`tickets`), Document Ingestion/Quarantine/ACL API (`documents`, `document_versions`, `document_acl`, `chunks`), AI Gateway (`ai/query`, `ai/runs`, `ai/tools/execute`) with deterministic `local-extractive-grounded-v1` adapter and Policy Tool Executor
  - [x] Next.js screens: `/support/inbox`, `/knowledge`, `/ai/agents`
  - [x] **Gate:** Grounded citations, honest abstention, ACL & cross-tenant isolation, revocation, EICAR rejection, prompt-injection blocking & SQL/shell tool ban verified in `tests/ai_eval/test_phase3_rag_and_ai_governance.py`
- [x] **Phase 4 — Contact Centre Adapters, Automation Studio, Reporting & Observability** *(Implemented; HMAC signed webhook, replay/dedupe rejection, human takeover & live reporting tests passing)*
  - [x] PostgreSQL migration `migrations/sql/0004_phase4_contact_center_integrations.sql` with `FORCE RLS`
  - [x] Signed webhook ingestion (`POST /webhooks/{provider}`), mock adapters (`email_sandbox`, `whatsapp_mock`, `connect_voice_mock`), conversations & human takeover, live `/reports/overview` & `/observability/metrics`
  - [x] Next.js screens: `/reports`, `/settings/integrations`
  - [x] **Gate:** Simulated omnichannel webhook flow, signature/timestamp rejection, dedupe & takeover verified in `tests/integration/test_phase4_omnichannel_and_reports.py`
- [x] **Phase 5 — Inventory, Procurement, Projects & Reviewed Finance Posting** *(Implemented; balanced double-entry journal posting, immutable reversal & atomic stock reservation invariants passing)*
  - [x] PostgreSQL migration `migrations/sql/0005_phase5_ledger_inventory_procurement.sql` with `FORCE RLS` & `REVOKE DELETE` on `journal_entries`/`journal_lines`
  - [x] Balanced ledger posting (`POST /journals`), immutable reversal (`POST /journals/{id}/reverse`), inventory reservations (`POST /inventory/{id}/reserve`), draft POs (`POST /purchase-orders`)
  - [x] **Gate:** Transactional invariants verified in `tests/integration/test_phase5_transactional_invariants.py`
- [x] **Phase 6 — HR/Payroll Boundaries, Marketing, Regional Compliance & Enterprise Deployment Skeleton** *(Implemented; marketing suppression, GDPR/DPDP DSR legal-hold & Terraform skeleton delivered — NOT deployed, pending legal/accounting/security sign-off)*
  - [x] PostgreSQL migration `migrations/sql/0006_phase6_hr_marketing_compliance.sql` with `FORCE RLS`
  - [x] Marketing consent/suppression (`POST /marketing/consents`, `GET /marketing/suppression-check`), GDPR/DPDP DSR & legal-hold enforcement (`POST /compliance/dsr`, `POST /compliance/dsr/{id}/review`)
  - [x] AWS Terraform reference skeleton (`infra/terraform/main.tf` — NOT applied)
  - [x] **Gate:** Marketing suppression, DSR legal-hold block (`409`) & cross-tenant isolation verified in `tests/integration/test_phase6_compliance_and_marketing.py`

## 4. Dependencies & Infrastructure Requirements

### Runtime Stack
- **Frontend (`apps/web`):** Next.js 15, React 19, TypeScript 5, Tailwind CSS (or CSS Modules with semantic tokens matching `DESIGN_SYSTEM.md`), `lucide-react`.
- **Backend (`services/api`):** Python 3.12, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, `psycopg[binary]`, `PyJWT` (+ `cryptography` for RS256/ES256 JWKS), `httpx`.
- **Local Infrastructure (`compose.yaml`):**
  - PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16`)
  - Redis 7 (`redis:7-alpine`)
  - Temporal Server (`temporalio/auto-setup`) *(used starting Phase 2)*
  - MinIO S3-compatible storage (`minio/minio`) *(used starting Phase 3)*
- **Dev/Test Tooling:** `pytest`, `pytest-asyncio`, `ruff`, `mypy`, `pip-audit`.
- **Optional AWS Production Mapping (Phase 6):** ECS/Fargate, RDS PostgreSQL, ElastiCache, S3, KMS, Secrets Manager, ALB/WAF, CloudWatch, Bedrock, Connect/Lex.
