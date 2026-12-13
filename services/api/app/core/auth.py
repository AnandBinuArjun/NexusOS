from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import hmac
import secrets
from typing import Callable

import jwt
from fastapi import Cookie, Depends, Header, Request
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db, set_tenant_context, set_user_context
from app.db.models import Membership, Permission, Role, RolePermission, Tenant, User, UserSession

SESSION_COOKIE_NAME = "nexusos_session"
CSRF_COOKIE_NAME = "nexusos_csrf"
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def hash_secret_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_server_session(
    db: Session,
    *,
    user_id: str,
    active_tenant_id: str | None = None,
    auth_method: str = "oidc",
    ttl_minutes: int = 120,
) -> tuple[str, str, UserSession]:
    """Create a revocable server-side session returning (raw_session_token, raw_csrf_token, row)."""
    raw_session = secrets.token_urlsafe(32)
    raw_csrf = secrets.token_urlsafe(24)
    row = UserSession(
        user_id=user_id,
        active_tenant_id=active_tenant_id,
        token_hash=hash_secret_token(raw_session),
        csrf_token_hash=hash_secret_token(raw_csrf),
        auth_method=auth_method,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes),
    )
    db.add(row)
    db.flush()
    return raw_session, raw_csrf, row


def revoke_server_session(db: Session, raw_session_token: str | None) -> bool:
    if not raw_session_token:
        return False
    sess = db.execute(
        select(UserSession).where(UserSession.token_hash == hash_secret_token(raw_session_token))
    ).scalar_one_or_none()
    if sess is None or sess.revoked_at is not None:
        return False
    sess.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return True


def revoke_all_user_sessions(db: Session, user_id: str) -> int:
    rows = db.execute(
        select(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    ).scalars().all()
    now = datetime.now(timezone.utc)
    for row in rows:
        row.revoked_at = now
    db.flush()
    return len(rows)


def revoke_user_tenant_sessions(db: Session, user_id: str, tenant_id: str) -> int:
    rows = db.execute(
        select(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.active_tenant_id == tenant_id,
            UserSession.revoked_at.is_(None),
        )
    ).scalars().all()
    now = datetime.now(timezone.utc)
    for row in rows:
        row.revoked_at = now
    db.flush()
    return len(rows)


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


def decode_bearer_token(authorization: str | None, *, audience_override: str | None = None) -> dict:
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
    expected_aud = audience_override or settings.oidc_audience
    try:
        if settings.allow_local_dev_auth and settings.environment in {"local", "test"}:
            return jwt.decode(
                token,
                settings.local_dev_jwt_secret,
                algorithms=["HS256"],
                audience=expected_aud,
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
            audience=expected_aud,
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


def _resolve_session_cookie(
    request: Request,
    session_cookie: str | None,
    x_csrf_token: str | None,
    db: Session,
) -> UserSession | None:
    if not session_cookie:
        return None
    sess = db.execute(
        select(UserSession).where(UserSession.token_hash == hash_secret_token(session_cookie))
    ).scalar_one_or_none()
    if sess is None or sess.revoked_at is not None:
        raise ProblemError(
            status=401,
            title="Session Invalid",
            detail="Session has expired or been revoked.",
            error_type="https://nexusos.invalid/problems/session-invalid",
        )
    exp = sess.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise ProblemError(
            status=401,
            title="Session Expired",
            detail="Session has expired; please sign in again.",
            error_type="https://nexusos.invalid/problems/session-expired",
        )
    # Enforce CSRF verification on all cookie-authenticated mutating requests.
    if request.method.upper() in MUTATING_METHODS:
        if not x_csrf_token or not hmac.compare_digest(hash_secret_token(x_csrf_token), sess.csrf_token_hash):
            raise ProblemError(
                status=403,
                title="CSRF Verification Failed",
                detail="Missing or invalid X-CSRF-Token header for cookie-authenticated mutation.",
                error_type="https://nexusos.invalid/problems/csrf-failed",
            )
    return sess


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
    db: Session = Depends(get_db),
) -> User:
    if authorization:
        claims = decode_bearer_token(authorization)
        settings = get_settings()
        if settings.oidc_require_mfa:
            amr = claims.get("amr") or []
            acr = str(claims.get("acr") or "")
            mfa_ok = ("mfa" in amr) or ("otp" in amr) or ("webauthn" in amr) or (
                bool(settings.oidc_acr_values) and acr in settings.oidc_acr_values.split()
            )
            if not mfa_ok:
                raise ProblemError(
                    status=403,
                    title="MFA Required",
                    detail="Bearer token lacks required multi-factor authentication assurance.",
                    error_type="https://nexusos.invalid/problems/oidc-mfa-required",
                )
        subject = str(claims.get("sub") or "")
        if not subject:
            raise ProblemError(status=401, title="Unauthenticated", detail="Token missing 'sub' claim.")
        user = db.execute(select(User).where(User.oidc_subject == subject)).scalar_one_or_none()
    elif session_cookie:
        sess = _resolve_session_cookie(request, session_cookie, x_csrf_token, db)
        assert sess is not None
        user = db.execute(select(User).where(User.id == sess.user_id)).scalar_one_or_none()
    else:
        raise ProblemError(
            status=401,
            title="Unauthenticated",
            detail="Missing Authorization bearer token or session cookie.",
            error_type="https://nexusos.invalid/problems/unauthenticated",
        )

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
