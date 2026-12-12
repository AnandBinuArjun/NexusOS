-- NexusOS Phase 4 PostgreSQL Schema & RLS Migration
-- Omnichannel Contact Centre (conversations, messages), Integrations & Webhooks.
-- Executed by privileged schema owner role: nexusos_migrator.

BEGIN;

CREATE TABLE IF NOT EXISTS conversations (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  channel varchar(32) NOT NULL CHECK (channel IN ('web_chat', 'email', 'whatsapp', 'voice')),
  external_thread_id varchar(200) NOT NULL,
  customer_verified boolean NOT NULL DEFAULT false,
  consent_recorded boolean NOT NULL DEFAULT false,
  status varchar(32) NOT NULL DEFAULT 'open' CHECK (
    status IN ('open', 'ai_assisted', 'human_takeover', 'closed')
  ),
  assigned_to uuid REFERENCES users(id),
  ticket_id uuid,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, channel, external_thread_id),
  FOREIGN KEY (tenant_id, ticket_id) REFERENCES tickets(tenant_id, id)
);

CREATE TABLE IF NOT EXISTS messages (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  conversation_id uuid NOT NULL,
  direction varchar(16) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
  sender_type varchar(16) NOT NULL CHECK (sender_type IN ('customer', 'ai', 'agent')),
  provider_message_id varchar(200) NOT NULL,
  body text NOT NULL,
  channel_metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, provider_message_id),
  FOREIGN KEY (tenant_id, conversation_id) REFERENCES conversations(tenant_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS integration_connections (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  provider varchar(80) NOT NULL,
  display_name varchar(160) NOT NULL,
  mode varchar(32) NOT NULL DEFAULT 'mock' CHECK (mode IN ('mock', 'configured', 'verified_live')),
  status varchar(32) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'revoked')),
  webhook_secret_ref varchar(255) NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  version integer NOT NULL DEFAULT 1,
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, provider)
);

CREATE TABLE IF NOT EXISTS webhook_receipts (
  id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants(id),
  provider varchar(80) NOT NULL,
  delivery_id varchar(200) NOT NULL,
  payload_checksum char(64) NOT NULL,
  signature_valid boolean NOT NULL DEFAULT false,
  status varchar(32) NOT NULL CHECK (status IN ('accepted', 'duplicate', 'rejected')),
  received_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  UNIQUE (tenant_id, provider, delivery_id)
);

DO $$
DECLARE
  tbl text;
  p4_tables text[] := ARRAY[
    'conversations',
    'messages',
    'integration_connections',
    'webhook_receipts'
  ];
BEGIN
  FOREACH tbl IN ARRAY p4_tables LOOP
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
