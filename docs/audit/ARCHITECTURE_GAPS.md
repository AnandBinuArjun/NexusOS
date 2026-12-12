# NexusOS Architecture Gaps

1. **Session & Identity Boundary:** API currently validates stateless JWTs only. Adding a tenant-scoped `sessions` table (`0007_phase1_hardening_sessions_webhooks.sql`) enables immediate revocation, CSRF token verification, and secure cookie auth for the Next.js UI.
2. **Durable Workflow Orchestration:** `services/api/app/domains/workflows/router.py` persists `workflow_runs` and `step_runs` synchronously in-request. Production requires a live Temporal worker connected to `nexusos-workflows` with crash/restart recovery tests and a React Flow visual builder (Phase 3).
3. **Production Vector Retrieval:** PostgreSQL migration `0003` provisions `vector(1536)`, while `rag/service.py` performs lexical token scoring. Production requires configurable embedding providers, pgvector cosine similarity + hybrid RRF reranking, and PDF/DOCX/MD/CSV/HTML extractors (Phase 4).
4. **Multi-Provider AI Gateway:** Only `local-extractive-grounded-v1` exists. Need provider abstraction for Bedrock, OpenAI-compatible, Anthropic-compatible, and Ollama with token/cost accounting, quotas, circuit breakers, and fallback policies (Phase 5).
5. **Observability Pipeline:** Correlation IDs and redacted JSON logs exist. Need OpenTelemetry SDK trace exporter, Prometheus/OTLP metrics endpoint, and worker health probes (Phase 9).
6. **Frontend Data Layer & Completeness:** UI pages for Inventory, Procurement, General Ledger, Contact Centre workspace, and React Flow workflow builder are not yet built (Phase 7).
