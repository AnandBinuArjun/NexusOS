# NexusOS Terraform Reference (`infra/terraform`)

Skeleton only — **no infrastructure has been provisioned or deployed**.

- Target architecture (`DEPLOYMENT.md`): ECS/Fargate, private RDS PostgreSQL (no public IP, KMS encrypted, PITR backups), ElastiCache Redis, versioned S3 with KMS & public access block, ALB/WAF, CloudWatch, Secrets Manager.
- Production deployments require explicit approval, separate dev/staging/prod credentials, restore drills (proposed RPO 15 min / RTO 4 hours), and passing security/DAST gates.
