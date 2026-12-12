# Troubleshooting

## 1. PowerShell blocks `npm` (`PSSecurityException`)
Use `npm.cmd` instead of `npm` (or run `.\scripts\dev.ps1 web`).

## 2. `403 CSRF Verification Failed` on Cookie Mutations
Browser `POST`/`PATCH`/`PUT`/`DELETE` requests using the `HttpOnly` `nexusos_session` cookie must include the `X-CSRF-Token` header matching the `nexusos_csrf` cookie. `apps/web/src/lib/api.ts` attaches this automatically when `credentials: "include"` is used.

## 3. `401 Session Invalid` or `401 Unauthenticated`
Run `python -m app.seed` (with `PYTHONPATH=services/api`) to ensure demo personas exist, then sign in again via `/login`.

## 4. `503 Webhook Secret Not Configured`
In staging/production, set per-tenant webhook secrets via `WEBHOOK_SECRET_<TENANT_ID>_<PROVIDER>` environment variables (or Secrets Manager).

## 5. OpenAPI Diff Fails Across Pydantic Versions
Run `python scripts/check_openapi_paths.py` (used in CI) to verify structural operation consistency, and run `python scripts/export_openapi.py` after adding or modifying routes.
