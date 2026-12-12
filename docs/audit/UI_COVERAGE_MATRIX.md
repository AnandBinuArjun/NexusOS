# UI Coverage Matrix (`apps/web/src/app/`)

| Route | Status | Backend API Wired | Notes |
|---|---|---|---|
| `/login` | Implemented | `GET /auth/dev-personas`, `POST /auth/dev-token` | `HttpOnly` cookie session; clearly labelled local dev only |
| `/dashboard` | Implemented | `GET /dashboard/summary` | Live DB counts & freshness badge |
| `/crm/leads` | Implemented | `GET/POST /leads`, `PATCH /leads/{id}` | Deduplication feedback, search, filter |
| `/crm/accounts` | Implemented | `GET/POST /accounts` | Create & list; detail page planned |
| `/crm/pipeline` | Implemented | `GET/POST /opportunities`, `PATCH /opportunities/{id}` | `If-Match` concurrency & stage updates |
| `/sales/quotes` | Implemented | `GET/POST /quotes`, `/submit`, `/accept` | Server-calculated `Decimal` totals |
| `/sales/orders` | Implemented | `GET /orders`, `POST /invoices` | Generates draft invoice |
| `/finance/invoices` | Implemented | `GET /invoices` | Draft-only badge (unposted) |
| `/approvals` | Implemented | `GET /approvals`, `POST /approvals/{id}/decisions` | Shows `action_hash` prefix, SoD errors |
| `/automations/runs` | Implemented | `GET /workflows`, `/toggle`, `GET /runs` | Per-workflow kill switch + step timeline |
| `/support/inbox` | Implemented | `GET/POST /tickets`, `PATCH /tickets/{id}` | Status updates with `If-Match` |
| `/knowledge` | Implemented | `GET/POST /documents`, `/revoke` | Quarantine scan & ACL badges |
| `/ai/agents` | Implemented | `POST /ai/query` | Citations, abstention & injection warnings |
| `/reports` | Implemented | `GET /reports/overview` | Live tenant-scoped metrics |
| `/audit` | Implemented | `GET /audit` | Handles `403` honestly for non-auditors |
| `/settings/integrations` | Implemented | `GET /integrations` | Honest `mock` mode badges |
| `/settings/security` | Implemented | `GET /auth/me`, `/tenants/current/members`, `/roles` | Permissions & role matrix |
| `/automations/builder`, Inventory, GL, Procurement, Projects, HR | **Missing** | APIs partially/not built | Scheduled P1–P3 |
