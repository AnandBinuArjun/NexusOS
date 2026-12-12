# ADR-0001: Modular Monolith and Repository Layout

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `ARCHITECTURE.md` recommends starting with a modular monolith and splitting services only after measured scaling or isolation needs. `REPOSITORY_STRUCTURE.md` specifies `apps/web/`, `services/api/app/domains/...`, `services/worker/`, `packages/contracts/`, `packages/ui/`, `infra/{compose,terraform}/`, `migrations/`, `tests/`, `docs/{adr,runbooks}/`, `.github/workflows/`. It also lists both root `compose.yaml` and `infra/compose/`.
- **Decision:**
  1. Build a FastAPI modular monolith under `services/api/app/` with explicit domain package boundaries (`identity`, `crm`, `sales`, `finance`, `support`, `inventory`, `procurement`, `hr`, `projects`) and platform packages (`policy`, `integrations`, `rag`, `ai`, `audit`, `core`).
  2. Enforce module boundaries: each domain owns its write model; cross-domain coordination uses service interfaces or domain events via the transactional outbox, never direct cross-module table writes.
  3. Place canonical `compose.yaml` at the repository root and place database init/config assets under `infra/compose/`.
  4. Use `apps/web/` (Next.js App Router + TypeScript) and `packages/contracts/` (checked-in OpenAPI JSON and generated types).
  5. Do not create fake/non-functional implementations for Phase 2–6 modules; keep empty boundary packages with clear `README.md` or docstrings marking them as future phases.
- **Consequences:** Faster vertical slice delivery, lower operational complexity, clean extraction path later.
