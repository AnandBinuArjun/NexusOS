from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.service import record_audit_and_outbox
from app.core.auth import Principal, require_permission
from app.core.errors import ProblemError
from app.db.base import get_db
from app.db.models import HREmployee, HRLeaveRequest, Project, ProjectTask

router = APIRouter(tags=["Projects & HR"])


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    account_id: str | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    status: str
    account_id: str | None
    created_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    title: str
    status: str


class EmployeeCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=200)
    department: str = Field(..., min_length=2, max_length=120)
    job_title: str = Field(..., min_length=2, max_length=120)


class EmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    employee_number: str
    full_name: str
    department: str
    job_title: str
    status: str


class LeaveCreate(BaseModel):
    employee_id: str
    start_date: date
    end_date: date
    reason: str = Field(default="", max_length=500)


class LeaveDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    reason: str = Field(..., min_length=3, max_length=500)


class LeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    employee_id: str
    start_date: date
    end_date: date
    status: str
    decided_by: str | None


@router.get("/projects", response_model=list[ProjectResponse])
def list_projects(
    principal: Principal = Depends(require_permission("projects:write")),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    rows = db.execute(
        select(Project).where(Project.tenant_id == principal.tenant_id).order_by(Project.created_at.desc())
    ).scalars().all()
    return [ProjectResponse.model_validate(p) for p in rows]


@router.get("/projects/{project_id}/tasks", response_model=list[TaskResponse])
def list_project_tasks(
    project_id: str,
    principal: Principal = Depends(require_permission("projects:write")),
    db: Session = Depends(get_db),
) -> list[TaskResponse]:
    rows = db.execute(
        select(ProjectTask)
        .where(ProjectTask.tenant_id == principal.tenant_id, ProjectTask.project_id == project_id)
        .order_by(ProjectTask.created_at.desc())
    ).scalars().all()
    return [TaskResponse.model_validate(t) for t in rows]


@router.post("/projects", response_model=ProjectResponse, status_code=201)
def create_project(
    body: ProjectCreate,
    principal: Principal = Depends(require_permission("projects:write")),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    proj = Project(
        tenant_id=principal.tenant_id,
        account_id=body.account_id,
        name=body.name.strip(),
        owner_id=principal.user_id,
    )
    db.add(proj)
    db.commit()
    return ProjectResponse.model_validate(proj)


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=201)
def create_project_task(
    project_id: str,
    body: TaskCreate,
    principal: Principal = Depends(require_permission("projects:write")),
    db: Session = Depends(get_db),
) -> TaskResponse:
    proj = db.execute(
        select(Project.id).where(Project.tenant_id == principal.tenant_id, Project.id == project_id)
    ).scalar_one_or_none()
    if proj is None:
        raise ProblemError(status=404, title="Not Found", detail="Project not found in tenant.")
    task = ProjectTask(tenant_id=principal.tenant_id, project_id=project_id, title=body.title.strip())
    db.add(task)
    db.commit()
    return TaskResponse.model_validate(task)


@router.post("/hr/employees", response_model=EmployeeResponse, status_code=201)
def create_employee(
    body: EmployeeCreate,
    principal: Principal = Depends(require_permission("hr:write")),
    db: Session = Depends(get_db),
) -> EmployeeResponse:
    emp = HREmployee(
        tenant_id=principal.tenant_id,
        employee_number=f"EMP-{uuid.uuid4().hex[:6].upper()}",
        full_name=body.full_name.strip(),
        department=body.department.strip(),
        job_title=body.job_title.strip(),
        status="onboarding",
    )
    db.add(emp)
    db.flush()
    record_audit_and_outbox(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="hr.employee_created",
        event_type="hr.employee_created",
        resource_type="hr_employee",
        resource_id=emp.id,
        aggregate_version=emp.version,
        reason="Employee onboarding record created",
        correlation_id=principal.correlation_id,
        after_snapshot={"employee_number": emp.employee_number, "department": emp.department},
        outbox_payload={"employee_id": emp.id, "department": emp.department},
    )
    db.commit()
    return EmployeeResponse.model_validate(emp)


@router.get("/hr/employees", response_model=list[EmployeeResponse])
def list_employees(
    principal: Principal = Depends(require_permission("hr:read")),
    db: Session = Depends(get_db),
) -> list[EmployeeResponse]:
    rows = db.execute(
        select(HREmployee).where(HREmployee.tenant_id == principal.tenant_id).order_by(HREmployee.full_name.asc())
    ).scalars().all()
    return [EmployeeResponse.model_validate(e) for e in rows]


@router.get("/hr/leave", response_model=list[LeaveResponse])
def list_leave_requests(
    principal: Principal = Depends(require_permission("hr:read")),
    db: Session = Depends(get_db),
) -> list[LeaveResponse]:
    rows = db.execute(
        select(HRLeaveRequest)
        .where(HRLeaveRequest.tenant_id == principal.tenant_id)
        .order_by(HRLeaveRequest.created_at.desc())
    ).scalars().all()
    return [LeaveResponse.model_validate(lv) for lv in rows]


@router.post("/hr/leave", response_model=LeaveResponse, status_code=201)
def request_leave(
    body: LeaveCreate,
    principal: Principal = Depends(require_permission("hr:write")),
    db: Session = Depends(get_db),
) -> LeaveResponse:
    if body.end_date < body.start_date:
        raise ProblemError(status=422, title="Invalid Dates", detail="end_date cannot precede start_date.")
    emp = db.execute(
        select(HREmployee.id).where(HREmployee.tenant_id == principal.tenant_id, HREmployee.id == body.employee_id)
    ).scalar_one_or_none()
    if emp is None:
        raise ProblemError(status=404, title="Not Found", detail="Employee not found in tenant.")
    lv = HRLeaveRequest(
        tenant_id=principal.tenant_id,
        employee_id=body.employee_id,
        start_date=body.start_date,
        end_date=body.end_date,
        reason=body.reason.strip(),
        status="pending",
    )
    db.add(lv)
    db.commit()
    return LeaveResponse.model_validate(lv)


@router.post("/hr/leave/{leave_id}/decide", response_model=LeaveResponse)
def decide_leave(
    leave_id: str,
    body: LeaveDecision,
    principal: Principal = Depends(require_permission("hr:write")),
    db: Session = Depends(get_db),
) -> LeaveResponse:
    lv = db.execute(
        select(HRLeaveRequest).where(HRLeaveRequest.tenant_id == principal.tenant_id, HRLeaveRequest.id == leave_id)
    ).scalar_one_or_none()
    if lv is None:
        raise ProblemError(status=404, title="Not Found", detail="Leave request not found.")
    lv.status = body.decision
    lv.decided_by = principal.user_id
    lv.reason = body.reason.strip()
    lv.version += 1
    db.commit()
    return LeaveResponse.model_validate(lv)
