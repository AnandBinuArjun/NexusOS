# Backup, Restore & Disaster Recovery Runbook

Aligned with `DEPLOYMENT.md`. Proposed pilot targets (**not yet verified via timed restore drill**):
- **Proposed RPO:** 15 minutes (WAL archiving / RDS PITR)
- **Proposed RTO:** 4 hours

## 1. Local Docker Compose Backup & Restore Drill
```bash
# Backup
docker compose exec -T postgres pg_dump -U postgres -Fc nexusos > nexusos_backup.dump

# Restore into fresh verification database
docker compose exec -T postgres createdb -U postgres nexusos_restore_test
docker compose exec -T postgres pg_restore -U postgres -d nexusos_restore_test --no-owner < nexusos_backup.dump

# Verify RLS and table counts
docker compose exec -T postgres psql -U postgres -d nexusos_restore_test -c "\dt"
docker compose exec -T postgres psql -U postgres -d nexusos_restore_test -c "SELECT tablename, rowsecurity FROM pg_tables WHERE schemaname='public' ORDER BY tablename;"
```

## 2. Production AWS Checklist (Pending Deployment Approval)
- Enable RDS automated backups (retention ≥ 14 days) + PITR + KMS encryption.
- Enable S3 object versioning + KMS encryption + public access block.
- Test quarterly restore into isolated non-production VPC and verify tenant RLS isolation (`pytest -m postgres`).
- Record actual measured RPO/RTO after each drill.
