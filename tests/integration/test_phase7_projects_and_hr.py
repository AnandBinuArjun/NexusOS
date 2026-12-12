"""Phase 7 Gate: Bounded Projects & Segregated HR Domain Tests."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from app.core.auth import create_local_dev_token, get_current_user, get_principal, require_permission
from app.core.errors import ProblemError
from app.domains.projects.router import (
    EmployeeCreate,
    LeaveCreate,
    LeaveDecision,
    ProjectCreate,
    TaskCreate,
    create_employee,
    create_project,
    create_project_task,
    decide_leave,
    request_leave,
)


def _req(corr_id: str = "p7-corr-1"):
    return SimpleNamespace(state=SimpleNamespace(correlation_id=corr_id))


def _principal(db, subject: str, email: str, tenant_slug: str):
    token = create_local_dev_token(oidc_subject=subject, email=email)
    user = get_current_user(request=_req(), authorization=f"Bearer {token}", session_cookie=None, x_csrf_token=None, db=db)
    return get_principal(request=_req(), x_tenant_id=tenant_slug, user=user, db=db)


def test_projects_and_cross_tenant_isolation(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        proj = create_project(body=ProjectCreate(name="ERP Rollout Phase 1"), principal=admin, db=db)
        task = create_project_task(project_id=proj.id, body=TaskCreate(title="Configure chart of accounts"), principal=admin, db=db)
        assert task.project_id == proj.id

        with pytest.raises(ProblemError) as xt:
            create_project_task(project_id=proj.id, body=TaskCreate(title="Cross tenant task"), principal=globex, db=db)
        assert xt.value.status == 404


def test_hr_segregation_and_leave_lifecycle(test_db_session):
    TestingSession, _ids = test_db_session
    with TestingSession() as db:
        admin = _principal(db, "dev|alice-acme", "alice@acme.demo.invalid", "acme-demo")
        sales = _principal(db, "dev|bob-acme-sales", "bob@acme.demo.invalid", "acme-demo")
        globex = _principal(db, "dev|dave-globex", "dave@globex.demo.invalid", "globex-demo")

        # Salesperson strictly barred from HR permissions.
        with pytest.raises(ProblemError) as deny_read:
            require_permission("hr:read")(sales)
        assert deny_read.value.status == 403

        emp = create_employee(
            body=EmployeeCreate(full_name="Priya Nair", department="Engineering", job_title="Platform Engineer"),
            principal=admin,
            db=db,
        )
        assert emp.status == "onboarding"

        # Invalid date range rejected (422).
        with pytest.raises(ProblemError) as bad_dates:
            request_leave(
                body=LeaveCreate(
                    employee_id=emp.id,
                    start_date=date(2026, 12, 20),
                    end_date=date(2026, 12, 18),
                ),
                principal=admin,
                db=db,
            )
        assert bad_dates.value.status == 422

        lv = request_leave(
            body=LeaveCreate(
                employee_id=emp.id,
                start_date=date(2026, 12, 21),
                end_date=date(2026, 12, 24),
                reason="Annual leave",
            ),
            principal=admin,
            db=db,
        )
        assert lv.status == "pending"

        decided = decide_leave(
            leave_id=lv.id,
            body=LeaveDecision(decision="approved", reason="Cover arranged"),
            principal=admin,
            db=db,
        )
        assert decided.status == "approved"

        # Cross-tenant cannot decide HR leave request.
        with pytest.raises(ProblemError) as xh:
            decide_leave(
                leave_id=lv.id,
                body=LeaveDecision(decision="rejected", reason="Tamper"),
                principal=globex,
                db=db,
            )
        assert xh.value.status == 404
