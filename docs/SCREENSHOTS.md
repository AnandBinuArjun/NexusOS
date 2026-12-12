# Product Screenshots

> **Integrity Notice:** No artificial, mock-up, or fabricated screenshots are committed to this repository. Every image placed in `docs/assets/screenshots/` must be captured from the live running NexusOS application using Playwright.

## Reproducible Capture Script
Run [`scripts/capture_screenshots.ts`](../scripts/capture_screenshots.ts) once the API (`:8000`), seeded demo database, and Next.js frontend (`:3000`) are running:

```bash
npm install --no-save @playwright/test
npx playwright install chromium
npx ts-node scripts/capture_screenshots.ts
```

## Current Capture Status
- **Environment blocker:** Local Playwright browser binaries and outbound npm registry access are unavailable in the current build sandbox, so PNG screenshots could not be captured during this run.
- **Target routes configured in script:**
  - `/login` → `docs/assets/screenshots/authentication/login.png`
  - `/dashboard` → `docs/assets/screenshots/dashboard/dashboard.png`
  - `/crm/leads` → `docs/assets/screenshots/crm/leads.png`
  - `/crm/accounts` → `docs/assets/screenshots/crm/accounts.png`
  - `/crm/pipeline` → `docs/assets/screenshots/crm/pipeline.png`
  - `/sales/quotes` → `docs/assets/screenshots/sales/quotes.png`
  - `/sales/orders` → `docs/assets/screenshots/sales/orders.png`
  - `/finance/invoices` → `docs/assets/screenshots/finance/invoices.png`
  - `/support/inbox` → `docs/assets/screenshots/support/inbox.png`
  - `/knowledge` → `docs/assets/screenshots/knowledge/knowledge.png`
  - `/ai/agents` → `docs/assets/screenshots/ai/ai-gateway.png`
  - `/approvals` → `docs/assets/screenshots/security/approvals.png`
  - `/automations/runs` → `docs/assets/screenshots/automation/workflow-runs.png`
  - `/reports` → `docs/assets/screenshots/analytics/reports.png`
  - `/audit` → `docs/assets/screenshots/security/audit.png`
  - `/settings/integrations` → `docs/assets/screenshots/settings/integrations.png`
  - `/settings/security` → `docs/assets/screenshots/settings/security.png`
