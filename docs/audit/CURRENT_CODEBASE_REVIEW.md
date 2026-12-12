# Current Codebase Review (HEAD `f839302` + F541 Fix)

- **Reviewed By:** Principal Architecture & Security Audit
- **Developer:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)
- **Date:** 2026-12-12

## Reconciled Findings (Superseding Stale Items in Earlier Audits)

| ID | Severity | File / Function | Previous Audit Claim | Verified Current Behaviour | Status |
|---|---|---|---|---|---|
| F-01 | **High** (CI blocker) | `scripts/generate_api_reference.py:30` | Not previously listed | `F541` unnecessary `f` prefix failed CI run `48997036790` | **Fixed locally** (pending push) |
| F-02 | Resolved | `apps/web/src/lib/api.ts` | Claimed JWTs stored in `localStorage` | Uses `credentials: "include"` (`HttpOnly` `nexusos_session` cookie) + `X-CSRF-Token` header; only non-secret `nexusos_tenant_slug` remains in `localStorage` | **VERIFIED** |
| F-03 | Resolved | `services/api/app/core/auth.py` | Claimed no server-side session revocation | `UserSession` (`0007`) enforces expiry, `revoked_at`, CSRF check on `POST`/`PUT`/`PATCH`/`DELETE`, and `POST /auth/logout` | **VERIFIED** |
| F-04 | Resolved | `services/api/app/integrations/contact_center_router.py` | Claimed single global static webhook secret | `resolve_webhook_secret(tenant_id, provider)` derives tenant-scoped dev secret in `local`/`test` and fails closed (`503`) outside `local`/`test` | **VERIFIED** |
| F-05 | **Medium** | `services/api/app/core/rate_limit.py` | In-process rate limiter | Thread-safe sliding-window store per worker; does not share state across multiple API replicas (Redis backend needed for HA) | Open (P1) |
| F-06 | **Medium** | `services/api/app/core/ssrf.py` | Literal IP/scheme guard only | Does not yet resolve DNS to guard against DNS rebinding or disable HTTP redirects at the client boundary | Open (P1) |
| F-07 | **Medium** | `services/worker/workflows.py` | Contract definitions only | No running Temporal worker process connected to `temporalio/auto-setup` yet; DB state machine handles pause/resume/kill-switch synchronously | Open (P1) |
| F-08 | **Medium** | `services/api/app/rag/service.py` | Lexical retrieval only | `hybrid.py` (cosine + RRF) and `extractors.py` exist as tested modules; not yet wired into live `pgvector` `<=>` SQL queries + S3/MinIO upload | Open (P2) |
| F-09 | **Medium** | `services/api/app/ai/providers.py` | Discovery/registry only | External HTTP calls to Bedrock, OpenAI-compatible, Anthropic-compatible, and Ollama are not yet wired; `local-extractive-grounded-v1` executes safely | Open (P2) |
| F-10 | **Low** | `LICENSE` | Missing | No licence file present; explicitly flagged for owner decision | Owner Decision |
