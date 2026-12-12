-- NexusOS Phase 3 PostgreSQL Schema & RLS Migration
-- Support Inbox (tickets), Enterprise RAG (documents, document_versions, document_acl, chunks),
-- AI Gateway & Governance (agent_runs, tool_calls).
-- Executed by privileged schema owner role: nexusos_migrator.

BEGIN;

CREATE TABLE IF NOT EXISTS tickets (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  account_id uuid,
  subject varchar(255) NOT NULL,
  body text NOT NULL,
  status varchar(32) NOT NULL DEFAULT 'open' CHECK (
    status IN ('open', 'pending', 'escalated', 'resolved', 'closed')
  ),
  priority varchar(32) NOT NULL DEFAULT 'medium' CHECK (
    priority IN ('low', 'medium', 'high', 'urgent')
  ),
  assigned_to uuid REFERENCES users(id),
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, account_id) REFERENCES accounts(tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_tickets_tenant_status ON tickets(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS documents (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  title varchar(255) NOT NULL,
  object_key varchar(512) NOT NULL,
  checksum char(64) NOT NULL,
  classification varchar(32) NOT NULL DEFAULT 'internal' CHECK (
    classification IN ('public', 'internal', 'confidential', 'restricted')
  ),
  status varchar(32) NOT NULL DEFAULT 'quarantined' CHECK (
    status IN ('quarantined', 'clean', 'indexed', 'rejected', 'revoked')
  ),
  acl_version integer NOT NULL DEFAULT 1,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS ix_documents_tenant_status ON documents(tenant_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS document_versions (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  document_id uuid NOT NULL,
  version_number integer NOT NULL DEFAULT 1,
  checksum char(64) NOT NULL,
  content_text text NOT NULL,
  scan_status varchar(32) NOT NULL DEFAULT 'pending' CHECK (
    scan_status IN ('pending', 'clean', 'malware_detected')
  ),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, document_id, version_number),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS document_acl (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  document_id uuid NOT NULL,
  role_code varchar(64) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, document_id, role_code),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunks (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  document_id uuid NOT NULL,
  version_id uuid NOT NULL,
  chunk_index integer NOT NULL,
  page_number integer NOT NULL DEFAULT 1,
  text text NOT NULL,
  acl_version integer NOT NULL,
  classification varchar(32) NOT NULL,
  embedding vector(1536),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, document_id) REFERENCES documents(tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, version_id) REFERENCES document_versions(tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_chunks_tenant_doc_acl ON chunks(tenant_id, document_id, acl_version);

CREATE TABLE IF NOT EXISTS agent_runs (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  agent_code varchar(64) NOT NULL,
  actor_id uuid NOT NULL REFERENCES users(id),
  question text NOT NULL,
  answer text NOT NULL,
  abstained boolean NOT NULL DEFAULT false,
  citations_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  policy_warnings_json jsonb NOT NULL DEFAULT '[]'::jsonb,
  prompt_version varchar(32) NOT NULL,
  model_adapter varchar(80) NOT NULL,
  policy_decision varchar(32) NOT NULL,
  correlation_id varchar(128) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id)
);

CREATE TABLE IF NOT EXISTS tool_calls (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  agent_run_id uuid,
  agent_code varchar(64) NOT NULL,
  tool_name varchar(120) NOT NULL,
  resource_type varchar(64) NOT NULL,
  resource_id varchar(128) NOT NULL,
  arguments_json jsonb NOT NULL DEFAULT '{}'::jsonb,
  risk_tier varchar(8) NOT NULL CHECK (risk_tier IN ('R0', 'R1', 'R2', 'R3')),
  status varchar(32) NOT NULL CHECK (status IN ('allowed', 'denied', 'waiting_approval', 'executed')),
  reason text NOT NULL DEFAULT '',
  action_hash char(64) NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, agent_run_id) REFERENCES agent_runs(tenant_id, id)
);

-- ============================================================================
-- Row-Level Security (Default Deny + FORCE RLS)
-- ============================================================================
DO $$
DECLARE
  tbl text;
  p3_tables text[] := ARRAY[
    'tickets',
    'documents',
    'document_versions',
    'document_acl',
    'chunks',
    'agent_runs',
    'tool_calls'
  ];
BEGIN
  FOREACH tbl IN ARRAY p3_tables LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', tbl);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_policy ON %I', tbl);
    EXECUTE format(
      'CREATE POLICY tenant_isolation_policy ON %I USING (tenant_id = app_current_tenant_id()) WITH CHECK (tenant_id = app_current_tenant_id())',
      tbl
    );
  END LOOP;
END
$$;

COMMIT;
