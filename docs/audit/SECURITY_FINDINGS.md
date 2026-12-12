# NexusOS Security Findings

Findings sourced strictly from code inspection at commit `8722007`.

| ID | Severity | Location | Finding | Impact | Remediation | Status |
|---|---|---|---|---|---|---|
| SEC-001 | **High** | `apps/web/src/lib/api.ts` | JWT bearer token stored in `window.localStorage` | XSS could exfiltrate active session token | Move browser auth to server-side `sessions` table with `HttpOnly`, `SameSite=Lax`, `Secure` (prod) cookie + CSRF token check on mutations | **Fixing in Phase 1** |
| SEC-002 | **High** | `services/api/app/integrations/contact_center_router.py` | Single hardcoded `MOCK_WEBHOOK_SIGNING_SECRET` shared across all tenants | Compromise or knowledge of dev secret allows cross-tenant webhook spoofing | Per-tenant secret lookup keyed by `(tenant_id, provider)` via env/secrets ref; fail closed (`503`/`401`) in non-local/test environments | **Fixing in Phase 1** |
| SEC-003 | **High** | `services/api/app/core/auth.py` | No server-side session revocation / logout invalidation | Stolen JWT stays valid until `exp` (120 min) | Server-side `sessions` table with `revoked_at`, `expires_at`, logout endpoint revoking session immediately | **Fixing in Phase 1** |
| SEC-004 | **Medium** | `.github/workflows/ci.yml` | `pip-audit` has `|| true`; `tests/ai_eval/` not executed in CI; no SBOM or secret scan | Vulnerable deps or AI regressions could merge silently | Add `tests/ai_eval/` to pytest step, add CycloneDX SBOM / secret scanning check | **Fixing in Phase 1** |
| SEC-005 | **Medium** | `services/api/app/rag/service.py` | Prompt-injection & malware scanning rely on regex & EICAR string markers | Obfuscated payloads or real malware binaries bypass deterministic markers | Keep markers for unit tests; add ClamAV/sandboxed scanner + content-type allowlist + size limit in Phase 4 | Open (Phase 4) |
| SEC-006 | **Medium** | `services/api/app/core/config.py` | No per-tenant API rate limiting middleware (Redis not wired) | Brute-force / noisy-neighbour DoS risk | Wire Redis sliding-window rate limiter in Phase 1/9 | Open (Phase 1/9) |
| SEC-007 | **Medium** | `services/api/app/core/auth.py` | OIDC Authorization Code + PKCE callback flow not implemented | Browser cannot initiate SSO directly against external IdP without SPA helper | Add `/auth/oidc/login` + `/auth/oidc/callback` PKCE skeleton/endpoints | **Adding foundation in Phase 1** |
| SEC-008 | **Low** | `services/api/app/core/logging.py` | `X-Forwarded-For` / security headers (`CSP`, `Referrer-Policy`, `HSTS`) incomplete | Browser hardening gaps | Add `Referrer-Policy`, `X-Frame-Options`, `Permissions-Policy` middleware headers | **Fixing in Phase 1** |
