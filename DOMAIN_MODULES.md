# Domain boundaries
| Module | Entities | Rules / acceptance |
|---|---|---|
| CRM | account, contact, lead, opportunity, activity | dedupe by tenant and verified identifiers; explicit stage history |
| Sales | quote, quote line, order, contract | version quotes; acceptance binds exact version; price server-calculated |
| Finance | invoice, payment, journal, expense | decimal money; balanced postings; immutable posted entries; reversal not deletion |
| Inventory | SKU, warehouse, movement, reservation | atomic reservation; no negative stock unless policy allows |
| Procurement | supplier, requisition, PO, receipt | approval limits; three-way match PO/receipt/invoice |
| HR | employee, leave, onboarding | field-level privacy; no autonomous hiring or dismissal |
| Payroll | pay run, payslip, export | jurisdiction adapter; dual approval; no autonomous disbursement |
| Projects | project, task, timesheet | scoped membership; approved timesheets feed billing |
| Support | ticket, conversation, SLA | assignment, escalation, customer-visible status |
| Marketing | campaign, consent, segment | suppression lists and opt-out enforcement |
| Documents | document, version, ACL | malware scan, classification, retention |
| GRC | risk, control, evidence | evidence provenance and reviewer sign-off |
| BI | metric, report, snapshot | defined metric grain, tenant filtering, freshness |
Each module owns its write model; other modules use service contracts/events. No direct cross-module table writes.
