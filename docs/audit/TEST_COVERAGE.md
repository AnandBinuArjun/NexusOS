# NexusOS Test Coverage Report

- **Last Verified Local Run:** `18 passed, 1 warning in 2.32s` (Python 3.12.10, SQLite in-memory)
- **Last Verified CI Run (`48995260414`):**
  - `Web Lint, Typecheck & Build`: **PASSED** (run `48994888613`, unchanged since)
  - `Ruff lint`: **PASSED**
  - `Initialize DB roles & run SQL migrations` (`0001`–`0006` on `pgvector/pgvector:pg16`): **PASSED**
  - `Verify OpenAPI contract has no drift`: **FAILED** (Pydantic version mismatch)
  - `pytest` (including `test_rls_postgres.py`): **BLOCKED** (skipped due to OpenAPI step exiting early)

## Covered Suites
| Suite | File | Scope | Local Result |
|---|---|---|---|
| Unit | `tests/unit/test_redaction_and_policy.py` | Redaction, `action_hash`, cursor, prod config guards | **4 passed** |
| Integration (Sync) | `tests/integration/test_domain_sync.py` | Tenant isolation, RBAC, lead dedupe, idempotency, `If-Match`, outbox | **4 passed** |
| Integration (Phase 2) | `tests/integration/test_phase2_enquiry_to_invoice.py` | Enquiry→quote→SoD→order→draft invoice, workflow kill switch | **2 passed** |
| AI Eval (Phase 3) | `tests/ai_eval/test_phase3_rag_and_ai_governance.py` | Citations, abstention, ACL, revocation, EICAR, injection, tool executor | **4 passed** |
| Integration (Phase 4) | `tests/integration/test_phase4_omnichannel_and_reports.py` | HMAC webhook, replay, dedupe, takeover, reports | **1 passed** |
| Integration (Phase 5) | `tests/integration/test_phase5_transactional_invariants.py` | Balanced journal, reversal, atomic stock reservation | **2 passed** |
| Integration (Phase 6) | `tests/integration/test_phase6_compliance_and_marketing.py` | Marketing suppression, DSR legal hold | **1 passed** |
| Postgres RLS | `tests/integration/test_rls_postgres.py` | Live `FORCE RLS`, `NOBYPASSRLS`, append-only `audit_events` | **Pending CI unblock** |
| HTTP `TestClient` | `test_crm_and_contracts.py`, `test_tenant_isolation.py` | Full ASGI HTTP stack | **Pending CI unblock** (sandbox `asyncio` pipe blocks locally) |
| Playwright E2E | — | Browser user journeys | **Missing (Phase 7)** |
