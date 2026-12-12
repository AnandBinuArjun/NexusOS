from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

AccountStatus = Literal["active", "prospect", "inactive"]
LeadStatus = Literal["new", "qualified", "converted", "disqualified"]
OpportunityStage = Literal[
    "qualification",
    "discovery",
    "proposal",
    "negotiation",
    "closed_won",
    "closed_lost",
]
ActivityType = Literal["note", "call", "email", "meeting", "task"]
EntityType = Literal["account", "contact", "lead", "opportunity"]


class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    industry: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=255)
    status: AccountStatus = "active"
    reason: str = Field(default="Created account", max_length=500)


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    industry: str | None = Field(default=None, max_length=120)
    website: str | None = Field(default=None, max_length=255)
    status: AccountStatus | None = None
    reason: str = Field(default="Updated account", max_length=500)


class AccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    name: str
    industry: str | None
    website: str | None
    status: str
    owner_id: str | None
    version: int
    created_at: datetime
    updated_at: datetime


class ContactCreate(BaseModel):
    account_id: str | None = None
    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=64)
    job_title: str | None = Field(default=None, max_length=120)
    reason: str = Field(default="Created contact", max_length=500)


class ContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    account_id: str | None
    email: str
    full_name: str
    phone: str | None
    job_title: str | None
    status: str
    version: int
    created_at: datetime
    updated_at: datetime


class LeadCreate(BaseModel):
    source: str = Field(..., min_length=1, max_length=64)
    contact_email: EmailStr
    contact_name: str = Field(..., min_length=1, max_length=200)
    company_name: str | None = Field(default=None, max_length=255)
    intent: str = Field(default="", max_length=2000)
    reason: str = Field(default="Inbound enquiry captured", max_length=500)


class LeadUpdate(BaseModel):
    status: LeadStatus | None = None
    intent: str | None = Field(default=None, max_length=2000)
    company_name: str | None = Field(default=None, max_length=255)
    reason: str = Field(default="Updated lead", max_length=500)


class LeadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    source: str
    contact_email: str
    contact_name: str
    company_name: str | None
    intent: str
    status: str
    owner_id: str | None
    version: int
    created_at: datetime
    updated_at: datetime
    deduplicated: bool = False


class OpportunityCreate(BaseModel):
    account_id: str | None = None
    title: str = Field(..., min_length=1, max_length=255)
    stage: OpportunityStage = "qualification"
    amount: Decimal = Field(default=Decimal("0.0000"), ge=0, decimal_places=4)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    expected_close_date: date | None = None
    reason: str = Field(default="Created opportunity", max_length=500)


class OpportunityUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    stage: OpportunityStage | None = None
    amount: Decimal | None = Field(default=None, ge=0, decimal_places=4)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    expected_close_date: date | None = None
    reason: str = Field(default="Updated opportunity", max_length=500)


class OpportunityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    account_id: str | None
    title: str
    stage: str
    amount: Decimal
    currency: str
    expected_close_date: date | None
    owner_id: str | None
    version: int
    created_at: datetime
    updated_at: datetime


class OpportunityHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    opportunity_id: str
    from_stage: str | None
    to_stage: str
    changed_by: str
    reason: str
    correlation_id: str
    occurred_at: datetime


class ActivityCreate(BaseModel):
    entity_type: EntityType
    entity_id: str
    activity_type: ActivityType
    summary: str = Field(..., min_length=1, max_length=2000)


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tenant_id: str
    entity_type: str
    entity_id: str
    activity_type: str
    summary: str
    actor_id: str
    created_at: datetime


class CursorPage(BaseModel):
    items: list
    next_cursor: str | None = None


class DashboardSummaryResponse(BaseModel):
    tenant_slug: str
    tenant_name: str
    generated_at: datetime
    accounts_count: int
    contacts_count: int
    leads_count: int
    open_opportunities_count: int
    pipeline_totals_by_currency: dict[str, str]
    recent_audit_events_count: int
    data_freshness: str = "live"
