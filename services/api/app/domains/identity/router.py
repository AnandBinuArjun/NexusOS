from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    Principal,
    create_local_dev_token,
    create_server_session,
    get_current_user,
    get_principal,
    require_permission,
    revoke_server_session,
)
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import Membership, Permission, Role, RolePermission, Tenant, User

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
    rows = db.execute(
        select(User, Tenant, Role)
        .join(Membership, Membership.user_id == User.id)
        .join(Tenant, Tenant.id == Membership.tenant_id)
        .join(Role, Role.id == Membership.role_id)
        .where(User.status == "active", Membership.status == "active")
        .order_by(Tenant.slug.asc(), User.email.asc())
    ).all()
    return {
        "environment_notice": "LOCAL DEV / TEST ONLY — SYNTHETIC DEMO DATA",
        "personas": [
            {
                "email": u.email,
                "full_name": u.full_name,
                "tenant_slug": t.slug,
                "tenant_name": t.name,
                "role_code": r.code,
            }
            for u, t, r in rows
        ],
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
