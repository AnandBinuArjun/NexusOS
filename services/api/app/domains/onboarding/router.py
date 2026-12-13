from __future__ import annotations

import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, get_current_user, require_permission, revoke_user_tenant_sessions
from app.core.config import get_settings
from app.core.errors import ProblemError
from app.db.base import get_db, set_tenant_context
from app.db.models import Membership, Role, Tenant, TenantInvitation, User, Workflow, WorkflowVersion
from app.integrations.email import render_invitation_email, send_transactional_email

router = APIRouter(tags=["Onboarding & Invitations"])

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,62}[a-z0-9]$")


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    slug: str = Field(..., min_length=4, max_length=64)
    locale: str = Field(default="en-US", min_length=2, max_length=16)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    base_currency: str = Field(default="USD", min_length=3, max_length=3)


class WorkspaceCreateResponse(BaseModel):
    tenant_id: str
    slug: str
    name: str
    locale: str = "en-US"
    timezone: str = "UTC"
    base_currency: str = "USD"
    role_code: str = "tenant_admin"


class InvitationSummary(BaseModel):
    id: str
    email: str
    role_code: str
    status: str
    expires_at: datetime
    created_at: datetime


class UpdateMemberRoleRequest(BaseModel):
    role_code: str = Field(..., min_length=2, max_length=64)


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role_code: str = Field(default="salesperson", min_length=2, max_length=64)
    expires_days: int = Field(default=7, ge=1, le=30)


class InvitationCreateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    role_code: str
    status: str
    expires_at: datetime
    # Returned ONCE on creation; only SHA-256 hash is persisted in DB.
    invitation_token: str
    delivery_status: str = "manual_only"


class InvitationAcceptRequest(BaseModel):
    invitation_token: str = Field(..., min_length=16, max_length=200)


class InvitationAcceptResponse(BaseModel):
    tenant_id: str
    tenant_slug: str
    role_code: str
    status: str = "accepted"


@router.post("/onboarding/workspaces", response_model=WorkspaceCreateResponse, status_code=201)
def create_workspace(
    request: Request,
    body: WorkspaceCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceCreateResponse:
    """Provision a new isolated tenant workspace for the authenticated user."""
    slug = body.slug.strip().lower()
    if not SLUG_RE.match(slug):
        raise ProblemError(
            status=422,
            title="Invalid Workspace Slug",
            detail="Slug must be 4-64 lowercase alphanumeric characters or hyphens.",
        )

    # Serialize concurrent workspace creations for the same user on PostgreSQL to enforce quota atomically.
    db.execute(select(User.id).where(User.id == user.id).with_for_update()).scalar_one_or_none()

    settings = get_settings()
    active_count = len(
        db.execute(
            select(Membership.id).where(Membership.user_id == user.id, Membership.status == "active")
        ).scalars().all()
    )
    if active_count >= settings.max_workspaces_per_user:
        raise ProblemError(
            status=429,
            title="Workspace Quota Exceeded",
            detail=f"Account has reached the maximum of {settings.max_workspaces_per_user} active workspaces.",
            error_type="https://nexusos.invalid/problems/workspace-quota-exceeded",
        )

    existing = db.execute(select(Tenant.id).where(Tenant.slug == slug)).scalar_one_or_none()
    if existing is not None:
        raise ProblemError(
            status=409,
            title="Workspace Slug Taken",
            detail=f"Workspace slug '{slug}' is already in use.",
        )

    admin_role = db.execute(select(Role).where(Role.code == "tenant_admin")).scalar_one_or_none()
    if admin_role is None:
        raise ProblemError(status=500, title="Role Missing", detail="Default 'tenant_admin' role is not seeded.")

    tenant = Tenant(
        slug=slug,
        name=body.name.strip(),
        status="active",
        locale=body.locale.strip(),
        timezone=body.timezone.strip(),
        base_currency=body.base_currency.strip().upper(),
    )
    db.add(tenant)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ProblemError(
            status=409,
            title="Workspace Slug Taken",
            detail=f"Workspace slug '{slug}' is already in use.",
        ) from exc

    set_tenant_context(db, tenant.id, user_id=user.id)
    db.add(Membership(tenant_id=tenant.id, user_id=user.id, role_id=admin_role.id, status="active"))

    wf = Workflow(
        tenant_id=tenant.id,
        slug="enquiry-to-invoice",
        name="Enquiry to Draft Invoice",
        description="Default workspace recipe with R2 approval gate.",
        enabled=True,
        active_version=1,
    )
    db.add(wf)
    db.flush()
    db.add(
        WorkflowVersion(
            tenant_id=tenant.id,
            workflow_id=wf.id,
            version_number=1,
            definition={"steps": [{"key": "validate_quote", "type": "check"}, {"key": "await_approval", "type": "approval", "risk_tier": "R2"}]},
        )
    )

    corr_id = getattr(request.state, "correlation_id", "onboarding")
    record_audit_and_outbox(
        db,
        tenant_id=tenant.id,
        actor_id=user.id,
        action="tenant.provisioned",
        event_type="tenant.provisioned",
        resource_type="tenant",
        resource_id=tenant.id,
        aggregate_version=1,
        reason="Self-service workspace creation",
        correlation_id=corr_id,
        after_snapshot={"slug": tenant.slug, "name": tenant.name, "base_currency": tenant.base_currency},
        outbox_payload={"tenant_id": tenant.id, "slug": tenant.slug},
    )
    db.commit()
    return WorkspaceCreateResponse(
        tenant_id=tenant.id,
        slug=tenant.slug,
        name=tenant.name,
        locale=tenant.locale,
        timezone=tenant.timezone,
        base_currency=tenant.base_currency,
    )


@router.post("/invitations", response_model=InvitationCreateResponse, status_code=201)
def create_invitation(
    body: InvitationCreateRequest,
    principal: Principal = Depends(require_permission("identity:invite")),
    db: Session = Depends(get_db),
) -> InvitationCreateResponse:
    """Create a short-lived, single-use team invitation storing only its SHA-256 hash."""
    role = db.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
    if role is None:
        raise ProblemError(status=422, title="Invalid Role", detail=f"Role '{body.role_code}' does not exist.")

    # Lock tenant row on PostgreSQL to prevent concurrent requests from bypassing pending-invitation quota.
    db.execute(select(Tenant.id).where(Tenant.id == principal.tenant_id).with_for_update()).scalar_one_or_none()

    settings = get_settings()
    pending_count = len(
        db.execute(
            select(TenantInvitation.id).where(
                TenantInvitation.tenant_id == principal.tenant_id,
                TenantInvitation.status == "pending",
            )
        ).scalars().all()
    )
    if pending_count >= settings.max_pending_invitations_per_workspace:
        raise ProblemError(
            status=429,
            title="Invitation Quota Exceeded",
            detail=f"Workspace has reached the maximum of {settings.max_pending_invitations_per_workspace} pending invitations.",
        )

    raw_token = secrets.token_urlsafe(32)
    inv = TenantInvitation(
        tenant_id=principal.tenant_id,
        email=str(body.email).strip().lower(),
        role_code=role.code,
        token_hash=_hash_token(raw_token),
        invited_by=principal.user_id,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(days=body.expires_days),
    )
    db.add(inv)
    db.flush()

    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="invitation.created",
        event_type="invitation.created",
        resource_type="invitation",
        resource_id=inv.id,
        aggregate_version=1,
        reason=f"Invited {inv.role_code}",
        correlation_id=principal.correlation_id,
        after_snapshot={"role_code": inv.role_code, "status": "pending"},
        outbox_payload={"invitation_id": inv.id, "role_code": inv.role_code},
    )
    db.commit()
    settings = get_settings()
    invite_url = f"{settings.public_app_url.rstrip('/')}/signup?invite={raw_token}"
    subject, text_body, html_body = render_invitation_email(
        workspace_name=principal.tenant_name,
        role_code=inv.role_code,
        invite_url=invite_url,
        expires_days=body.expires_days,
    )
    delivery = send_transactional_email(
        to_email=inv.email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        event_tag="workspace_invitation",
    )
    return InvitationCreateResponse(
        id=inv.id,
        email=inv.email,
        role_code=inv.role_code,
        status=inv.status,
        expires_at=inv.expires_at,
        invitation_token=raw_token,
        delivery_status=delivery.status,
    )


@router.post("/invitations/accept", response_model=InvitationAcceptResponse)
def accept_invitation(
    request: Request,
    body: InvitationAcceptRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvitationAcceptResponse:
    """Redeem a single-use invitation token into a verified active tenant membership."""
    inv = db.execute(
        select(TenantInvitation)
        .where(TenantInvitation.token_hash == _hash_token(body.invitation_token))
        .with_for_update()
    ).scalar_one_or_none()
    if inv is None:
        raise ProblemError(status=404, title="Invitation Not Found", detail="Invalid invitation token.")
    if inv.status != "pending":
        raise ProblemError(status=409, title="Invitation Already Used", detail=f"Invitation is '{inv.status}'.")

    # Bind invitation strictly to the intended verified email address.
    if inv.email.strip().lower() != user.email.strip().lower():
        raise ProblemError(
            status=403,
            title="Invitation Email Mismatch",
            detail="This invitation was issued to a different email address.",
            error_type="https://nexusos.invalid/problems/invitation-email-mismatch",
        )

    now = datetime.now(timezone.utc)
    exp = inv.expires_at if inv.expires_at.tzinfo is not None else inv.expires_at.replace(tzinfo=timezone.utc)
    if now > exp:
        inv.status = "expired"
        inv.version += 1
        db.commit()
        raise ProblemError(status=409, title="Invitation Expired", detail="Invitation token has expired.")

    tenant = db.execute(select(Tenant).where(Tenant.id == inv.tenant_id)).scalar_one()
    role = db.execute(select(Role).where(Role.code == inv.role_code)).scalar_one()
    set_tenant_context(db, tenant.id, user_id=user.id)

    existing_mem = db.execute(
        select(Membership).where(Membership.tenant_id == tenant.id, Membership.user_id == user.id)
    ).scalar_one_or_none()
    if existing_mem is None:
        db.add(Membership(tenant_id=tenant.id, user_id=user.id, role_id=role.id, status="active"))

    inv.status = "accepted"
    inv.accepted_by = user.id
    inv.accepted_at = now
    inv.version += 1

    corr_id = getattr(request.state, "correlation_id", "invitation-accept")
    record_audit_and_outbox(
        db,
        tenant_id=tenant.id,
        actor_id=user.id,
        action="invitation.accepted",
        event_type="invitation.accepted",
        resource_type="invitation",
        resource_id=inv.id,
        aggregate_version=inv.version,
        reason="Invitation redeemed",
        correlation_id=corr_id,
        after_snapshot={"role_code": role.code, "status": "accepted"},
        outbox_payload={"invitation_id": inv.id, "user_id": user.id},
    )
    db.commit()
    return InvitationAcceptResponse(tenant_id=tenant.id, tenant_slug=tenant.slug, role_code=role.code)


@router.get("/invitations", response_model=list[InvitationSummary])
def list_invitations(
    principal: Principal = Depends(require_permission("identity:read")),
    db: Session = Depends(get_db),
) -> list[InvitationSummary]:
    """List workspace invitations (never returns raw token or token hash)."""
    rows = db.execute(
        select(TenantInvitation)
        .where(TenantInvitation.tenant_id == principal.tenant_id)
        .order_by(TenantInvitation.created_at.desc())
    ).scalars().all()
    return [
        InvitationSummary(
            id=r.id,
            email=r.email,
            role_code=r.role_code,
            status=r.status,
            expires_at=r.expires_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.delete("/invitations/{invitation_id}")
def revoke_invitation(
    invitation_id: str,
    principal: Principal = Depends(require_permission("identity:invite")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Revoke a pending invitation inside the active tenant."""
    inv = db.execute(
        select(TenantInvitation).where(
            TenantInvitation.id == invitation_id,
            TenantInvitation.tenant_id == principal.tenant_id,
        )
    ).scalar_one_or_none()
    if inv is None:
        raise ProblemError(status=404, title="Invitation Not Found", detail="Invitation not found in this workspace.")
    if inv.status != "pending":
        raise ProblemError(status=409, title="Cannot Revoke", detail=f"Invitation is already '{inv.status}'.")
    inv.status = "revoked"
    inv.version += 1
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="invitation.revoked",
        event_type="invitation.revoked",
        resource_type="invitation",
        resource_id=inv.id,
        aggregate_version=inv.version,
        reason="Invitation revoked by admin",
        correlation_id=principal.correlation_id,
        after_snapshot={"status": "revoked"},
        outbox_payload={"invitation_id": inv.id},
    )
    db.commit()
    return {"id": inv.id, "status": "revoked"}


@router.patch("/tenants/current/members/{user_id}/role")
def update_member_role(
    user_id: str,
    body: UpdateMemberRoleRequest,
    principal: Principal = Depends(require_permission("identity:invite")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Update a member's role while protecting the last active tenant_admin."""
    mem = db.execute(
        select(Membership).where(
            Membership.tenant_id == principal.tenant_id,
            Membership.user_id == user_id,
            Membership.status == "active",
        )
    ).scalar_one_or_none()
    if mem is None:
        raise ProblemError(status=404, title="Member Not Found", detail="Active member not found in this workspace.")
    new_role = db.execute(select(Role).where(Role.code == body.role_code)).scalar_one_or_none()
    if new_role is None:
        raise ProblemError(status=422, title="Invalid Role", detail=f"Role '{body.role_code}' does not exist.")
    old_role = db.execute(select(Role).where(Role.id == mem.role_id)).scalar_one()
    if old_role.code == "tenant_admin" and new_role.code != "tenant_admin":
        admin_count = len(
            db.execute(
                select(Membership.id)
                .where(
                    Membership.tenant_id == principal.tenant_id,
                    Membership.role_id == old_role.id,
                    Membership.status == "active",
                )
                .with_for_update()
            ).scalars().all()
        )
        if admin_count <= 1:
            raise ProblemError(
                status=409,
                title="Last Admin Protected",
                detail="Cannot demote the last active tenant_admin in this workspace.",
            )
    mem.role_id = new_role.id
    mem.version += 1
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="member.role_updated",
        event_type="member.role_updated",
        resource_type="membership",
        resource_id=mem.id,
        aggregate_version=mem.version,
        reason=f"Role changed {old_role.code} -> {new_role.code}",
        correlation_id=principal.correlation_id,
        after_snapshot={"user_id": user_id, "role_code": new_role.code},
        outbox_payload={"user_id": user_id, "role_code": new_role.code},
    )
    db.commit()
    return {"user_id": user_id, "role_code": new_role.code}


@router.delete("/tenants/current/members/{user_id}")
def deactivate_member(
    user_id: str,
    principal: Principal = Depends(require_permission("identity:invite")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Deactivate a workspace membership and revoke that user's sessions in this tenant."""
    mem = db.execute(
        select(Membership).where(
            Membership.tenant_id == principal.tenant_id,
            Membership.user_id == user_id,
            Membership.status == "active",
        )
    ).scalar_one_or_none()
    if mem is None:
        raise ProblemError(status=404, title="Member Not Found", detail="Active member not found in this workspace.")
    role = db.execute(select(Role).where(Role.id == mem.role_id)).scalar_one()
    if role.code == "tenant_admin":
        admin_count = len(
            db.execute(
                select(Membership.id)
                .where(
                    Membership.tenant_id == principal.tenant_id,
                    Membership.role_id == role.id,
                    Membership.status == "active",
                )
                .with_for_update()
            ).scalars().all()
        )
        if admin_count <= 1:
            raise ProblemError(
                status=409,
                title="Last Admin Protected",
                detail="Cannot remove the last active tenant_admin in this workspace.",
            )
    mem.status = "inactive"
    mem.version += 1
    revoke_user_tenant_sessions(db, user_id, principal.tenant_id)
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="member.deactivated",
        event_type="member.deactivated",
        resource_type="membership",
        resource_id=mem.id,
        aggregate_version=mem.version,
        reason="Member deactivated by admin",
        correlation_id=principal.correlation_id,
        after_snapshot={"user_id": user_id, "status": "inactive"},
        outbox_payload={"user_id": user_id},
    )
    db.commit()
    return {"user_id": user_id, "status": "inactive"}
