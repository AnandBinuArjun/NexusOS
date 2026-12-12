# Integration Status

| Integration | State | Notes |
|---|---|---|
| PostgreSQL 16 + `pgvector` | **VERIFIED (CI)** | All 7 migrations + RLS test pass in GitHub Actions |
| Redis 7 | **CONFIGURED (Compose)** | Not yet wired into API rate-limit/cache backend |
| MinIO / S3 | **CONFIGURED (Compose)** | Document text currently stored in DB; S3 object upload pending |
| Temporal Server | **SCAFFOLD** | Recipe contract in `services/worker/workflows.py`; live worker pending |
| OIDC IdP | **CONFIGURED (JWKS)** | No live external IdP tested |
| Email / WhatsApp / Connect Voice | **MOCK** | Seeded as `mode='mock'`; zero live outbound calls |
| Bedrock / OpenAI / Anthropic / Ollama | **CONFIGURED (Registry)** | Capability/circuit-breaker registry ready; live HTTP invocation pending |
