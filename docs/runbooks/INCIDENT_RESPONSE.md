# Incident Response Runbook (Baseline)

Aligned with `SECURITY.md`. Update owner contacts before pilot/production launch.

1. **Contain:** Disable compromised user membership/session, revoke integration credentials, or toggle per-agent/per-workflow kill switch (Phase 2+).
2. **Revoke:** Rotate signing keys, API keys, and affected OIDC client secrets in Secrets Manager.
3. **Preserve Evidence:** Export immutable `audit_events`, API access logs, correlation IDs, and DB snapshots to restricted evidence storage. Do not alter live tables.
4. **Assess:** Determine blast radius across tenants, data classes, PII/financial records, and AI tool calls.
5. **Notify:** Follow UK/EU GDPR (72-hour window where applicable), India DPDP, and customer contract notification requirements with legal review.
6. **Recover:** Restore from verified PITR backups if data integrity was affected; deploy patched container images with rollback plan.
7. **Review:** Complete blameless post-incident review, update threat model and regression tests.
