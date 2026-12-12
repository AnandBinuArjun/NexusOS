# Security Verification Matrix

| Control | Evidence | Status |
|---|---|---|
| PostgreSQL `FORCE RLS` & `NOBYPASSRLS` | `migrations/sql/0001..0007.sql` + `test_rls_postgres.py` (passed in CI `48995888513`) | **VERIFIED (CI)** |
| Append-only `audit_events` | `REVOKE UPDATE, DELETE, TRUNCATE` + `test_rls_postgres.py` | **VERIFIED (CI)** |
| `HttpOnly` Cookie + CSRF + Logout Revocation | `auth.py`, `test_phase1_hardening_sessions.py` | **VERIFIED** |
| Per-Tenant Webhook HMAC Secrets | `contact_center_router.py`, `test_phase1_hardening_sessions.py` | **VERIFIED** |
| SSRF Outbound URL Literal/Scheme Guard | `core/ssrf.py`, `test_ssrf_guard.py` (DNS rebinding & redirect guard pending) | **PARTIALLY VERIFIED** |
| Sliding-Window Rate Limiter | `core/rate_limit.py`, `test_rate_limit.py` (Redis shared store pending) | **PARTIALLY VERIFIED** |
| AI Tool Ban (SQL/shell) & SoD Approvals | `policy/executor.py`, `approvals_router.py` | **VERIFIED** |
| External Pen Test / DAST / Live IdP MFA | Not yet performed | **BLOCKED (Pre-prod gate)** |
