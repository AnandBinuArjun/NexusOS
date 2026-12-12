from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"

    # Default local SQLite fallback ONLY for zero-dependency local dev/test when Postgres is absent.
    # Docker Compose, staging, and production MUST use PostgreSQL with nexusos_app (NOBYPASSRLS).
    database_url: str = "sqlite:///./nexusos_local_dev.db"
    migration_database_url: str | None = None

    allow_local_dev_auth: bool = True
    local_dev_jwt_secret: str = Field(
        default="local-only-insecure-dev-secret-change-before-use-32c",
        min_length=32,
    )
    local_dev_jwt_issuer: str = "https://local-dev.nexusos.invalid"

    oidc_issuer: str = ""
    oidc_audience: str = "nexusos-api"
    oidc_jwks_url: str = ""
    oidc_authorization_endpoint: str = ""
    oidc_token_endpoint: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    oidc_redirect_uri: str = ""
    oidc_acr_values: str = ""
    oidc_require_email_verified: bool = True
    oidc_require_mfa: bool = False
    oidc_allow_jit_provisioning: bool = True

    cors_allowed_origins: str = "http://localhost:3000"

    @model_validator(mode="after")
    def validate_production_guards(self) -> Settings:
        if self.environment == "production" and self.allow_local_dev_auth:
            raise ValueError(
                "SECURITY VIOLATION: ALLOW_LOCAL_DEV_AUTH must be false when ENVIRONMENT=production."
            )
        if self.environment == "production" and self.database_url.startswith("sqlite"):
            raise ValueError(
                "SECURITY VIOLATION: SQLite is prohibited in production; configure PostgreSQL with RLS."
            )
        if self.environment == "production" and (not self.oidc_issuer or not self.oidc_jwks_url):
            raise ValueError(
                "OIDC_ISSUER and OIDC_JWKS_URL must be configured when ENVIRONMENT=production."
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
