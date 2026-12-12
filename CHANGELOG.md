# Changelog

All notable changes to NexusOS are documented in this file.

## [0.1.0] — 2026-12-12
### Added
- **Phase 0–1:** Repository scaffold, Docker Compose (`pgvector/pgvector:pg16`, Redis, MinIO, Temporal profile), PostgreSQL `0001` migration with `FORCE RLS`, Identity/Auth, RBAC, CRM (accounts, contacts, deduplicated leads, opportunities, stage history, activities), RFC 9457 errors, `Idempotency-Key`, `If-Match`, immutable `audit_events` + transactional `outbox`, OpenAPI contract, Next.js enterprise UI.
- **Phase 2:** `0002` migration, Sales (server-calculated `Decimal` quotes, orders), Finance draft invoices, bound `R2` approvals with SoD + SHA-256 `action_hash`, versioned workflow state machine + kill switch, Temporal-compatible worker contract, Phase 2 UI screens.
- **Phase 3:** `0003` migration (`pgvector` `vector(1536)`), Support Inbox, quarantine-scanned Document Ingestion (EICAR/PE marker check), role ACLs & revocation, local extractive RAG gateway with citations/abstention, prompt-injection detection, deterministic Policy & Tool Executor, Phase 3 UI screens.
- **Phase 4:** `0004` migration, per-tenant HMAC-SHA256 webhook ingestion with 300s replay guard & dedupe, conversations & human takeover, mock adapters, live `/reports/overview` & `/observability/metrics`, Phase 4 UI screens.
- **Phase 5:** `0005` migration, balanced double-entry ledger posting (`POST /journals`), immutable reversals (`POST /journals/{id}/reverse`), inventory atomic reservations (no negative stock), draft purchase orders.
- **Phase 6:** `0006` migration, marketing consent/suppression checks, GDPR/DPDP DSR workflows with legal-hold blocking, AWS Terraform reference skeleton (not applied).
- **Hardening & Quality:** `0007` migration (server-side `sessions` table), `HttpOnly` cookie sessions + `X-CSRF-Token` verification + logout revocation, per-tenant webhook secrets, sliding-window rate limiter (`429` + `Retry-After`), SSRF outbound URL guard (`T-15`), multi-provider AI gateway registry + circuit breakers, safe multi-format RAG extractors + PII redaction, hybrid cosine/RRF helpers, workflow DAG validator (`POST /workflows/validate`), server-side sales pricing/discount tiers, Playwright E2E smoke test, backup/restore runbook, 7 evidence-based audit docs, and green GitHub Actions CI.
- **Enterprise Documentation & Branding:** Hero banner SVG, 9 Mermaid architecture diagrams, redesigned `README.md`, `SECURITY.md`, governance suite, `docs/` reference pages, API reference, and automated docs validator (`scripts/validate_docs.py`, `.github/workflows/docs.yml`).
