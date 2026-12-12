# NexusOS Remediation Roadmap

1. **Immediate (Phase 1 — Implementing Now):**
   - Fix CI OpenAPI drift check (`pydantic` version consistency / structural check) so `test_rls_postgres.py`, `tests/ai_eval/`, and HTTP `TestClient` tests execute in GitHub Actions!
   - Add `tests/ai_eval/` explicitly into CI + add `0007_phase1_hardening_sessions_webhooks.sql` (server-side `sessions` table with `FORCE RLS`).
   - Replace `localStorage` bearer auth in `apps/web/` with `HttpOnly`, `SameSite=Lax`, `Secure` (prod) session cookies + CSRF token verification (`X-CSRF-Token`) + `POST /api/v1/auth/logout` session revocation + OIDC PKCE start/callback endpoints.
   - Replace single global `MOCK_WEBHOOK_SIGNING_SECRET` with per-tenant webhook secret resolution (`fail closed` outside local/test).
   - Add security response headers (`Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy`, `X-Content-Type-Options`).
   - Update `README.md` to eliminate specification/implementation drift.
2. **Short-Term (Phases 2–4):**
   - Complete product catalogue/discounts/quote expiry/credit notes & reconciliation.
   - Wire live Temporal worker + React Flow visual workflow builder + simulated worker crash-restart test.
   - Add PDF/DOCX/MD/CSV/HTML extractors, configurable embeddings, pgvector hybrid retrieval, ClamAV/sandboxed upload scanning.
3. **Medium-Term (Phases 5–7):**
   - Multi-provider AI Gateway (Bedrock, OpenAI-compatible, Anthropic-compatible, Ollama) with token/cost budgets & circuit breakers.
   - Full omnichannel support workspace UI + Playwright E2E suite.
4. **Pre-Production (Phases 8–10):**
   - Redis rate limiting, OTel trace exporter, backup/restore drill automation, pen test, legal/DPO & accounting sign-off, AWS staging deploy.
