# NexusOS Release Blockers & Production Exit Criteria

- **Baseline HEAD:** `08490a2` (`feat/public-saas-onboarding` — CI `49002988041` **PASS**; Docs CI `49002931375` **PASS** 18s)
- **Developer:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)
- **Authoritative Feature Matrix:** [MASTER_IMPLEMENTATION_MATRIX.md](MASTER_IMPLEMENTATION_MATRIX.md)
- **Release Decision:** **BLOCKED** (not approved for production data or live transactions)

## Exit Criteria Checklist

| # | Criterion | Status | Evidence / Remaining Action |
|---|---|---|---|
| 1 | Complete CI pipeline green (lint, migrations `0001`–`0010`, RLS, AI eval, OpenAPI, Next.js build) | **PASS** | `NexusOS CI` `49002988041` (API 52s, Web 27s); `Documentation Checks` `49002931375` (18s) |
| 2 | Zero unaccepted critical npm/pip vulnerabilities | **PARTIAL** | Triaged: bumped `PyJWT==2.15.0` (17 advisories) & `cryptography==50.0.2` (7 advisories) in `requirements.txt`. Remaining: `starlette==0.41.3` (7 transitive advisories via `fastapi==0.115.6`), dev-only `@eslint/plugin-kit` via `eslint@9.17.0`, and build-time `postcss <=8.5.22` via `next@15.5.29` (fix requires Next 16 major upgrade) |
| 3 | Real PostgreSQL `FORCE RLS` & migration `0001`–`0010` checksum/idempotency tests | **PASS** | Verified in CI `49002988041` via `scripts/apply_migrations.py` + `test_rls_postgres.py` (incl. `test_rls_isolates_tenant_invitations`) |
| 4 | Production OIDC/MFA login verified against real IdP | **BLOCKED (PARTIAL)** | Ephemeral RS256 local IdP tests PASS in CI `49002988041` (signature, `iss`, `aud`, `exp`, `nonce`, MFA `amr`/`acr`, `email_verified`, collision rejection, JIT provisioning & `onboarding_required` session); live external IdP credentials/tenant still required |
| 5 | Full staging deployment (Docker/AWS) + smoke tests | **BLOCKED** | Staging Terraform expanded (VPC, private RDS PG16, private ElastiCache Redis, KMS, S3, Secrets Manager, CloudWatch) + [STAGING_OIDC_AND_INFRA_GUIDE.md](../STAGING_OIDC_AND_INFRA_GUIDE.md); `NOT APPLIED` pending owner approval |
| 6 | Live Temporal worker crash-recovery proof | **NOT IMPLEMENTED** | Workflow contract & DAG validator ready; live worker process pending |
| 7 | Live `pgvector` embeddings + S3/MinIO uploads + ClamAV scanning | **PARTIAL** | Extractors, PII redaction, RRF helpers & ACL pre-filter exist; live vector/S3/AV pipeline pending |
| 8 | Live external LLM provider calls (Bedrock/OpenAI/Anthropic/Ollama) | **PARTIAL** | Provider registry & circuit breakers ready; `local-extractive-grounded-v1` fallback active |
| 9 | Full Playwright browser E2E regression in CI | **PARTIAL** | `tests/e2e/smoke.spec.ts` and `tests/e2e/onboarding.spec.ts` added; not yet executed in CI |
| 10 | Timed backup & restore drill measuring actual RPO/RTO | **NOT TESTED** | Runbook documented at `docs/runbooks/BACKUP_AND_RESTORE.md` |
| 11 | Formal legal/DPO, accounting/tax & external pen-test sign-off | **BLOCKED** | Requires qualified external review before enterprise customer data |
| 12 | Repository `LICENSE` file decision | **BLOCKED** | Owner must choose licence (all rights reserved until assigned) |
