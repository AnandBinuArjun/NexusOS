# Prioritised Implementation Backlog

## P0 — Immediate (Completed Locally)
- Fix Ruff `F541` in `scripts/generate_api_reference.py:30` (CI run `48997036790`)
- Reconcile audit documents against actual HEAD (`f839302`)

## P1 — Core Platform & Orchestration
- Distributed Redis-backed rate limiter (`services/api/app/core/rate_limit.py`)
- Live DNS-rebinding-safe outbound HTTP client wrapper using `core/ssrf.py`
- Live OIDC Authorization Code + PKCE browser callback endpoints
- Live Temporal worker entrypoint (`services/worker/worker.py`) + simulated crash-restart test
- React Flow visual builder page (`apps/web/src/app/automations/builder/page.tsx`)

## P2 — Enterprise RAG, AI Providers & Contact Centre
- Wire live `pgvector` cosine `<=>` queries + `hybrid.py` RRF into `rag/service.py`
- Wire S3/MinIO file upload & optional `pypdf`/`python-docx`/ClamAV scanner
- Wire live HTTP invocation adapters for Bedrock, OpenAI-compatible, Anthropic, Ollama
- Unified omnichannel support workspace UI + consent-gated outbound messaging

## P3 — Broader ERP/CRM Modules & UI
- Account/contact/opportunity detail pages, sales catalogue & PDF quote generator
- General Ledger, Inventory, Procurement, Projects & segregated HR modules + UI

## P4 — Operations, E2E & Release Engineering
- Execute Playwright E2E suite & capture real screenshots via `scripts/capture_screenshots.ts`
- OpenTelemetry trace exporter, load tests, backup restore drill verification
- Formal legal, accounting & penetration-test sign-off before any production deploy
