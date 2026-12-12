# NexusOS API Reference

> Auto-generated from [`packages/contracts/openapi.json`](../packages/contracts/openapi.json) using `scripts/generate_api_reference.py`. **Never edit manually.**

- **Base URL (local):** `http://localhost:8000`
- **Total Operations:** `103`
- **Error Format:** RFC 9457 (`application/problem+json`) with `correlation_id`
- **Auth:** `HttpOnly` cookie (`nexusos_session`) + `X-CSRF-Token` on mutations, **or** `Authorization: Bearer <token>`
- **Concurrency & Idempotency:** `Idempotency-Key` on create actions; `If-Match: "<version>"` on updates

## Example Request (cURL)
```bash
curl -s http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <TOKEN>" \
  -H "X-Tenant-Id: acme-demo"
```

## AI Gateway

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/ai/providers` | List Ai Providers |
| `POST` | `/api/v1/ai/query` | Query Knowledge |
| `GET` | `/api/v1/ai/runs` | List Agent Runs |
| `POST` | `/api/v1/ai/tools/execute` | Propose Tool Execution |

## Approvals

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/approvals` | List Approvals |
| `POST` | `/api/v1/approvals/{approval_id}/decisions` | Decide Approval |

## Audit

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/audit` | List Audit Events |
| `GET` | `/api/v1/audit/outbox` | List Outbox Events |

## CRM

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/accounts` | List Accounts |
| `POST` | `/api/v1/accounts` | Create Account |
| `GET` | `/api/v1/accounts/{account_id}` | Get Account |
| `PATCH` | `/api/v1/accounts/{account_id}` | Update Account |
| `GET` | `/api/v1/activities` | List Activities |
| `POST` | `/api/v1/activities` | Create Activity |
| `GET` | `/api/v1/contacts` | List Contacts |
| `POST` | `/api/v1/contacts` | Create Contact |
| `GET` | `/api/v1/dashboard/summary` | Get Dashboard Summary |
| `GET` | `/api/v1/leads` | List Leads |
| `POST` | `/api/v1/leads` | Create Lead |
| `GET` | `/api/v1/leads/{lead_id}` | Get Lead |
| `PATCH` | `/api/v1/leads/{lead_id}` | Update Lead |
| `GET` | `/api/v1/opportunities` | List Opportunities |
| `POST` | `/api/v1/opportunities` | Create Opportunity |
| `GET` | `/api/v1/opportunities/{opportunity_id}` | Get Opportunity |
| `PATCH` | `/api/v1/opportunities/{opportunity_id}` | Update Opportunity |
| `GET` | `/api/v1/opportunities/{opportunity_id}/history` | Get Opportunity History |

## Compliance & Marketing

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/compliance/dsr` | List Dsrs |
| `POST` | `/api/v1/compliance/dsr` | Create Dsr |
| `POST` | `/api/v1/compliance/dsr/{dsr_id}/review` | Review Dsr |
| `GET` | `/api/v1/marketing/consents` | List Consents |
| `POST` | `/api/v1/marketing/consents` | Upsert Consent |
| `GET` | `/api/v1/marketing/suppression-check` | Check Suppression |

## Contact Centre & Integrations

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/conversations` | List Conversations |
| `GET` | `/api/v1/conversations/{conversation_id}/messages` | List Conversation Messages |
| `POST` | `/api/v1/conversations/{conversation_id}/takeover` | Agent Takeover |
| `GET` | `/api/v1/integrations` | List Integrations |
| `POST` | `/api/v1/webhooks/{provider}` | Receive Signed Webhook |

## Finance

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/invoices` | List Invoices |
| `POST` | `/api/v1/invoices` | Create Draft Invoice |
| `GET` | `/api/v1/invoices/{invoice_id}` | Get Invoice |

## Finance Ledger

| Method | Path | Summary |
|---|---|---|
| `POST` | `/api/v1/journals` | Post Journal Entry |
| `GET` | `/api/v1/journals/{entry_id}` | Get Journal Entry |
| `POST` | `/api/v1/journals/{entry_id}/reverse` | Reverse Journal Entry |

## Identity

| Method | Path | Summary |
|---|---|---|
| `DELETE` | `/api/v1/auth/account` | Delete My Account |
| `POST` | `/api/v1/auth/account/deactivate` | Deactivate My Account |
| `GET` | `/api/v1/auth/config` | Get Auth Config |
| `GET` | `/api/v1/auth/dev-personas` | List Dev Personas |
| `POST` | `/api/v1/auth/dev-token` | Issue Dev Token |
| `POST` | `/api/v1/auth/logout` | Logout |
| `GET` | `/api/v1/auth/me` | Get Me |
| `GET` | `/api/v1/auth/oidc/callback` | Oidc Callback |
| `GET` | `/api/v1/auth/oidc/login` | Oidc Login |
| `GET` | `/api/v1/auth/sessions` | List My Sessions |
| `POST` | `/api/v1/auth/sessions/revoke-all` | Revoke All Sessions |
| `POST` | `/api/v1/auth/switch-tenant` | Switch Tenant |
| `GET` | `/api/v1/roles` | List Roles Matrix |
| `GET` | `/api/v1/tenants` | List My Tenants |
| `GET` | `/api/v1/tenants/current/members` | List Current Tenant Members |

## Inventory & Procurement

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/inventory` | List Inventory Items |
| `POST` | `/api/v1/inventory` | Create Inventory Item |
| `POST` | `/api/v1/inventory/{item_id}/reserve` | Reserve Stock |
| `GET` | `/api/v1/purchase-orders` | List Purchase Orders |
| `POST` | `/api/v1/purchase-orders` | Create Purchase Order |

## Knowledge & Documents

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/documents` | List Documents |
| `POST` | `/api/v1/documents` | Ingest Document |
| `POST` | `/api/v1/documents/{document_id}/revoke` | Revoke Document |

## Onboarding & Invitations

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/invitations` | List Invitations |
| `POST` | `/api/v1/invitations` | Create Invitation |
| `POST` | `/api/v1/invitations/accept` | Accept Invitation |
| `DELETE` | `/api/v1/invitations/{invitation_id}` | Revoke Invitation |
| `POST` | `/api/v1/onboarding/workspaces` | Create Workspace |
| `DELETE` | `/api/v1/tenants/current/members/{user_id}` | Deactivate Member |
| `PATCH` | `/api/v1/tenants/current/members/{user_id}/role` | Update Member Role |

## Projects & HR

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/hr/employees` | List Employees |
| `POST` | `/api/v1/hr/employees` | Create Employee |
| `GET` | `/api/v1/hr/leave` | List Leave Requests |
| `POST` | `/api/v1/hr/leave` | Request Leave |
| `POST` | `/api/v1/hr/leave/{leave_id}/decide` | Decide Leave |
| `GET` | `/api/v1/projects` | List Projects |
| `POST` | `/api/v1/projects` | Create Project |
| `GET` | `/api/v1/projects/{project_id}/tasks` | List Project Tasks |
| `POST` | `/api/v1/projects/{project_id}/tasks` | Create Project Task |

## Reports & Observability

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/observability/metrics` | Get Observability Metrics |
| `GET` | `/api/v1/reports/overview` | Get Reports Overview |

## Sales

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/orders` | List Orders |
| `GET` | `/api/v1/orders/{order_id}` | Get Order |
| `GET` | `/api/v1/quotes` | List Quotes |
| `POST` | `/api/v1/quotes` | Create Quote |
| `GET` | `/api/v1/quotes/{quote_id}` | Get Quote |
| `POST` | `/api/v1/quotes/{quote_id}/accept` | Accept Quote |
| `POST` | `/api/v1/quotes/{quote_id}/submit` | Submit Quote |

## Support

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/tickets` | List Tickets |
| `POST` | `/api/v1/tickets` | Create Ticket |
| `GET` | `/api/v1/tickets/{ticket_id}` | Get Ticket |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | Update Ticket |

## System

| Method | Path | Summary |
|---|---|---|
| `GET` | `/healthz` | Healthz |
| `GET` | `/readyz` | Readyz |

## Workflows

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/v1/runs` | List Workflow Runs |
| `GET` | `/api/v1/runs/{run_id}` | Get Workflow Run |
| `GET` | `/api/v1/workflows` | List Workflows |
| `POST` | `/api/v1/workflows/validate` | Validate Dag Endpoint |
| `POST` | `/api/v1/workflows/{workflow_id}/runs` | Start Workflow Run |
| `POST` | `/api/v1/workflows/{workflow_id}/toggle` | Toggle Workflow |
