# NexusOS Security Threat Model

- **Version:** 1.0 (Phase 0 Baseline)
- **Date:** 2026-12-12
- **Frameworks:** STRIDE, OWASP API Security Top 10, OWASP Top 10 for LLM Applications
- **Scope:** Phase 0–1 (Identity, Multi-Tenancy, CRM, Audit, Outbox) plus forward-looking controls for Phases 2–6 (AI Agents, RAG, Workflows, Integrations, Contact Centre).

## 1. Trust Boundaries
1. **Internet / Client → API Gateway (`FastAPI`)**: Untrusted external requests, bearer tokens, webhooks.
2. **API Gateway → Identity / Tenant Resolution**: JWT signature/claims verification and `memberships` lookup before setting tenant context.
3. **Domain Services → PostgreSQL**: Parameterised queries + `nexusos_app` non-owner role + `FORCE ROW LEVEL SECURITY`.
4. **AI Gateway / Retrieved Docs → Policy & Tool Executor (Phase 3+)**: Untrusted model outputs and document text must never bypass schema/RBAC/approval checks.
5. **External Providers → Webhook / Integration Adapters (Phase 2+)**: HMAC signature, timestamp window, and replay protection.

## 2. Threat Matrix

| ID | Threat Category | STRIDE | Risk | Attack Vector | Mitigation Control | Phase | Verification Test | Residual Risk |
|---|---|---|---|---|---|---|---|---|
| T-01 | Cross-tenant escape (API/ID guessing) | Information Disclosure | Critical | Tenant A supplies Tenant B's UUID on `GET`/`PATCH`/`DELETE` or `X-Tenant-Id` | Verify active membership before request; scope every query by `tenant_id`; composite FK `(tenant_id, id)` | 0–1 | `tests/security/test_tenant_isolation.py` | Low after Postgres RLS verified in CI |
| T-02 | Cross-tenant escape (DB pool leak) | Information Disclosure | Critical | Stale session variable reused across pooled DB connections | Use transaction-local `set_config('app.current_tenant_id', tid, true)`; `FORCE ROW LEVEL SECURITY`; non-owner `NOBYPASSRLS` role | 0–1 | `tests/integration/test_rls_postgres.py` (CI/Docker) | Medium locally until Postgres runs |
| T-03 | Broken Object Level Authorization (BOLA) | Elevation of Privilege | High | Low-privilege user accesses/mutates restricted resource or audit log | Explicit permission checks (`require_permission(...)`) on every route + RBAC matrix | 1 | `tests/security/test_rbac_permissions.py` | Low |
| T-04 | Token forgery / dev-auth leak to prod | Spoofing | Critical | Attacker calls `/auth/dev-token` in prod or supplies unsigned JWT | Refuse startup if `ALLOW_LOCAL_DEV_AUTH=true` in `production`; validate issuer/audience/exp/alg | 1 | `tests/security/test_auth_guards.py` | Low |
| T-05 | Optimistic lock / lost update race | Tampering | Medium | Concurrent edits overwrite CRM opportunity stage or financial record | `If-Match` version check returning `409 Conflict` | 1 | `tests/integration/test_crm_concurrency.py` | Low |
| T-06 | Duplicate mutation / replay | Tampering / Repudiation | High | Network retry creates duplicate lead/order/invoice | `Idempotency-Key` bound to `(tenant_id, actor_id, route, request_hash)` | 1 | `tests/integration/test_idempotency.py` | Low |
| T-07 | Audit log tampering | Repudiation | High | Compromised app code updates or deletes audit history | `audit_events` grants `INSERT`/`SELECT` only to `nexusos_app`; no `UPDATE`/`DELETE` | 0–1 | `tests/integration/test_rls_postgres.py` | Medium until WORM/external export configured |
| T-08 | Secret/PII leakage in logs | Information Disclosure | High | Bearer tokens, emails, phone numbers written in logs or error traces | Redaction helper in structured logger & audit snapshots; RFC 9457 responses suppress tracebacks | 1 | `tests/unit/test_redaction.py` | Low |
| T-09 | Indirect prompt injection (RAG/Support) | Elevation of Privilege | Critical | Malicious uploaded PDF instructs AI agent to invoke tools or exfiltrate data | Treat retrieved content as untrusted data; deterministic Policy Executor; no SQL/shell tools; R2/R3 approval gate | 3 | Phase 3 `tests/ai_eval/` | Future phase |
| T-10 | Stale ACL in vector cache | Information Disclosure | High | Revoked document chunk still served from Redis/RAG cache | ACL version check on read; cache invalidation on revocation | 3 | Phase 3 RAG tests | Future phase |
| T-11 | Malicious file upload | Tampering / DoS | High | Executable/macro payload uploaded to document store | Quarantine bucket, size/MIME limits, malware scan before indexing | 3 | Phase 3 upload tests | Future phase |
| T-12 | Webhook replay / spoofing | Spoofing / Tampering | High | Replayed or unsigned webhook triggers duplicate workflow | HMAC signature check, timestamp tolerance, durable `webhook_receipts` dedupe | 2–4 | Phase 2–4 webhook tests | Future phase |
| T-13 | Supply-chain compromise | Tampering | High | Vulnerable/malicious npm or pip package | Pinned versions, lockfiles, CI `pip-audit`/`npm audit`/secret scanning | 0 | `.github/workflows/ci.yml` | Medium until lockfiles & SBOM run in CI |
| T-14 | Self-approval / insider abuse | Elevation of Privilege | High | User approves own R2/R3 financial/HR action | Segregation of duties: `approver_id != requester_id`, canonical `action_hash`, dual control for R3 | 2 | Phase 2 approval tests | Future phase |
| T-15 | SSRF via integration connectors | Information Disclosure | High | Custom webhook/connector URL probes internal metadata (`169.254.169.254`) | URL allowlist, block private/link-local CIDRs, disable redirects on outbound calls | 4 | Phase 4 connector tests | Future phase |

## 3. Release Gate Criteria
No production deployment with unresolved **Critical** or **High** exploitable findings without formal risk acceptance documented in an ADR.
