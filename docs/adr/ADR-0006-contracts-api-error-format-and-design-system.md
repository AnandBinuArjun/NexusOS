# ADR-0006: API Error Format, OpenAPI Contracts, and Design System

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `API_CONTRACTS.md` mandates REST `/api/v1`, RFC 9457 Problem Details responses, cursor pagination, and checked-in OpenAPI schemas. `DESIGN_SYSTEM.md` defines the light enterprise palette (`#F8FAFC` background, `#FFFFFF` surface, `#0F172A` text, `#475569` muted, `#1D4ED8` primary, `#CBD5E1` border).
- **Decision:**
  1. All API errors return `application/problem+json` conforming to RFC 9457 (`type`, `title`, `status`, `detail`, `instance`, `correlation_id`, optional `errors`).
  2. List endpoints use opaque cursor pagination returning `{ "items": [...], "next_cursor": string | null }`.
  3. `scripts/export_openapi.py` exports FastAPI's schema to `packages/contracts/openapi.json`; CI verifies no drift.
  4. `apps/web/` defines semantic CSS variables matching `DESIGN_SYSTEM.md`, Inter/system font stack, 4px spacing base, 8px border radius, WCAG 2.2 AA conscious contrast, text+colour status indicators, and full loading/empty/error/forbidden/offline states.
- **Consequences:** Strict frontend/backend contract alignment, consistent error handling, accessible enterprise UI.
