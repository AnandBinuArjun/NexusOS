# NexusOS Durable Worker (`services/worker`)

Temporal-compatible worker boundary for durable execution of versioned workflow recipes (Phase 2+).

- In local zero-dependency mode, workflow runs persist state transitions directly in PostgreSQL/SQLite via `services/api/app/domains/workflows/router.py`.
- When Temporal is started via `docker compose --profile phase2 up`, this worker polls the `nexusos-workflows` task queue and executes `enquiry_to_invoice_workflow` with transient-only retry policies and idempotency keys.
- **Safety guarantee:** No live payments, external emails, or autonomous R2/R3 actions occur without a verified bound approval record.
