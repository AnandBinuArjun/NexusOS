<p align="center">
  <img src="docs/assets/branding/nexusos-banner.svg" alt="NexusOS — One Platform. Connected Intelligence. Governed Automation." width="100%"/>
</p>

<h1 align="center">NexusOS</h1>

<p align="center">
  <strong>AI-Native Enterprise ERP, CRM, Contact Centre and Intelligent Business Automation Platform</strong><br/>
  <em>One Platform. Connected Intelligence. Governed Automation.</em>
</p>

<p align="center">
  <a href="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/ci.yml"><img src="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/ci.yml/badge.svg" alt="NexusOS CI"/></a>
  <a href="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/e2e.yml"><img src="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/e2e.yml/badge.svg" alt="NexusOS Browser E2E"/></a>
  <a href="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/docs.yml"><img src="https://github.com/AnandBinuArjun/NexusOS/actions/workflows/docs.yml/badge.svg" alt="Documentation Checks"/></a>
  <img src="https://img.shields.io/badge/Python-3.12-2563EB?logo=python&logoColor=white" alt="Python 3.12"/>
  <img src="https://img.shields.io/badge/FastAPI-0.115+-0F766E?logo=fastapi&logoColor=white" alt="FastAPI"/>
  <img src="https://img.shields.io/badge/Next.js-15.5.29-0F172A?logo=nextdotjs&logoColor=white" alt="Next.js 15.5.29"/>
  <img src="https://img.shields.io/badge/React-19-2563EB?logo=react&logoColor=white" alt="React 19"/>
  <img src="https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white" alt="TypeScript 5.7"/>
  <img src="https://img.shields.io/badge/PostgreSQL-16%20+%20pgvector-336791?logo=postgresql&logoColor=white" alt="PostgreSQL 16 + pgvector"/>
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker Compose"/>
  <img src="https://img.shields.io/badge/OpenAPI-103%20ops-6BA539?logo=openapiinitiative&logoColor=white" alt="OpenAPI 103 operations"/>
  <img src="https://img.shields.io/badge/Licence-Not%20Yet%20Assigned-D97706" alt="Licence Not Yet Assigned"/>
  <a href="https://github.com/AnandBinuArjun/NexusOS/issues"><img src="https://img.shields.io/github/issues/AnandBinuArjun/NexusOS" alt="GitHub Issues"/></a>
  <a href="https://github.com/AnandBinuArjun/NexusOS/pulls"><img src="https://img.shields.io/github/issues-pr/AnandBinuArjun/NexusOS" alt="GitHub Pull Requests"/></a>
  <a href="https://github.com/AnandBinuArjun/NexusOS/commits/main"><img src="https://img.shields.io/github/last-commit/AnandBinuArjun/NexusOS" alt="Last Commit"/></a>
</p>

<p align="center">
  <a href="#product-overview">Overview</a> ·
  <a href="#product-capabilities">Capabilities</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#ai-and-rag">AI &amp; RAG</a> ·
  <a href="#workflow-automation">Automation</a> ·
  <a href="#security-architecture">Security</a> ·
  <a href="#technology-stack">Stack</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#documentation">Documentation</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="#developer">Developer</a>
</p>

---

## Product Overview

**NexusOS** is a multi-tenant Business Operating System engineered as a **modular monolith** combining ERP, CRM, omnichannel customer support, permission-aware enterprise RAG, governed AI agents, and versioned business automation inside a single auditable platform.

Unlike standalone CRMs, conventional ERPs, or ungoverned AI chatbots, NexusOS connects every operational step from initial customer enquiry through sales quotation, approval, order acceptance, draft invoicing, double-entry ledger posting, and immutable audit logging — while enforcing **deterministic policy validation, human approvals (`R0`–`R3`), segregation of duties, and PostgreSQL Row-Level Security (`FORCE RLS`)**.

> **Transparency Notice:** NexusOS is actively developed engineering software, **not yet certified for regulated production workloads**. Every status label in this README reflects verified repository and CI evidence rather than marketing claims. No licence file is currently assigned (see [Licence Status](#licence-status)).

---

## Why NexusOS & Key Differentiators

| Capability | Conventional ERP / CRM | Generic AI Chatbot | NexusOS |
|---|---|---|---|
| **Tenant Isolation** | Application-level filters only | Shared vector index risk | Application scoping **plus** PostgreSQL `FORCE RLS` & non-owner `NOBYPASSRLS` role |
| **AI Action Safety** | N/A | Prompt-based guardrails | Deterministic Policy & Tool Executor; SQL/shell tools permanently banned |
| **High-Risk Approvals** | Manual emails | None | Bound SHA-256 `action_hash`, resource version, expiry & segregation of duties |
| **Enterprise RAG** | Keyword search | Unfiltered chunk retrieval | Quarantine scan, ACL pre-filtering, revocation versioning & honest abstention |
| **Financial Integrity** | Mutable tables | Not supported | Exact `Decimal` `numeric(19,4)`, balanced per-currency checks & immutable reversals |

---

## Product Capabilities

Evidence-based implementation matrix reflecting commit history and GitHub Actions CI (`ci.yml`):

| Module | Description | Status | Documentation |
|---|---|---|---|
| **CRM** | Accounts, contacts, deduplicated leads, opportunities, stage history, activities | Implemented and verified (CI + unit/sync) | [DOMAIN_MODULES.md](DOMAIN_MODULES.md) |
| **Sales** | Multi-line quotes (server `Decimal` calc), discount tiers, orders, idempotent acceptance | Implemented and verified (CI + unit/sync) | [DOMAIN_MODULES.md](DOMAIN_MODULES.md) |
| **Finance** | Draft invoices, balanced double-entry journals, immutable reversals | Implemented and verified (CI + unit/sync) | [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) |
| **Inventory** | SKUs & atomic stock reservations preventing negative available stock (`/inventory`) | Implemented and verified (API + UI) | [DOMAIN_MODULES.md](DOMAIN_MODULES.md) |
| **Procurement** | Draft supplier purchase orders (`/inventory`) | Partially implemented (API + UI) | [DOMAIN_MODULES.md](DOMAIN_MODULES.md) |
| **Projects** | Projects & task tracking linked to CRM accounts (`/projects`) | Implemented (API + UI) | [DOMAIN_MODULES.md](DOMAIN_MODULES.md) |
| **HR & Leave** | Segregated employee directory & leave approvals (`/hr`; payroll disabled) | Implemented (API + UI; payroll disabled) | [COMPLIANCE.md](COMPLIANCE.md) |
| **Contact Centre** | Per-tenant HMAC webhooks, replay guard, dedupe, conversations, human takeover | Sandbox integration | [CONTACT_CENTER.md](CONTACT_CENTER.md) |
| **Knowledge Base** | Quarantine scan (EICAR/PE), safe extractors (TXT/MD/CSV/HTML), ACLs, revocation | Partially implemented | [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) |
| **AI Gateway** | Provider registry (Bedrock, OpenAI, Anthropic, Ollama, local fallback), circuit breakers | Partially implemented | [AI_AGENTS.md](AI_AGENTS.md) |
| **RAG** | ACL pre-filtered retrieval, citations, abstention, prompt-injection scan, RRF helpers | Partially implemented | [RAG_ARCHITECTURE.md](RAG_ARCHITECTURE.md) |
| **Automation** | Versioned recipes, DB state machine, kill switch, DAG validator (`POST /workflows/validate`) | Partially implemented (Temporal worker planned) | [AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md) |
| **Approvals** | Bound `R2`/`R3` approvals, SHA-256 `action_hash`, SoD enforcement, expiry | Implemented and verified | [AI_GOVERNANCE.md](AI_GOVERNANCE.md) |
| **Compliance** | Marketing consent/suppression & GDPR/DPDP DSR with legal-hold blocking (`/compliance`) | Implemented (API + UI; readiness only) | [COMPLIANCE.md](COMPLIANCE.md) |
| **Analytics** | Tenant-scoped live reporting overview & observability counters | Partially implemented | [OBSERVABILITY.md](OBSERVABILITY.md) |
| **Onboarding & Teams** | Public landing (`/`), `/signup`, `/auth/callback`, 3-step `/onboarding`, email-bound single-use invitations, member roles, quotas & lifecycle | Implemented (RS256 local IdP + Playwright E2E CI) | [STAGING_OIDC_AND_INFRA_GUIDE.md](docs/STAGING_OIDC_AND_INFRA_GUIDE.md) |
| **Security** | `HttpOnly` cookie sessions, CSRF, CSP/HSTS, fail-closed `staging`/`production` guards, bearer MFA check, rate limiter, SSRF guard, `FORCE RLS` (`0001`–`0010`) | Implemented and verified (CI Postgres + E2E) | [SECURITY.md](SECURITY.md) |

---

## Screenshots

Real 1440×900 screenshots captured from the live running NexusOS application (synthetic demo data only — see [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md) for the full 15-screen gallery and reproducible capture script [`scripts/capture_screenshots.py`](scripts/capture_screenshots.py)):

| Sign In (Local Dev Personas) | Enterprise Dashboard (Live Tenant Metrics) |
|---|---|
| ![NexusOS Sign In](docs/assets/screenshots/authentication/login.png) | ![NexusOS Dashboard](docs/assets/screenshots/dashboard/dashboard.png) |

| CRM Leads (Deduplication & Filters) | Sales Pipeline (Decimal & `If-Match`) |
|---|---|
| ![NexusOS CRM Leads](docs/assets/screenshots/crm/leads.png) | ![NexusOS Pipeline](docs/assets/screenshots/crm/pipeline.png) |

| Knowledge Base & ACLs | AI Gateway & Grounded Q&A |
|---|---|
| ![NexusOS Knowledge Base](docs/assets/screenshots/knowledge/knowledge.png) | ![NexusOS AI Gateway](docs/assets/screenshots/ai/ai-gateway.png) |

| Workflow Runs & Kill Switch | Immutable Audit Log |
|---|---|
| ![NexusOS Workflow Runs](docs/assets/screenshots/automation/workflow-runs.png) | ![NexusOS Audit Log](docs/assets/screenshots/security/audit.png) |

Browse all 15 captured screens in **[docs/SCREENSHOTS.md](docs/SCREENSHOTS.md)**.

---

## Architecture

### High-Level System Architecture

```mermaid
flowchart TD
  U["Enterprise Users (Web / API / Webhooks)"] --> WEB["Next.js 15 Frontend (apps/web)"]
  U --> API["FastAPI Modular Monolith (services/api)"]
  WEB -->|"HttpOnly Cookie + X-CSRF-Token"| API
  API --> AUTH["OIDC / Session Auth + RBAC"]
  AUTH --> DOM["Domain Modules (CRM, Sales, Finance, Support, Inventory, Compliance)"]
  AUTH --> AI["AI Gateway & Multi-Provider Registry"]
  AI --> POL["Deterministic Policy & Tool Executor (R0-R3)"]
  POL --> DOM
  DOM --> DB[("PostgreSQL 16 + pgvector (FORCE RLS)")]
  DOM --> OUT["Transactional Outbox & Immutable Audit"]
  OUT -.->|"Phase 3 live worker target"| TMP["Temporal Worker (services/worker)"]
  AI --> RAG["RAG Pipeline (Quarantine, ACL Pre-Filter, Hybrid RRF)"]
  RAG --> DB
  API --> RED[("Redis 7 (Compose target)")]
  API --> S3[("MinIO / S3 (Compose target)")]
```

Full diagram sources live under [`docs/assets/diagrams/`](docs/assets/diagrams/) (`system-architecture.mmd`, `application-architecture.mmd`, `database-architecture.mmd`, `ai-agent-architecture.mmd`, `rag-pipeline.mmd`, `workflow-engine.mmd`, `security-architecture.mmd`, `tenant-isolation.mmd`, `deployment-architecture.mmd`).

---

## Business Process Flowchart

```mermaid
flowchart TD
  A["Customer Enquiry / Lead"] --> B["Deduplicated CRM Lead"]
  B --> C["Opportunity + Stage History"]
  C --> D["Multi-Line Quote (Server Decimal Totals)"]
  D --> E["Submit for Approval (R2 + SHA-256 action_hash)"]
  E --> F{"Human Approval (SoD Enforced)"}
  F -->|"Rejected / Invalidated"| G["Blocked (403/409)"]
  F -->|"Approved"| H["Customer Acceptance + Evidence"]
  H --> I["Idempotent Sales Order"]
  I --> J["Idempotent Draft Invoice"]
  J --> K["Balanced Double-Entry Journal / Reversal"]
  K --> L["Audit Events & Transactional Outbox"]
```

---

## AI and RAG

- **Multi-Provider Gateway (`services/api/app/ai/providers.py`):** Independently optional adapters for **Amazon Bedrock**, **OpenAI-compatible APIs**, **Anthropic-compatible APIs**, and **Ollama**, with circuit breakers, cost estimation, and safe fallback to `local-extractive-grounded-v1`.
- **Permission-Aware RAG (`services/api/app/rag/`):** Quarantine scan (EICAR/PE markers), safe extraction (`TXT`, `MD`, `CSV`, `HTML` stripping `<script>`/`<style>`), PII redaction helper, `acl_version` pre-filtering **before** ranking, hybrid cosine/RRF helpers, prompt-injection detection, citations (`doc`/`version`/`page`), and honest abstention.
- **Deterministic Tool Executor (`services/api/app/policy/executor.py`):** Per-agent allowlists, permanent ban on SQL/shell/exec/eval tools, RBAC checks, and mandatory human approval gates for `R2`/`R3`.

---

## Workflow Automation

- Versioned recipes persisted in `workflows` and `workflow_versions`, with `workflow_runs` and `step_runs` tracking execution history.
- Idempotent triggers, `waiting_approval` pause/resume on bound approval decisions, and per-workflow emergency kill switches (`POST /api/v1/workflows/{id}/toggle`).
- Deterministic DAG validator (`POST /api/v1/workflows/validate`) rejecting cycles, dangling edges, missing triggers, and `R2`/`R3` nodes lacking human approval.

---

## Security Architecture

- **Authentication & Sessions:** `HttpOnly`, `SameSite=Lax`, `Secure` (production) server-side sessions (`0007`), `X-CSRF-Token` double-submit verification on mutations, immediate logout revocation, and OIDC JWKS verification for production.
- **Tenant Isolation:** Verified active membership lookup, transaction-local `set_config('app.current_tenant_id', tid, true)`, composite `(tenant_id, id)` foreign keys, default-deny `FORCE ROW LEVEL SECURITY`, and non-owner `NOBYPASSRLS` application role.
- **API & App Hardening:** RFC 9457 error responses, `Idempotency-Key`, `If-Match` optimistic locking, per-tenant HMAC-SHA256 webhooks with 300s replay guard, sliding-window rate limiter (`429` + `Retry-After`), SSRF outbound URL guard (`T-15`), security headers (`X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `X-Content-Type-Options: nosniff`), and redacted structured logs.
- **Immutable Audit:** `audit_events` and `journal_lines` revoke `DELETE`/`TRUNCATE` from `nexusos_app`.

See [SECURITY.md](SECURITY.md) and [docs/security/THREAT_MODEL.md](docs/security/THREAT_MODEL.md).

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | Next.js `15.5.29` (32 static routes), React `19.0.0`, TypeScript `5.7.3`, Lucide React `0.469.0`, CSS semantic design tokens |
| **Backend** | Python `3.12`, FastAPI `0.115.6`, Pydantic `2.10.4`+, SQLAlchemy `2.0.36`+, `psycopg[binary]`, `PyJWT 2.15.0`, `cryptography 50.0.2`, `email-validator` |
| **Data & Storage** | PostgreSQL 16 + `pgvector` (10 ordered migrations `0001`–`0010`, `FORCE RLS`), Redis 7 (Compose), MinIO S3-compatible storage (Compose) |
| **Workflows** | Temporal-compatible workflow contract (`services/worker/workflows.py`) + PostgreSQL state machine |
| **Infrastructure & CI** | Docker Compose, GitHub Actions (`ci.yml`, `e2e.yml`, `docs.yml`), Dependabot, Terraform AWS staging/prod skeleton (not applied) |
| **Testing** | `pytest`, `ruff`, `pip-audit` (strict gate), `npm audit` (critical gate), Playwright E2E CI (`smoke.spec.ts`, `onboarding.spec.ts`) |

---

## Quick Start

Full multi-OS setup instructions are in [docs/QUICK_START.md](docs/QUICK_START.md).

```powershell
# Clone
git clone https://github.com/AnandBinuArjun/NexusOS.git
cd NexusOS

# Run all local Python tests (SQLite app-layer mode)
python -m pytest tests/unit tests/integration tests/security tests/ai_eval -m "not postgres" -v

# Check OpenAPI contract (103 operations across 18 groups)
python scripts/check_openapi_paths.py

# Start API & Web (Windows PowerShell)
.\scripts\dev.ps1 api
.\scripts\dev.ps1 web

# Or run full stack with PostgreSQL 16 + pgvector (requires Docker)
docker compose up --build
```

---

## Documentation

Browse the complete index at [docs/INDEX.md](docs/INDEX.md):

- **Getting Started:** [Quick Start](docs/QUICK_START.md) · [Screenshots](docs/SCREENSHOTS.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- **Architecture & Contracts:** [Architecture](ARCHITECTURE.md) · [API Reference](docs/API_REFERENCE.md) · [Database Schema](DATABASE_SCHEMA.md) · [Feature Matrix](docs/FEATURE_MATRIX.md) · [ADRs](docs/adr/ADR-0001-modular-monolith-and-repo-layout.md)
- **Release & Staging:** [Release Gate Matrix](docs/audit/FINAL_PRODUCTION_RELEASE_MATRIX.md) · [Owner Actions Required](docs/audit/OWNER_ACTIONS_REQUIRED.md) · [Staging OIDC & Infra Guide](docs/STAGING_OIDC_AND_INFRA_GUIDE.md) · [Release Blockers](docs/audit/RELEASE_BLOCKERS.md)
- **Audit & Operations:** [Repository Audit](docs/audit/REPOSITORY_AUDIT.md) · [Implementation Status](docs/audit/IMPLEMENTATION_STATUS.md) · [Threat Model](docs/security/THREAT_MODEL.md) · [Backup & Restore](docs/runbooks/BACKUP_AND_RESTORE.md) · [Incident Response](docs/runbooks/INCIDENT_RESPONSE.md) · [Documentation Audit](docs/DOCUMENTATION_AUDIT_REPORT.md)

---

## Roadmap

See [ROADMAP.md](ROADMAP.md) and [docs/audit/REMEDIATION_ROADMAP.md](docs/audit/REMEDIATION_ROADMAP.md) for evidence-based milestones (live Temporal worker, React Flow visual builder, live `pgvector` embeddings + ClamAV scanning, live external OIDC/LLM/messaging integrations, and full Playwright E2E coverage).

## Contributing & Governance

- [CONTRIBUTING.md](CONTRIBUTING.md) · [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) · [GOVERNANCE.md](GOVERNANCE.md) · [SUPPORT.md](SUPPORT.md) · [CHANGELOG.md](CHANGELOG.md) · [AUTHORS.md](AUTHORS.md) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)

## Security Disclosure

To report a security vulnerability privately, please email **[ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)** rather than opening a public GitHub issue. See [SECURITY.md](SECURITY.md) for details.

## Licence Status

**No software licence has been assigned to this repository yet.** Until a `LICENSE` file is explicitly added by the repository owner, all rights are reserved by default.

---

## Developer

**Designed and developed by Anand Binu Arjun (ABARJUN.ONLINE)**

NexusOS is developed with a focus on enterprise software architecture, cybersecurity, intelligent business automation, secure AI integration and governed operational workflows.

<p>
  <a href="https://abarjun.online"><img src="https://img.shields.io/badge/Portfolio-ABARJUN.ONLINE-2563EB?style=flat-square" alt="Portfolio"/></a>
  <a href="https://github.com/AnandBinuArjun"><img src="https://img.shields.io/badge/GitHub-AnandBinuArjun-0F172A?style=flat-square&logo=github" alt="GitHub"/></a>
  <a href="mailto:ANANDBINUARJUN@ZOHOMAIL.EU"><img src="https://img.shields.io/badge/Email-ANANDBINUARJUN%40ZOHOMAIL.EU-2563EB?style=flat-square&logo=gmail&logoColor=white" alt="Email"/></a>
</p>
