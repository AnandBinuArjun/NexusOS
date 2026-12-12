# Implementation phases
0: ADRs, threat model, scaffold, CI and local infrastructure. Gate: clean bootstrap and two-tenant isolation test.
1: identity, CRM and audit. Gate: CRUD and object permission E2E.
2: quotes/orders/draft invoices, approval and durable workflows. Gate: enquiry-to-invoice with retry and dedupe tests.
3: support inbox, document ingestion, permission-aware RAG and AI gateway. Gate: grounded answers and adversarial tests.
4: contact centre adapters, automation studio, reporting and observability. Gate: simulated omnichannel flow and failure recovery.
5: inventory/procurement/projects; finance posting after accounting review. Gate: transactional invariants.
6: HR/payroll integrations, marketing, regional compliance, enterprise deployment. Gate: legal/accounting review and security assessment.
Indicative MVP 12–20 weeks for an experienced small team; not a commitment. Do not build all modules concurrently. Prioritise one complete customer journey over superficial screens.
