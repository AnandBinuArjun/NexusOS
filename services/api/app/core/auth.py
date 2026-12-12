from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Callable

import jwt
from fastapi import Depends, Header, Request
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db, set_tenant_context, set_user_context
from app.db.models import Membership, Permission, Role, RolePermission, Tenant, User


@dataclass(frozen=True)
class Principal:
    user_id: str
    oidc_subject: str
    email: str
    full_name: str
    tenant_id: str
    tenant_slug: str
    tenant_name: str
    role_code: str
    permissions: frozenset[str]
    correlation_id: str


@lru_cache(maxsize=4)
def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url)


def create_local_dev_token(*, oidc_subject: str, email: str, expires_minutes: int = 120) -> str:
    """Issue a signed JWT strictly for local development and automated tests."""
    settings = get_settings()
    if settings.environment not in {"local", "test"} or not settings.allow_local_dev_auth:
        raise ProblemError(
            status=403,
            title="Forbidden",
            detail="Local development token issuer is disabled in this environment.",
            error_type="https://nexusos.invalid/problems/dev-auth-disabled",
        )
    now = datetime.now(timezone.utc)
    payload = {
        "sub": oidc_subject,
        "email": email,
        "iss": settings.local_dev_jwt_issuer,
        "aud": settings.oidc_audience,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.local_dev_jwt_secret, algorithm="HS256")


def decode_bearer_token(authorization: str | None) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise ProblemError(
            status=401,
            title="Unauthenticated",
            detail="Missing or invalid Authorization bearer token.",
            error_type="https://nexusos.invalid/problems/unauthenticated",
        )
    token = authorization[7:].strip()
    if not token:
        raise ProblemError(
            status=401,
            title="Unauthenticated",
            detail="Empty bearer token.",
            error_type="https://nexusos.invalid/problems/unauthenticated",
        )

    settings = get_settings()
    try:
        if settings.allow_local_dev_auth and settings.environment in {"local", "test"}:
            return jwt.decode(
                token,
                settings.local_dev_jwt_secret,
                algorithms=["HS256"],
                audience=settings.oidc_audience,
                issuer=settings.local_dev_jwt_issuer,
            )
        if not settings.oidc_jwks_url or not settings.oidc_issuer:
            raise ProblemError(
                status=500,
                title="Auth Misconfigured",
                detail="OIDC JWKS/issuer not configured.",
            )
        signing_key = _get_jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer,
        )
    except ProblemError:
        raise
    except jwt.PyJWTError as exc:
        raise ProblemError(
            status=401,
            title="Unauthenticated",
            detail=f"Token verification failed: {exc}",
            error_type="https://nexusos.invalid/problems/invalid-token",
        ) from exc


def get_current_user(
    authorization: str | None = Header(default=None, alias="Authorization"),
    db: Session = Depends(get_db),
) -> User:
    claims = decode_bearer_token(authorization)
    subject = str(claims.get("sub") or "")
    if not subject:
        raise ProblemError(status=401, title="Unauthenticated", detail="Token missing 'sub' claim.")
    user = db.execute(select(User).where(User.oidc_subject == subject)).scalar_one_or_none()
    if user is None or user.status != "active":
        raise ProblemError(
            status=401,
            title="Unauthenticated",
            detail="User not found or inactive.",
            error_type="https://nexusos.invalid/problems/user-inactive",
        )
    set_user_context(db, user.id)
    return user


def get_principal(
    request: Request,
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-Id"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Principal:
    set_user_context(db, user.id)
    memberships = db.execute(
        select(Membership, Tenant, Role)
        .join(Tenant, Tenant.id == Membership.tenant_id)
        .join(Role, Role.id == Membership.role_id)
        .where(
            Membership.user_id == user.id,
            Membership.status == "active",
            Tenant.status == "active",
        )
        .order_by(Tenant.slug.asc())
    ).all()

    if not memberships:
        raise ProblemError(
            status=403,
            title="Forbidden",
            detail="User has no active tenant memberships.",
            error_type="https://nexusos.invalid/problems/no-membership",
        )

    selected = None
    if x_tenant_id:
        for m, t, r in memberships:
            if t.id == x_tenant_id or t.slug == x_tenant_id:
                selected = (m, t, r)
                break
        if selected is None:
            raise ProblemError(
                status=403,
                title="Forbidden",
                detail="Requested tenant is not accessible to this user.",
                error_type="https://nexusos.invalid/problems/tenant-forbidden",
            )
    else:
        selected = memberships[0]

    _membership, tenant, role = selected
    perm_rows = db.execute(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .where(RolePermission.role_id == role.id)
    ).scalars().all()

    # Transaction-local RLS tenant context set ONLY after active membership validation.
    set_tenant_context(db, tenant.id, user_id=user.id)

    correlation_id = getattr(request.state, "correlation_id", "unknown")
    return Principal(
        user_id=user.id,
        oidc_subject=user.oidc_subject,
        email=user.email,
        full_name=user.full_name,
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        tenant_name=tenant.name,
        role_code=role.code,
        permissions=frozenset(perm_rows),
        correlation_id=correlation_id,
    )


def require_permission(permission_code: str) -> Callable[..., Principal]:
    def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        if permission_code not in principal.permissions:
            raise ProblemError(
                status=403,
                title="Forbidden",
                detail=f"Missing required permission: {permission_code}",
                error_type="https://nexusos.invalid/problems/permission-denied",
            )
        return principal

    return _dep
