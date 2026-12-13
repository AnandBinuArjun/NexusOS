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
    oidc_id_token_audience: str = ""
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
    public_app_url: str = "http://localhost:3000"

    # Public Beta Controls
    registration_mode: Literal["open", "invite_only", "closed"] = "open"
    max_workspaces_per_user: int = Field(default=5, ge=1, le=100)
    max_members_per_workspace: int = Field(default=50, ge=1, le=10000)
    max_pending_invitations_per_workspace: int = Field(default=25, ge=1, le=1000)

    # Transactional Email (fail-closed 'disabled' unless explicitly authorised)
    email_provider: Literal["disabled", "sandbox", "resend"] = "sandbox"
    email_api_key: str = ""
    email_from_address: str = ""

    @model_validator(mode="after")
    def validate_production_guards(self) -> Settings:
        if self.environment not in {"staging", "production"}:
            return self
        env_label = self.environment.upper()
        if self.allow_local_dev_auth:
            raise ValueError(
                f"SECURITY VIOLATION: ALLOW_LOCAL_DEV_AUTH must be false when ENVIRONMENT={env_label}."
            )
        if self.database_url.startswith("sqlite"):
            raise ValueError(
                f"SECURITY VIOLATION: SQLite is prohibited in {self.environment}; configure PostgreSQL with RLS."
            )
        required_oidc = {
            "OIDC_ISSUER": self.oidc_issuer,
            "OIDC_JWKS_URL": self.oidc_jwks_url,
            "OIDC_AUTHORIZATION_ENDPOINT": self.oidc_authorization_endpoint,
            "OIDC_TOKEN_ENDPOINT": self.oidc_token_endpoint,
            "OIDC_REDIRECT_URI": self.oidc_redirect_uri,
        }
        missing = [k for k, v in required_oidc.items() if not v]
        if missing:
            raise ValueError(
                f"Missing required {self.environment} OIDC settings: {', '.join(missing)}."
            )
        non_https = [k for k, v in required_oidc.items() if not v.startswith("https://")]
        if non_https:
            raise ValueError(
                f"SECURITY VIOLATION: {env_label} OIDC endpoints must use HTTPS: {', '.join(non_https)}."
            )
        if not self.oidc_client_id:
            raise ValueError(f"OIDC_CLIENT_ID must be configured when ENVIRONMENT={env_label}.")
        if "*" in self.cors_origins_list:
            raise ValueError(f"SECURITY VIOLATION: Wildcard CORS origin '*' is prohibited in {self.environment}.")
        if not self.public_app_url.startswith("https://"):
            raise ValueError(f"SECURITY VIOLATION: PUBLIC_APP_URL must use HTTPS in {self.environment}.")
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
