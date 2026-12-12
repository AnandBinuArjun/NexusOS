# Requirements Traceability Matrix (RTM)

Maps all 24 specification files in the NexusOS repository to implementation phases, key artefacts, verification tests, and current status.

| Spec File | Core Requirements Summary | Target Phase | Key Artefacts / Modules | Verification | Status |
|---|---|---|---|---|---|
| `README.md` | Tech stack defaults, synthetic demo data only | 0 | `compose.yaml`, `services/api/app/seed.py` | Bootstrap & seed | Planned (P0–P1) |
| `AGENTS.md` | Repo rules, ADRs, no secrets/fake tests, vertical slices | All | `docs/adr/*`, `THREAT_MODEL.md`, CI | Review & test logs | Active |
| `ANTIGRAVITY_MASTER_PROMPT.md` | Gap matrix, ADRs, threat model, phase plan, P0+P1 only | 0–1 | `docs/*`, P0–P1 implementation | Gate report | Active |
| `PRD.md` | Personas, MVP scope, outcomes (targets only) | 1–3 | Identity/CRM/Sales/Support/Audit | E2E journeys | P1 in progress |
| `ARCHITECTURE.md` | Modular monolith, FastAPI, Next.js, Postgres, outbox, Temporal | 0–4 | `services/api`, `apps/web`, `compose.yaml` | Health & contract tests | P0 in progress |
| `REPOSITORY_STRUCTURE.md` | Directory layout, root files, commands | 0 | Full scaffold, `Makefile`, `scripts/dev.ps1` | Layout inspection | P0 in progress |
| `DATABASE_SCHEMA.md` | UUID, `tenant_id`, composite FK, RLS, `numeric(19,4)`, roles | 0–5 | `migrations/`, `services/api/app/db/` | RLS tests (CI/Docker) | P0–P1 in progress |
| `API_CONTRACTS.md` | REST `/api/v1`, RFC 9457, cursor, `Idempotency-Key`, `If-Match`, OpenAPI | 1–4 | `services/api/app/api/`, `packages/contracts/openapi.json` | Schema & API tests | P1 in progress |
| `DOMAIN_MODULES.md` | Strict write ownership across 13 domain modules | 1–6 | `services/api/app/domains/*` | Module boundary review | P1 CRM active |
| `AI_AGENTS.md` | 9 specialised agents, allowlists, structured actions | 3–6 | `services/api/app/ai/` (boundary only in P0) | Phase 3 eval | Future (P3+) |
| `AI_GOVERNANCE.md` | Risk tiers R0–R3, approval hashes, dual control, kill switch | 2–3 | `services/api/app/policy/tiers.py` (enums in P0) | Policy unit tests | P0 types only |
| `RAG_ARCHITECTURE.md` | Quarantine, scan, chunk, pgvector, ACL pre-filter, citations | 3 | `services/api/app/rag/` (boundary only in P0) | Phase 3 eval | Future (P3) |
| `AUTOMATION_ENGINE.md` | Visual DAG builder, Temporal execution, recipes | 2, 4 | `services/worker/` (boundary only in P0) | Phase 2–4 tests | Future (P2, P4) |
| `COMPLIANCE.md` | GDPR/DPDP readiness, DSR, legal hold, retention | 6 | `docs/adr/ADR-0002`, retention fields | Legal review | Future (P6) |
| `CONTACT_CENTER.md` | Web chat, email, WhatsApp, Connect/Lex adapters | 4 | `services/api/app/integrations/` | Phase 4 tests | Future (P4) |
| `DEPLOYMENT.md` | Docker Compose, AWS Fargate/RDS/KMS option, RPO/RTO | 0, 6 | `compose.yaml`, `infra/` | Restore drill | P0 Compose |
| `DESIGN_SYSTEM.md` | Light enterprise palette (`#F8FAFC`, `#1D4ED8`, etc.), WCAG | 1 | `apps/web/src/app/globals.css`, UI components | Build & a11y checks | P1 in progress |
| `EVENTS.md` | Event envelope, outbox, inbox dedupe, DLQ | 0–2 | `outbox` & `inbox_dedup` tables + helper | Outbox tests | P0–P1 in progress |
| `INTEGRATIONS.md` | Adapter interface, encrypted creds, mock defaults | 2–4 | `services/api/app/integrations/` | Adapter contract tests | Future (P2+) |
| `OBSERVABILITY.md` | OTel correlation IDs, redacted logs, metrics, SLOs | 0–4 | `services/api/app/core/logging.py`, middleware | Log redaction tests | P1 baseline |
| `ROADMAP.md` | Phases 0–6 with strict gates | All | `docs/IMPLEMENTATION_PLAN.md` | Phase gates | P0–P1 active |
| `SECURITY.md` | Threat model, OIDC, RBAC/ABAC, audit, SAST/SBOM | 0–6 | `THREAT_MODEL.md`, auth/RBAC/audit | Security tests & CI | P0–P1 active |
| `TESTING.md` | Unit, integration (RLS), API, E2E, security, AI eval | 0–6 | `tests/*`, `.github/workflows/ci.yml` | Automated runs | P0–P1 active |
| `UI_UX.md` | Full screen inventory, role-scoped dashboard, states | 1–6 | `apps/web/src/app/*` | Playwright / manual | P1 screens |
