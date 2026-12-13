from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    Principal,
    create_local_dev_token,
    create_server_session,
    get_current_user,
    get_principal,
    hash_secret_token,
    require_permission,
    revoke_all_user_sessions,
    revoke_server_session,
)
from app.core.oidc_pkce import build_oidc_authorization_request, verify_oidc_state
from app.core.ssrf import build_safe_http_client, validate_outbound_url
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db, set_tenant_context, set_user_context
from app.db.models import Membership, Permission, Role, RolePermission, Tenant, User, UserSession

router = APIRouter(tags=["Identity"])


class DevTokenRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=320)


class DevTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    environment_notice: str = "LOCAL DEV / TEST ONLY — NOT PRODUCTION OIDC"
    user_id: str
    email: str
    full_name: str
    tenants: list[dict[str, str]]


class TenantSummary(BaseModel):
    id: str
    slug: str
    name: str
    role_code: str
    status: str


class MeResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    active_tenant: TenantSummary
    permissions: list[str]
    available_tenants: list[TenantSummary]


class MemberResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    role_code: str
    role_name: str
    status: str


class RoleMatrixResponse(BaseModel):
    code: str
    name: str
    description: str
    permissions: list[str]


@router.get("/auth/dev-personas", include_in_schema=True)
def list_dev_personas(db: Session = Depends(get_db)) -> dict:
    """List synthetic demo personas strictly in local/test mode."""
    settings = get_settings()
    if settings.environment not in {"local", "test"} or not settings.allow_local_dev_auth:
        raise ProblemError(
            status=404,
            title="Not Found",
            detail="Dev personas endpoint is disabled in this environment.",
        )
    users = db.execute(
        select(User).where(User.status == "active").order_by(User.email.asc())
    ).scalars().all()
    personas: list[dict[str, str]] = []
    for u in users:
        set_user_context(db, u.id)
        rows = db.execute(
            select(Tenant, Role)
            .join(Membership, Membership.tenant_id == Tenant.id)
            .join(Role, Role.id == Membership.role_id)
            .where(Membership.user_id == u.id, Membership.status == "active", Tenant.status == "active")
            .order_by(Tenant.slug.asc())
        ).all()
        for t, r in rows:
            personas.append(
                {
                    "email": u.email,
                    "full_name": u.full_name,
                    "tenant_slug": t.slug,
                    "tenant_name": t.name,
                    "role_code": r.code,
                }
            )
    personas.sort(key=lambda p: (p["tenant_slug"], p["email"]))
    return {
        "environment_notice": "LOCAL DEV / TEST ONLY — SYNTHETIC DEMO DATA",
        "personas": personas,
    }


@router.post("/auth/dev-token", response_model=DevTokenResponse)
def issue_dev_token(body: DevTokenRequest, response: Response, db: Session = Depends(get_db)) -> DevTokenResponse:
    """Issue a revocable HttpOnly cookie session + dev JWT strictly for local/test mode."""
    settings = get_settings()
    if settings.environment not in {"local", "test"} or not settings.allow_local_dev_auth:
        raise ProblemError(
            status=403,
            title="Forbidden",
            detail="Local development token issuer is disabled.",
        )
    user = db.execute(select(User).where(User.email == body.email.strip().lower())).scalar_one_or_none()
    if user is None or user.status != "active":
        raise ProblemError(status=404, title="Not Found", detail="Demo user not found.")
    set_user_context(db, user.id)
    memberships = db.execute(
        select(Tenant, Role)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .join(Role, Role.id == Membership.role_id)
        .where(Membership.user_id == user.id, Membership.status == "active")
        .order_by(Tenant.slug.asc())
    ).all()
    if not memberships:
        raise ProblemError(status=403, title="Forbidden", detail="User has no active tenant memberships.")
    default_tenant = memberships[0][0]
    raw_session, raw_csrf, _sess = create_server_session(
        db,
        user_id=user.id,
        active_tenant_id=default_tenant.id,
        auth_method="local_dev",
    )
    db.commit()

    is_secure = settings.environment == "production"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_session,
        httponly=True,
        samesite="lax",
        secure=is_secure,
        max_age=7200,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=raw_csrf,
        httponly=False,
        samesite="lax",
        secure=is_secure,
        max_age=7200,
        path="/",
    )

    token = create_local_dev_token(oidc_subject=user.oidc_subject, email=user.email)
    return DevTokenResponse(
        access_token=token,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        tenants=[{"id": t.id, "slug": t.slug, "name": t.name, "role_code": r.code} for t, r in memberships],
    )


OIDC_PKCE_COOKIE_NAME = "nexusos_oidc_pkce"


class AuthConfigResponse(BaseModel):
    environment: str
    oidc_configured: bool
    dev_auth_enabled: bool
    mfa_required: bool
    jit_provisioning_enabled: bool
    registration_mode: str = "open"


class SwitchTenantRequest(BaseModel):
    tenant_slug: str = Field(..., min_length=2, max_length=100)


class SessionSummary(BaseModel):
    id: str
    auth_method: str
    active_tenant_id: str | None
    created_at: str
    expires_at: str


@router.get("/auth/config", response_model=AuthConfigResponse)
def get_auth_config() -> AuthConfigResponse:
    """Return public non-secret authentication capabilities for the frontend."""
    settings = get_settings()
    oidc_configured = bool(
        settings.oidc_authorization_endpoint
        and settings.oidc_token_endpoint
        and settings.oidc_client_id
        and settings.oidc_redirect_uri
    )
    dev_auth_enabled = settings.environment in {"local", "test"} and settings.allow_local_dev_auth
    return AuthConfigResponse(
        environment=settings.environment,
        oidc_configured=oidc_configured,
        dev_auth_enabled=dev_auth_enabled,
        mfa_required=settings.oidc_require_mfa,
        jit_provisioning_enabled=settings.oidc_allow_jit_provisioning,
        registration_mode=settings.registration_mode,
    )


@router.get("/auth/oidc/login")
def oidc_login(
    response: Response,
    prompt: str | None = Query(default=None, pattern="^(login|create)$"),
) -> dict[str, str]:
    """Start OIDC Authorization Code + PKCE (S256) flow with transient HttpOnly cookies."""
    settings = get_settings()
    if not settings.oidc_authorization_endpoint or not settings.oidc_client_id or not settings.oidc_redirect_uri:
        raise ProblemError(
            status=503,
            title="OIDC Not Configured",
            detail="OIDC_AUTHORIZATION_ENDPOINT, OIDC_CLIENT_ID, and OIDC_REDIRECT_URI must be configured.",
            error_type="https://nexusos.invalid/problems/oidc-not-configured",
        )
    req = build_oidc_authorization_request(
        authorization_endpoint=settings.oidc_authorization_endpoint,
        client_id=settings.oidc_client_id,
        redirect_uri=settings.oidc_redirect_uri,
        prompt=prompt,
        acr_values=settings.oidc_acr_values or None,
    )
    response.set_cookie(
        key=OIDC_PKCE_COOKIE_NAME,
        value=f"{req.state}:{req.nonce}:{req.code_verifier}",
        httponly=True,
        samesite="lax",
        secure=settings.environment == "production",
        max_age=300,
        path="/api/v1/auth/oidc",
    )
    return {"authorization_url": req.authorization_url, "state": req.state}


@router.get("/auth/oidc/callback")
def oidc_callback(
    response: Response,
    code: str = Query(..., min_length=1),
    state: str = Query(..., min_length=1),
    pkce_cookie: str | None = Cookie(default=None, alias=OIDC_PKCE_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, str | bool | None]:
    """Complete OIDC PKCE callback: verify state, exchange code, provision first-time user, create session."""
    settings = get_settings()
    # Always clear transient PKCE cookie immediately to prevent replay.
    response.delete_cookie(key=OIDC_PKCE_COOKIE_NAME, path="/api/v1/auth/oidc")

    if not pkce_cookie or pkce_cookie.count(":") != 2:
        raise ProblemError(
            status=401,
            title="Missing PKCE Transaction",
            detail="OIDC authentication transaction cookie is missing or expired.",
            error_type="https://nexusos.invalid/problems/oidc-pkce-missing",
        )
    expected_state, expected_nonce, code_verifier = pkce_cookie.split(":", 2)
    if not verify_oidc_state(expected_state, state):
        raise ProblemError(
            status=403,
            title="Invalid OIDC State",
            detail="OIDC state verification failed (possible CSRF or replay).",
            error_type="https://nexusos.invalid/problems/oidc-state-invalid",
        )
    if not settings.oidc_token_endpoint or not settings.oidc_client_id or not settings.oidc_redirect_uri:
        raise ProblemError(
            status=503,
            title="OIDC Token Endpoint Not Configured",
            detail="OIDC_TOKEN_ENDPOINT, OIDC_CLIENT_ID, and OIDC_REDIRECT_URI must be configured.",
        )
    try:
        token_url = validate_outbound_url(settings.oidc_token_endpoint, resolve_dns=settings.environment == "production")
    except ValueError as exc:
        raise ProblemError(status=400, title="Invalid OIDC Token Endpoint", detail=str(exc)) from exc

    token_data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.oidc_redirect_uri,
        "client_id": settings.oidc_client_id,
        "code_verifier": code_verifier,
    }
    if settings.oidc_client_secret:
        token_data["client_secret"] = settings.oidc_client_secret

    with build_safe_http_client(timeout_seconds=10.0) as client:
        token_resp = client.post(token_url, data=token_data)
    if token_resp.status_code != 200:
        raise ProblemError(
            status=401,
            title="OIDC Code Exchange Failed",
            detail="Identity provider rejected the authorization code exchange.",
        )

    id_token = token_resp.json().get("id_token")
    if not id_token:
        raise ProblemError(status=401, title="OIDC Missing ID Token", detail="Token response lacked 'id_token'.")

    from app.core.auth import decode_bearer_token

    id_aud = settings.oidc_id_token_audience or settings.oidc_audience
    claims = decode_bearer_token(f"Bearer {id_token}", audience_override=id_aud)
    if expected_nonce and not verify_oidc_state(expected_nonce, str(claims.get("nonce") or "")):
        raise ProblemError(
            status=401,
            title="Invalid OIDC Nonce",
            detail="ID token nonce does not match the authentication transaction.",
            error_type="https://nexusos.invalid/problems/oidc-nonce-invalid",
        )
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
                detail="Identity provider did not confirm multi-factor authentication.",
                error_type="https://nexusos.invalid/problems/oidc-mfa-required",
            )
    subject = str(claims.get("sub") or "")
    if not subject:
        raise ProblemError(status=401, title="OIDC Invalid Subject", detail="ID token lacked 'sub' claim.")

    user = db.execute(select(User).where(User.oidc_subject == subject)).scalar_one_or_none()
    if user is None:
        if settings.registration_mode == "closed":
            raise ProblemError(
                status=403,
                title="Registration Closed",
                detail="New user registration is temporarily closed.",
                error_type="https://nexusos.invalid/problems/registration-closed",
            )
        if not settings.oidc_allow_jit_provisioning:
            raise ProblemError(
                status=403,
                title="User Not Provisioned",
                detail="Verified OIDC user has no active NexusOS account.",
            )
        email = str(claims.get("email") or "").strip().lower()
        email_verified = bool(claims.get("email_verified", False))
        if not email or (settings.oidc_require_email_verified and not email_verified):
            raise ProblemError(
                status=403,
                title="Verified Email Required",
                detail="Your identity provider must verify your email address before creating an account.",
                error_type="https://nexusos.invalid/problems/oidc-email-unverified",
            )
        # Never silently link a new oidc_subject to an existing account solely by matching email.
        collision = db.execute(select(User.id).where(User.email == email)).scalar_one_or_none()
        if collision is not None:
            raise ProblemError(
                status=409,
                title="Identity Link Required",
                detail="An account with this email already exists under a different identity provider subject.",
                error_type="https://nexusos.invalid/problems/oidc-email-collision",
            )
        full_name = str(claims.get("name") or email.split("@", 1)[0]).strip()[:200]
        user = User(oidc_subject=subject, email=email, full_name=full_name, status="active")
        db.add(user)
        db.flush()
    elif user.status != "active":
        raise ProblemError(status=403, title="Account Inactive", detail="This account is disabled or deleted.")

    set_user_context(db, user.id)
    memberships = db.execute(
        select(Tenant)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .where(Membership.user_id == user.id, Membership.status == "active", Tenant.status == "active")
        .order_by(Tenant.slug.asc())
    ).scalars().all()

    active_tenant = memberships[0] if memberships else None
    raw_session, raw_csrf, _sess = create_server_session(
        db,
        user_id=user.id,
        active_tenant_id=active_tenant.id if active_tenant else None,
        auth_method="oidc",
    )
    db.commit()
    is_secure = settings.environment == "production"
    response.set_cookie(key=SESSION_COOKIE_NAME, value=raw_session, httponly=True, samesite="lax", secure=is_secure, max_age=7200, path="/")
    response.set_cookie(key=CSRF_COOKIE_NAME, value=raw_csrf, httponly=False, samesite="lax", secure=is_secure, max_age=7200, path="/")
    return {
        "status": "authenticated",
        "tenant_slug": active_tenant.slug if active_tenant else None,
        "onboarding_required": active_tenant is None,
    }


@router.post("/auth/switch-tenant", response_model=TenantSummary)
def switch_tenant(
    body: SwitchTenantRequest,
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TenantSummary:
    """Switch active workspace after verifying active membership and updating the server session."""
    row = db.execute(
        select(Tenant, Role, Membership.status)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .join(Role, Role.id == Membership.role_id)
        .where(
            Membership.user_id == user.id,
            Tenant.slug == body.tenant_slug.strip().lower(),
            Membership.status == "active",
            Tenant.status == "active",
        )
    ).one_or_none()
    if row is None:
        raise ProblemError(
            status=403,
            title="Forbidden",
            detail="Requested workspace is not accessible to this user.",
        )
    tenant, role, status = row
    if session_cookie:
        sess = db.execute(
            select(UserSession).where(UserSession.token_hash == hash_secret_token(session_cookie))
        ).scalar_one_or_none()
        if sess is not None and sess.revoked_at is None:
            sess.active_tenant_id = tenant.id
            db.commit()
    return TenantSummary(id=tenant.id, slug=tenant.slug, name=tenant.name, role_code=role.code, status=status)


@router.get("/auth/sessions", response_model=list[SessionSummary])
def list_my_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[SessionSummary]:
    """List masked metadata for the current user's active sessions (never exposes tokens or hashes)."""
    rows = db.execute(
        select(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.created_at.desc())
    ).scalars().all()
    return [
        SessionSummary(
            id=r.id,
            auth_method=r.auth_method,
            active_tenant_id=r.active_tenant_id,
            created_at=r.created_at.isoformat(),
            expires_at=r.expires_at.isoformat(),
        )
        for r in rows
    ]


@router.post("/auth/sessions/revoke-all")
def revoke_all_sessions(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Revoke every active server-side session belonging to the current user."""
    revoked_count = revoke_all_user_sessions(db, user.id)
    db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")
    return {"revoked_count": revoked_count}


def _check_not_sole_admin(db: Session, user_id: str) -> None:
    admin_role = db.execute(select(Role).where(Role.code == "tenant_admin")).scalar_one_or_none()
    if admin_role is None:
        return
    admin_tenants = db.execute(
        select(Membership.tenant_id)
        .join(Tenant, Tenant.id == Membership.tenant_id)
        .where(
            Membership.user_id == user_id,
            Membership.role_id == admin_role.id,
            Membership.status == "active",
            Tenant.status == "active",
        )
    ).scalars().all()
    for tid in admin_tenants:
        count = len(
            db.execute(
                select(Membership.id).where(
                    Membership.tenant_id == tid,
                    Membership.role_id == admin_role.id,
                    Membership.status == "active",
                )
            ).scalars().all()
        )
        if count <= 1:
            raise ProblemError(
                status=409,
                title="Ownership Transfer Required",
                detail="You are the last active administrator of a workspace. Promote another member before proceeding.",
            )


@router.post("/auth/account/deactivate")
def deactivate_my_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Disable current user account and immediately revoke all active sessions."""
    _check_not_sole_admin(db, user.id)
    first_mem = db.execute(
        select(Membership.tenant_id).where(Membership.user_id == user.id, Membership.status == "active")
    ).scalars().first()
    user.status = "disabled"
    user.version += 1
    revoke_all_user_sessions(db, user.id)
    if first_mem:
        set_tenant_context(db, first_mem, user_id=user.id)
        record_audit_and_outbox(
            db,
            tenant_id=first_mem,
            actor_id=user.id,
            action="account.deactivated",
            event_type="account.deactivated",
            resource_type="user",
            resource_id=user.id,
            aggregate_version=user.version,
            reason="Self-service account deactivation",
            correlation_id=getattr(request.state, "correlation_id", "account-deactivate"),
            after_snapshot={"status": "disabled"},
            outbox_payload={"user_id": user.id},
        )
    db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")
    return {"status": "disabled"}


@router.delete("/auth/account")
def delete_my_account(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Anonymise PII and close account while preserving immutable audit/financial history."""
    _check_not_sole_admin(db, user.id)
    mems = db.execute(
        select(Membership).where(Membership.user_id == user.id, Membership.status == "active")
    ).scalars().all()
    audit_tenant_id = mems[0].tenant_id if mems else None
    for m in mems:
        m.status = "inactive"
        m.version += 1
    user.email = f"deleted-{user.id}@deleted.invalid"
    user.full_name = "Deleted User"
    user.oidc_subject = f"deleted|{user.id}"
    user.status = "deleted"
    user.version += 1
    revoke_all_user_sessions(db, user.id)
    if audit_tenant_id:
        set_tenant_context(db, audit_tenant_id, user_id=user.id)
        record_audit_and_outbox(
            db,
            tenant_id=audit_tenant_id,
            actor_id=user.id,
            action="account.deleted",
            event_type="account.deleted",
            resource_type="user",
            resource_id=user.id,
            aggregate_version=user.version,
            reason="Self-service account deletion and PII anonymisation",
            correlation_id=getattr(request.state, "correlation_id", "account-delete"),
            after_snapshot={"status": "deleted"},
            outbox_payload={"user_id": user.id},
        )
    db.commit()
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")
    return {"status": "deleted"}


@router.post("/auth/logout")
def logout(
    response: Response,
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Revoke server-side session and clear HttpOnly session/CSRF cookies."""
    revoked = revoke_server_session(db, session_cookie)
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")
    return {"revoked": revoked}


@router.get("/auth/me", response_model=MeResponse)
def get_me(
    principal: Principal = Depends(get_principal),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeResponse:
    rows = db.execute(
        select(Tenant, Role, Membership.status)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .join(Role, Role.id == Membership.role_id)
        .where(Membership.user_id == user.id, Membership.status == "active", Tenant.status == "active")
        .order_by(Tenant.slug.asc())
    ).all()
    return MeResponse(
        user_id=principal.user_id,
        email=principal.email,
        full_name=principal.full_name,
        active_tenant=TenantSummary(
            id=principal.tenant_id,
            slug=principal.tenant_slug,
            name=principal.tenant_name,
            role_code=principal.role_code,
            status="active",
        ),
        permissions=sorted(principal.permissions),
        available_tenants=[
            TenantSummary(id=t.id, slug=t.slug, name=t.name, role_code=r.code, status=status)
            for t, r, status in rows
        ],
    )


@router.get("/tenants", response_model=list[TenantSummary])
def list_my_tenants(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[TenantSummary]:
    rows = db.execute(
        select(Tenant, Role, Membership.status)
        .join(Membership, Membership.tenant_id == Tenant.id)
        .join(Role, Role.id == Membership.role_id)
        .where(Membership.user_id == user.id, Membership.status == "active")
        .order_by(Tenant.slug.asc())
    ).all()
    return [
        TenantSummary(id=t.id, slug=t.slug, name=t.name, role_code=r.code, status=status)
        for t, r, status in rows
    ]


@router.get("/tenants/current/members", response_model=list[MemberResponse])
def list_current_tenant_members(
    principal: Principal = Depends(require_permission("identity:read")),
    db: Session = Depends(get_db),
) -> list[MemberResponse]:
    rows = db.execute(
        select(User, Role, Membership.status)
        .join(Membership, Membership.user_id == User.id)
        .join(Role, Role.id == Membership.role_id)
        .where(Membership.tenant_id == principal.tenant_id)
        .order_by(User.full_name.asc())
    ).all()
    return [
        MemberResponse(
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role_code=r.code,
            role_name=r.name,
            status=status,
        )
        for u, r, status in rows
    ]


@router.get("/roles", response_model=list[RoleMatrixResponse])
def list_roles_matrix(
    _principal: Principal = Depends(require_permission("identity:read")),
    db: Session = Depends(get_db),
) -> list[RoleMatrixResponse]:
    roles = db.execute(select(Role).order_by(Role.code.asc())).scalars().all()
    out: list[RoleMatrixResponse] = []
    for r in roles:
        perms = db.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == r.id)
            .order_by(Permission.code.asc())
        ).scalars().all()
        out.append(RoleMatrixResponse(code=r.code, name=r.name, description=r.description, permissions=list(perms)))
    return out
