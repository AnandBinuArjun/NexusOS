# NexusOS Release Blockers & Production Exit Criteria

- **Baseline HEAD:** `08490a2` (`feat/public-saas-onboarding` — CI `49002988041` **PASS**; Docs CI `49002931375` **PASS** 18s)
- **Developer:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)
- **Authoritative Feature Matrix:** [MASTER_IMPLEMENTATION_MATRIX.md](MASTER_IMPLEMENTATION_MATRIX.md)
- **Release Decision:** **BLOCKED** (not approved for production data or live transactions)

## Exit Criteria Checklist

| # | Criterion | Status | Evidence / Remaining Action |
|---|---|---|---|
| 1 | Complete CI pipeline green (lint, migrations `0001`–`0010`, RLS, AI eval, OpenAPI, Next.js build) | **PASS** | `NexusOS CI` `49002988041` (API 52s, Web 27s); `Documentation Checks` `49002931375` (18s) |
| 2 | Zero unaccepted critical npm/pip vulnerabilities | **PARTIAL** | `CVE-2025-66478` resolved via `next@15.5.29` (0 critical); 4 remaining npm advisories (2 low, 1 moderate, 1 high) & `pip-audit` artifact require triage |
| 3 | Real PostgreSQL `FORCE RLS` & migration `0001`–`0010` checksum/idempotency tests | **PASS** | Verified in CI `49002988041` via `scripts/apply_migrations.py` + `test_rls_postgres.py` (incl. `test_rls_isolates_tenant_invitations`) |
| 4 | Production OIDC/MFA login verified against real IdP | **BLOCKED (PARTIAL)** | Ephemeral RS256 local IdP tests PASS in CI `49002988041` (signature, `iss`, `aud`, `exp`, `nonce`, MFA `amr`/`acr`, `email_verified`, collision rejection, JIT provisioning & `onboarding_required` session); live external IdP credentials/tenant still required |
| 5 | Full staging deployment (Docker/AWS) + smoke tests | **BLOCKED** | Terraform is reference skeleton only (`NOT APPLIED`); requires explicit approval before provisioning cloud resources |
| 6 | Live Temporal worker crash-recovery proof | **NOT IMPLEMENTED** | Workflow contract & DAG validator ready; live worker process pending |
| 7 | Live `pgvector` embeddings + S3/MinIO uploads + ClamAV scanning | **PARTIAL** | Extractors, PII redaction, RRF helpers & ACL pre-filter exist; live vector/S3/AV pipeline pending |
| 8 | Live external LLM provider calls (Bedrock/OpenAI/Anthropic/Ollama) | **PARTIAL** | Provider registry & circuit breakers ready; `local-extractive-grounded-v1` fallback active |
| 9 | Full Playwright browser E2E regression in CI | **PARTIAL** | `tests/e2e/smoke.spec.ts` and `tests/e2e/onboarding.spec.ts` added; not yet executed in CI |
| 10 | Timed backup & restore drill measuring actual RPO/RTO | **NOT TESTED** | Runbook documented at `docs/runbooks/BACKUP_AND_RESTORE.md` |
| 11 | Formal legal/DPO, accounting/tax & external pen-test sign-off | **BLOCKED** | Requires qualified external review before enterprise customer data |
| 12 | Repository `LICENSE` file decision | **BLOCKED** | Owner must choose licence (all rights reserved until assigned) |
