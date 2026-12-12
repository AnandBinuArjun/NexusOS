# NexusOS Configuration Reference

| Variable | Scope | Default (Local Only) | Production Requirement |
|---|---|---|---|
| `ENVIRONMENT` | API / Scripts | `local` | Must be `production` |
| `DATABASE_URL` | API / Worker | `sqlite:///./nexusos_local_dev.db` | PostgreSQL URL using non-owner `NOBYPASSRLS` role (`nexusos_app`) |
| `MIGRATION_DATABASE_URL` | `scripts/apply_migrations.py` | — | PostgreSQL URL using schema-owner role (`nexusos_migrator`) |
| `REDIS_URL` | API | — | `redis://...` for distributed rate limiting (`RedisRateLimiter`) |
| `ALLOW_LOCAL_DEV_AUTH` | API | `true` | **Must be `false`** (startup refused if `true` in production) |
| `LOCAL_DEV_JWT_SECRET` | API (local/test) | dev placeholder | Ignored in production |
| `OIDC_ISSUER` / `OIDC_JWKS_URL` / `OIDC_AUDIENCE` | API | — | **Required** in production |
| `OIDC_AUTHORIZATION_ENDPOINT` / `OIDC_TOKEN_ENDPOINT` / `OIDC_CLIENT_ID` / `OIDC_REDIRECT_URI` | API | — | Required for browser PKCE flow |
| `CORS_ALLOWED_ORIGINS` | API | `http://localhost:3000` | Explicit allowed HTTPS origin(s); credentials enabled |
| `WEBHOOK_SECRET_<TENANT_ID>_<PROVIDER>` | API | derived dev secret | **Required** per tenant/provider (fails closed `503` in production) |
| `AWS_BEDROCK_REGION` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `OLLAMA_BASE_URL` | AI Gateway | unset (`local` fallback) | Optional, independently configurable |
| `NEXT_PUBLIC_API_BASE_URL` | Web | `http://localhost:8000/api/v1` | Browser-reachable HTTPS API URL |
