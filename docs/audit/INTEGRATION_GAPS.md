# NexusOS Integration Gaps

| Integration | Current Mode | Gap | Next Milestone |
|---|---|---|---|
| OIDC IdP (Cognito / Entra / Okta / Keycloak) | JWKS verifier implemented; local dev issuer used locally | Needs live IdP test & PKCE cookie flow | Phase 1 |
| PostgreSQL 16 + `pgvector` | Migrations `0001`–`0006` passed in CI | `test_rls_postgres.py` execution blocked by OpenAPI diff step | Phase 1 |
| Redis | In `compose.yaml` & CI services | Not yet wired into API for rate limits/cache | Phase 1 / 9 |
| Temporal | `phase2` profile in `compose.yaml`; recipe spec in `services/worker/workflows.py` | No live worker startup or crash-recovery test | Phase 3 |
| MinIO / S3 Object Storage | In `compose.yaml`; Terraform S3 skeleton | Document ingestion currently stores `content_text` in DB | Phase 4 |
| SMTP / Email Sandbox | Mock seed row (`email_sandbox`) | No live SMTP adapter or outbound approval send | Phase 6 |
| WhatsApp Business | Mock seed row (`whatsapp_mock`) | Per-tenant webhook secrets & outbound adapter | Phase 1 / 6 |
| Amazon Connect / Lex | Mock seed row (`connect_voice_mock`) | Simulated inbound/outbound only; no voice transcription | Phase 6 |
| LLM Providers (Bedrock/OpenAI/Anthropic/Ollama) | Local deterministic adapter only | Provider abstraction, budgets & streaming | Phase 5 |
