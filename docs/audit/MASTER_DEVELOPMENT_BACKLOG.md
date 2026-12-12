# Master Development Backlog

Action verbs: **CREATE** | **MODIFY** | **CONNECT** | **REFACTOR** | **TEST** | **DOCUMENT**.

| Priority | Action | Target | Description |
|---|---|---|---|
| **P0** | MODIFY + TEST | `domains/identity/router.py`, `core/config.py` | Complete `/auth/oidc/login` & `/auth/oidc/callback` PKCE endpoints with `state` replay protection, nonce/audience checks & safe code exchange |
| **P1** | MODIFY + TEST | `core/rate_limit.py` | Add Redis-backed distributed limiter with safe outage fallback |
| **P1** | CREATE + CONNECT | `services/worker/{worker,activities,temporal_client}.py` | Live Temporal worker process + simulated crash-restart proof |
| **P1** | CREATE + CONNECT | `apps/web/src/app/automations/builder/page.tsx` | React Flow visual builder wired to `POST /api/v1/workflows/validate` |
| **P2** | CONNECT + TEST | `rag/service.py`, `migrations/` | Live `pgvector` `<=>` cosine queries + S3/MinIO uploads + ClamAV scan |
| **P2** | MODIFY + TEST | `ai/providers.py` | Live HTTP invocation adapters (Bedrock, OpenAI-compatible, Anthropic, Ollama) |
| **P2** | CREATE | `apps/web/src/app/{crm/accounts/[id],crm/contacts,finance/ledger,support/conversations}/page.tsx` | Missing enterprise detail & operational UI workspaces |
| **P3** | CREATE | `services/api/app/domains/{projects,hr}/` | Bounded Projects & segregated HR modules |
| **P3** | TEST | `tests/e2e/`, `scripts/capture_screenshots.ts` | Execute Playwright E2E suite & capture real screenshots |
| **P4** | DOCUMENT | `LICENSE` | Owner decision on repository licensing |
