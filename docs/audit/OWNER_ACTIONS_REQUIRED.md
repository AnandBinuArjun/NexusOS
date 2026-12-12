# NexusOS Owner Actions Required

- **Developer / Owner:** Anand Binu Arjun (ABARJUN.ONLINE) · [ANANDBINUARJUN@ZOHOMAIL.EU](mailto:ANANDBINUARJUN@ZOHOMAIL.EU)
- **Purpose:** Single register of external credentials, approvals, and legal/governance decisions that cannot be executed autonomously.

| # | Decision / Credential | Affected Gate | Status | Notes / Action |
|---|---|---|---|---|
| 1 | External OIDC + MFA Identity Provider (Auth0 / Cognito / Keycloak / Entra) | Live OIDC & MFA | **PENDING** | Supply HTTPS issuer, JWKS, authorize/token URLs, client ID/secret, and redirect URI via secret manager (never commit). See [STAGING_OIDC_AND_INFRA_GUIDE.md](../STAGING_OIDC_AND_INFRA_GUIDE.md). |
| 2 | AWS staging account & `terraform apply` approval | Staging Deployment & HTTPS | **PENDING** | Review [main.tf](../../infra/terraform/main.tf) and estimated costs before authorising apply. |
| 3 | Transactional email provider credentials (Resend / SES) + SPF/DKIM/DMARC DNS | Live Invitation Email | **PENDING** | Set `EMAIL_PROVIDER=resend`, `EMAIL_API_KEY`, `EMAIL_FROM_ADDRESS` via secret manager; verify two authorised test inboxes. |
| 4 | Repository `LICENSE` selection | Release Governance | **PENDING** | Choose licence (MIT, Apache-2.0, AGPL-3.0, or proprietary). All rights reserved until assigned. |
| 5 | Independent penetration test & legal/DPO review | Public Beta / GA Approval | **PENDING** | Required before onboarding external customers with real sensitive data. |
| 6 | Explicit release approval for `v0.1.0-beta.1` | Public Release | **PENDING** | Do not tag/publish until P0 gates above are resolved or formally risk-accepted. |
