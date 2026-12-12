# NexusOS

AI-native multi-tenant ERP, CRM, contact centre, and business automation platform built as a modular monolith (**Next.js 15 + FastAPI + PostgreSQL/`pgvector` + Redis + Temporal boundary + S3-compatible storage**).

> **Status notice:** All roadmap phases (0–6) have implemented vertical slices with passing local unit/integration/AI-eval tests, **plus** active Phase 1 production hardening (server-side `HttpOnly` cookie sessions, CSRF protection, per-tenant webhook secrets, and CI Postgres RLS verification). This repository is **not yet certified production-ready**; see [docs/audit/REPOSITORY_AUDIT.md](docs/audit/REPOSITORY_AUDIT.md) and [docs/audit/IMPLEMENTATION_STATUS.md](docs/audit/IMPLEMENTATION_STATUS.md) for exact evidence and open gaps.

## Architecture & Repository Layout
- `apps/web/` — Next.js 15 enterprise workspace (light theme per `DESIGN_SYSTEM.md`)
- `services/api/` — FastAPI modular monolith (`identity`, `crm`, `sales`, `finance`, `support`, `workflows`, `rag`, `ai`, `integrations`, `inventory`, `compliance`, `reports`, `audit`, `policy`)
- `services/worker/` — Temporal-compatible durable workflow contracts (`enquiry-to-invoice`)
- `migrations/sql/` — Ordered PostgreSQL 16 + `pgvector` migrations (`0001`–`0007`) with `FORCE ROW LEVEL SECURITY` and role separation (`nexusos_migrator` vs `NOBYPASSRLS` `nexusos_app`)
- `packages/contracts/openapi.json` — Exported OpenAPI specification
- `infra/` — Docker Compose DB init (`init-db.sql`) and AWS Terraform skeleton (not applied)
- `tests/` — `unit/`, `integration/`, `security/`, and `ai_eval/` suites
- `docs/` — ADRs (`docs/adr/`), Threat Model (`docs/security/THREAT_MODEL.md`), Runbooks, and Audit Pack (`docs/audit/`)

## Quick Start (Local Development — Synthetic Data Only)
```bash
# Python backend tests (SQLite app-layer mode; Postgres RLS runs in Docker/CI)
python -m pytest tests/unit tests/integration tests/security tests/ai_eval -m "not postgres" -v

# Export OpenAPI contract
python scripts/export_openapi.py

# Windows PowerShell helper
.\scripts\dev.ps1 api
.\scripts\dev.ps1 web

# Full container stack (requires Docker)
docker compose up --build
```

## Security & Governance Rules
- See [AGENTS.md](AGENTS.md) for mandatory repository rules.
- Production **must** set `ENVIRONMENT=production`, `ALLOW_LOCAL_DEV_AUTH=false`, PostgreSQL URL, OIDC issuer/JWKS, and per-tenant webhook secrets.
- No live payments, external messages, or infrastructure deployments without explicit authorisation.
- Local demo uses synthetic data and mock adapters (`local-extractive-grounded-v1`, `email_sandbox`, `whatsapp_mock`, `connect_voice_mock`).
