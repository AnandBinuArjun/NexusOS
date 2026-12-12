# Security Policy & Architecture

> Designed and developed by **Anand Binu Arjun (ABARJUN.ONLINE)**

## 1. Reporting a Vulnerability

Please report security vulnerabilities **privately** by emailing:

- **Security Contact:** Anand Binu Arjun (ABARJUN.ONLINE)
- **Email:** [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)
- **Do not** open public GitHub issues for exploitable security flaws.

Include reproduction steps, affected component/endpoint, potential impact, and any suggested remediation.

## 2. Security Architecture Summary

- **Threat Model:** Covers tenant escape, BOLA, prompt injection, malicious uploads, webhook replay, credential theft, supply-chain compromise, SSRF, and insider abuse. See [docs/security/THREAT_MODEL.md](docs/security/THREAT_MODEL.md).
- **Authentication & Sessions:** Production validates RS256/ES256 OIDC tokens against configured JWKS. Browser sessions use `HttpOnly`, `SameSite=Lax`, `Secure` (production) server-side cookies (`sessions` table) with `X-CSRF-Token` verification on mutating methods and immediate logout revocation. Local dev auth is strictly refused when `ENVIRONMENT=production`.
- **Multi-Tenant Isolation:** Verified active membership lookup, transaction-local `set_config('app.current_tenant_id', tid, true)`, composite `(tenant_id, id)` foreign keys, default-deny PostgreSQL `FORCE ROW LEVEL SECURITY`, and non-owner `NOBYPASSRLS` runtime role (`nexusos_app`).
- **API & Network Controls:** RFC 9457 error responses suppressing stack traces, `Idempotency-Key`, `If-Match` optimistic locking, per-tenant HMAC-SHA256 webhooks with 300s replay guard, sliding-window rate limiter (`429` + `Retry-After`), SSRF URL validation (`services/api/app/core/ssrf.py`), and HTTP security headers (`X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `X-Content-Type-Options: nosniff`).
- **AI Governance:** Deterministic Policy & Tool Executor (`R0`–`R3`), permanent ban on SQL/shell/exec/eval tools, bound SHA-256 `action_hash` approvals with segregation of duties, ACL pre-filtered RAG, quarantine scanning, and prompt-injection warnings.
- **Audit Logging:** `audit_events` and `journal_lines` revoke `UPDATE`/`DELETE`/`TRUNCATE` (as applicable) from `nexusos_app`. Logs redact secrets and sensitive keys.

## 3. Verification & Limitations

- PostgreSQL RLS and append-only audit constraints are verified automatically in GitHub Actions CI (`test_rls_postgres.py`).
- No claim of external penetration testing, SOC 2, ISO 27001, GDPR, or statutory certification is made.
- See [docs/audit/SECURITY_FINDINGS.md](docs/audit/SECURITY_FINDINGS.md) for current findings and remediation status.
