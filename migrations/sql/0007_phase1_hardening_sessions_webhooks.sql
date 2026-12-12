-- NexusOS Phase 1 Hardening Migration: Server-Side Sessions & Revocation
-- Enables HttpOnly cookie auth, CSRF token verification, instant logout revocation,
-- and verified active-tenant switching without storing bearer tokens in localStorage.

BEGIN;

CREATE TABLE IF NOT EXISTS sessions (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  active_tenant_id uuid NOT NULL REFERENCES tenants(id),
  token_hash char(64) NOT NULL UNIQUE,
  csrf_token_hash char(64) NOT NULL,
  auth_method varchar(32) NOT NULL DEFAULT 'oidc' CHECK (auth_method IN ('oidc', 'local_dev')),
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_sessions_user_active ON sessions(user_id, revoked_at, expires_at);

-- Allow webhook_receipts and sessions to be owned/managed cleanly by migrator
GRANT SELECT, INSERT, UPDATE, DELETE ON sessions TO nexusos_app;

COMMIT;
