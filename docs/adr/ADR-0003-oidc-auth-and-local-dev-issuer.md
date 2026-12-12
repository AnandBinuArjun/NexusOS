# ADR-0003: OIDC Identity Verification and Local Development Issuer

- **Status:** Accepted
- **Date:** 2026-12-12
- **Context:** `API_CONTRACTS.md` and `SECURITY.md` mandate OIDC bearer tokens with MFA/SSO and verified tenant membership. `DEPLOYMENT.md` omits an OIDC container from the baseline Docker Compose stack, creating a gap for local dev and automated E2E tests.
- **Decision:**
  1. Production and staging always validate RS256/ES256 OIDC JWTs against the configured `OIDC_ISSUER` / `OIDC_JWKS_URL` and `OIDC_AUDIENCE`.
  2. For local development and automated tests only, provide an explicit local dev token issuer (`POST /api/v1/auth/dev-token`) gated by **both** `ENVIRONMENT in {"local", "test"}` and `ALLOW_LOCAL_DEV_AUTH=true`. The application refuses to start if `ALLOW_LOCAL_DEV_AUTH=true` while `ENVIRONMENT=production`.
  3. The UI login screen clearly labels the dev persona switcher as `LOCAL DEV / TEST ONLY — NOT PRODUCTION OIDC`.
  4. Active tenant context is resolved strictly from verified active rows in `memberships` (using the `X-Tenant-Id` header or the user's sole/default active membership). Requesting a tenant without active membership returns `403 Forbidden`.
  5. All secrets and signing keys come from environment variables / secrets manager; never hardcode production credentials.
- **Consequences:** Clean OIDC integration path for AWS Cognito/Okta/Keycloak/Entra ID without blocking local development or leaking test auth into production.
