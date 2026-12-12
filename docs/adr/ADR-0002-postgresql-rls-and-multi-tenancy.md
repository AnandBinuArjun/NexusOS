# ADR-0002: PostgreSQL Multi-Tenancy, RLS, and Role Separation

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `DATABASE_SCHEMA.md` and `SECURITY.md` require `tenant_id NOT NULL` on all tenant-owned tables, composite unique `(tenant_id, id)` and composite foreign keys, default-deny PostgreSQL Row-Level Security (RLS), a non-owner application role that cannot bypass RLS, a separate privileged migration role, and transaction-local tenant context.
- **Decision:**
  1. All tenant-owned tables use `UUID` primary keys, `tenant_id UUID NOT NULL`, `UNIQUE (tenant_id, id)`, and composite foreign keys `(tenant_id, <fk_id>) REFERENCES parent(tenant_id, id)`.
  2. All mutable records include `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`, and `version INTEGER NOT NULL DEFAULT 1`.
  3. Monetary fields use `NUMERIC(19, 4)` paired with an ISO 4217 currency code (`CHAR(3)`). Never `FLOAT`/`DOUBLE`.
  4. Database roles:
     - `nexusos_migrator`: privileged schema owner used exclusively by migrations.
     - `nexusos_app`: non-owner, `NOBYPASSRLS` application role used by API/worker at runtime.
  5. Every tenant-owned table enables `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` with policies checking `tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid`.
  6. Application transactions run `SELECT set_config('app.current_tenant_id', :tid, true)` (transaction-local) **only after** verifying active membership in `memberships`.
  7. `audit_events` grants only `INSERT` and `SELECT` to `nexusos_app` (no `UPDATE` or `DELETE` privilege).
  8. Auth membership resolution before tenant context is set uses a narrowly scoped `SECURITY DEFINER` function or dedicated membership lookup role policy restricted to the authenticated `oidc_subject`.
- **Conflict Resolution (GDPR Delete vs. Immutable Ledger):** `COMPLIANCE.md` requires DSR delete/export review while `DATABASE_SCHEMA.md` forbids hard deleting posted financial records. We resolve this by keeping posted financial records immutable and supporting PII anonymisation/tombstoning with legal-hold exceptions on non-financial personal fields.
- **Consequences:** Strong defence-in-depth tenant isolation at both application and database layers; connection pooling (PgBouncer) safe because `set_config(..., true)` is transaction-local.
- **Known Environment Limitation:** Docker/PostgreSQL are not installed on the current local dev workstation. Real PostgreSQL RLS tests are written and wired in CI (`ci.yml`), while local tests run SQLite-backed application-layer isolation tests clearly marked as *not* verifying PostgreSQL RLS.
