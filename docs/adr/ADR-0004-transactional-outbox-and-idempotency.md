# ADR-0004: Transactional Outbox, Idempotency, and Audit Logging

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `EVENTS.md`, `API_CONTRACTS.md`, and `DATABASE_SCHEMA.md` require transactional outbox, consumer inbox deduplication, `Idempotency-Key` on create/execute actions, `If-Match` optimistic concurrency on updates, and complete audit logging of every mutation.
- **Decision:**
  1. Every mutating API request writes the domain row change, the `audit_events` record (with `actor_id`, `tenant_id`, `reason`, `correlation_id`, redacted before/after snapshot), and the `outbox` event envelope (`event_id`, `event_type`, `schema_version`, `tenant_id`, `aggregate_id`, `aggregate_version`, `occurred_at`, `actor_id`, `correlation_id`, `causation_id`, `payload`) in a **single atomic DB transaction**.
  2. `Idempotency-Key` is required on create/execute endpoints (`POST /leads`, `POST /accounts`, `POST /contacts`, `POST /opportunities`, etc.). The key is scoped to `(tenant_id, actor_id, method_route)` and stores the canonical SHA-256 `request_hash`. Replaying the same key with the same hash returns the stored response; replaying with a different payload returns `409 Conflict`.
  3. `PATCH` updates accept `If-Match: "<version>"` (or body `version`) and enforce optimistic locking (`WHERE id = :id AND version = :expected`), returning `409 Conflict` on mismatch.
  4. `inbox_dedup` tracks processed `(consumer_name, event_id)` pairs to guarantee idempotent consumption.
- **Consequences:** Eliminates dual-write anomalies, supports safe retries, and ensures complete traceability for every state transition.
