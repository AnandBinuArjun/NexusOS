# NexusOS Staging Infrastructure & OIDC/MFA Integration Guide

- **Status:** Reference configuration only (**NOT APPLIED** — zero paid cloud resources provisioned)
- **Developer:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)

## 1. Environment Variables for Staging & Production

Never commit real secrets. Store secrets in AWS Secrets Manager (`nexusos/<env>/runtime`) or equivalent KMS-encrypted vault.

```dotenv
ENVIRONMENT=staging
ALLOW_LOCAL_DEV_AUTH=false
LOG_LEVEL=INFO

# PostgreSQL 16 + pgvector (separate migration owner and NOBYPASSRLS runtime roles)
DATABASE_URL=postgresql+psycopg://nexusos_app:<SECRET>@<PRIVATE_RDS_HOST>:5432/nexusos?sslmode=require
MIGRATION_DATABASE_URL=postgresql+psycopg://nexusos_migrator:<SECRET>@<PRIVATE_RDS_HOST>:5432/nexusos?sslmode=require

# Distributed rate limiting (private TLS Redis)
REDIS_URL=rediss://<PRIVATE_REDIS_HOST>:6379/0

# CORS (explicit HTTPS browser origin only)
CORS_ALLOWED_ORIGINS=https://staging.nexusos.example.com

# OIDC Authorization Code + PKCE (S256) with enforced MFA & verified email
OIDC_ISSUER=https://<YOUR_IDP_DOMAIN>/
OIDC_AUDIENCE=nexusos-api
OIDC_JWKS_URL=https://<YOUR_IDP_DOMAIN>/.well-known/jwks.json
OIDC_AUTHORIZATION_ENDPOINT=https://<YOUR_IDP_DOMAIN>/authorize
OIDC_TOKEN_ENDPOINT=https://<YOUR_IDP_DOMAIN>/oauth/token
OIDC_CLIENT_ID=<PUBLIC_OR_CONFIDENTIAL_CLIENT_ID>
OIDC_CLIENT_SECRET=<OPTIONAL_SECRET_FOR_CONFIDENTIAL_CLIENTS>
OIDC_REDIRECT_URI=https://staging.nexusos.example.com/auth/callback
OIDC_REQUIRE_EMAIL_VERIFIED=true
OIDC_REQUIRE_MFA=true
OIDC_ACR_VALUES=<IDP_MFA_ACR_VALUE>
OIDC_ALLOW_JIT_PROVISIONING=true
```

### Supported IdP Quick Notes
- **Auth0:** Enable MFA (Universal Login), add `https://<domain>/auth/callback` to Allowed Callback URLs, set `OIDC_AUDIENCE` to your API Identifier, and verify `email_verified` + `amr` claims.
- **AWS Cognito:** Use a Hosted UI app client with Authorization Code + PKCE (`S256`), MFA set to `REQUIRED`, callback URL `https://<domain>/auth/callback`, and issuer `https://cognito-idp.<region>.amazonaws.com/<user-pool-id>`.
- **Keycloak:** Configure a confidential or public PKCE (`S256`) client, require OTP/WebAuthn flow, and map `acr`/`amr` and `email_verified` into the ID token.

## 2. Terraform Pre-Flight Review (Do NOT Apply Without Approval)

Before requesting owner approval to apply [main.tf](../infra/terraform/main.tf):
1. Configure an encrypted, versioned remote state backend (S3 + DynamoDB lock) per environment.
2. Copy [staging.tfvars.example](../infra/terraform/staging.tfvars.example) outside git and supply approved values.
3. Run:
   ```bash
   cd infra/terraform
   terraform init
   terraform fmt -check
   terraform validate
   terraform plan -var-file=staging.tfvars
   ```
4. Review cost estimates, confirm **zero public IPs** on RDS/Redis, and verify KMS rotation is enabled.
5. After approved deployment, run:
   - `python scripts/apply_migrations.py` using `MIGRATION_DATABASE_URL`
   - Smoke check: `GET /healthz`, `GET /readyz`, `GET /api/v1/auth/config` (`dev_auth_enabled` must be `false`)
   - Playwright E2E against staging: `tests/e2e/onboarding.spec.ts`

## 3. Rollback Checklist
- Pin immutable container image digests (never `:latest`).
- On failed smoke test, revert ECS/container task definition to the previous image digest.
- Database migrations `0001`–`0010` are forward-only; test backup restore from RDS automated snapshots before irreversible schema changes.
