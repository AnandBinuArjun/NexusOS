# API contracts
REST /api/v1, OpenAPI generated and checked into repo. OIDC bearer token; active tenant selected only from verified memberships. Cursor pagination; RFC 9457 problem responses; 401 unauthenticated, 403 forbidden, 409 version conflict, 422 invalid input, 429 rate limit. Idempotency-Key required for create/execute actions; bind to actor, tenant, route and request hash. If-Match for updates.
| Method/path | Request / response |
|---|---|
| POST /leads | source, contact, intent -> lead ID/status |
| GET /opportunities | cursor, stage -> items,next_cursor |
| POST /quotes | opportunity_id, lines -> draft quote/version |
| POST /quotes/{id}/submit | version -> approval ID or approved state |
| POST /quotes/{id}/accept | acceptance evidence, version -> order ID |
| POST /invoices | order_id -> draft invoice |
| POST /tickets | subject, body, account_id -> ticket |
| POST /documents | metadata -> scoped upload URL |
| POST /ai/query | question, context IDs -> answer,citations,abstained,run_id |
| POST /workflows/{id}/runs | version,input -> run ID |
| POST /approvals/{id}/decisions | decision,reason,action_hash -> status |
| GET /runs/{id} | status, steps, errors |
| POST /webhooks/{provider} | signed raw body -> 202 after durable receipt |
Validate every referenced ID against tenant and resource permissions. SSE for run progress with reconnect cursor; never stream secrets. Publish JSON schemas and contract tests.
