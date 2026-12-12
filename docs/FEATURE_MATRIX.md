# Feature Matrix

Consolidated view linking directly to [docs/audit/IMPLEMENTATION_STATUS.md](audit/IMPLEMENTATION_STATUS.md) and [README.md](../README.md#product-capabilities).

| Domain | Backend API | DB Migration (`FORCE RLS`) | Next.js UI | Automated Tests |
|---|---|---|---|---|
| Identity, Sessions, CSRF & RBAC | Complete | `0001`, `0007` | `/login`, `/settings/security` | Passing (local + CI) |
| CRM (Accounts, Contacts, Leads, Opps, Activities) | Complete | `0001` | `/crm/leads`, `/crm/accounts`, `/crm/pipeline` | Passing (local + CI) |
| Sales (Quotes, Pricing, Orders) | Complete | `0002` | `/sales/quotes`, `/sales/orders` | Passing (local + CI) |
| Finance (Draft Invoices, Balanced Ledger, Reversals) | Complete | `0002`, `0005` | `/finance/invoices` (GL UI planned) | Passing (local + CI) |
| Approvals (Bound `action_hash`, SoD, Expiry) | Complete | `0002` | `/approvals` | Passing (local + CI) |
| Workflows (State Machine, Kill Switch, DAG Validator) | Complete (Temporal worker planned) | `0002` | `/automations/runs` (builder planned) | Passing (local + CI) |
| Support Inbox | Complete | `0003` | `/support/inbox` | Passing (local + CI) |
| Knowledge & RAG (Quarantine, Extractors, ACL, RRF) | Partial (pgvector live search planned) | `0003` | `/knowledge` | Passing (local + CI) |
| AI Gateway (Provider Registry, Circuit Breakers, Tool Executor) | Partial (live LLM calls optional) | `0003` | `/ai/agents` | Passing (local + CI) |
| Omnichannel Webhooks & Takeover | Sandbox / Mock | `0004` | `/settings/integrations` | Passing (local + CI) |
| Inventory & Procurement | API Complete | `0005` | Planned | Passing (local + CI) |
| Compliance (Consent/Suppression, DSR Legal Hold) | API Complete | `0006` | Planned | Passing (local + CI) |
| Reports & Observability Counters | Partial (OTel exporter planned) | Reads domain tables | `/reports`, `/dashboard`, `/audit` | Passing (local + CI) |
