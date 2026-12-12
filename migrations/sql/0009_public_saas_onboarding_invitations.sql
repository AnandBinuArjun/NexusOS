-- NexusOS Migration 0009: Public SaaS Tenant Invitations & Onboarding
-- Stores SHA-256 token hashes ONLY (raw invitation tokens are returned once on creation).

BEGIN;

CREATE TABLE IF NOT EXISTS tenant_invitations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  email varchar(320) NOT NULL,
  role_code varchar(64) NOT NULL,
  token_hash char(64) NOT NULL UNIQUE,
  invited_by uuid NOT NULL REFERENCES users(id),
  status varchar(32) NOT NULL DEFAULT 'pending' CHECK (
    status IN ('pending', 'accepted', 'revoked', 'expired')
  ),
  expires_at timestamptz NOT NULL,
  accepted_by uuid REFERENCES users(id),
  accepted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_invitations_tenant_status ON tenant_invitations(tenant_id, status);

ALTER TABLE tenant_invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_invitations FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_policy ON tenant_invitations;
CREATE POLICY tenant_isolation_policy ON tenant_invitations
  USING (tenant_id = app_current_tenant_id())
  WITH CHECK (tenant_id = app_current_tenant_id());

GRANT SELECT, INSERT, UPDATE ON tenant_invitations TO nexusos_app;

COMMIT;
