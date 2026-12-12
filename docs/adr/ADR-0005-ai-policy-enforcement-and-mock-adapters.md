# ADR-0005: Deterministic AI Policy Enforcement and Mock Adapters

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `AI_AGENTS.md`, `AI_GOVERNANCE.md`, `INTEGRATIONS.md`, and `AGENTS.md` prohibit LLMs from having direct SQL/shell access, executing payments/external messages, or bypassing policy/approval gates.
- **Decision:**
  1. All AI-generated actions (Phase 3+) must pass through a deterministic Policy & Tool Executor that validates JSON schema, user delegation, tenant boundary, RBAC/ABAC permission, resource version, and risk tier (`R0`–`R3`).
  2. Approvals bind canonical SHA-256 `action_hash`, `resource_version`, `expiry`, `tenant_id`, and `approver_id`; self-approval on restricted actions is prohibited.
  3. Default all external integrations (email, payments, voice, WhatsApp, LLM providers) to mock/sandbox adapters in local and CI environments. Clearly distinguish `mock`, `configured`, and `verified_live` states.
  4. Phase 0–1 implements only the typed policy interfaces (`services/api/app/policy/`) and risk-tier enums—no live LLM calls or fake AI chat endpoints.
- **Consequences:** Zero unsafe autonomous side effects; full auditability and deterministic enforcement before AI features are enabled.
