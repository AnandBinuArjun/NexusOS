from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_LOCAL_DEV_AUTH"] = "true"
os.environ["LOCAL_DEV_JWT_SECRET"] = "test-only-secret-key-at-least-32-characters-long"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.core.auth import create_local_dev_token  # noqa: E402
from app.db import models  # noqa: F401, E402
from app.db.base import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_database  # noqa: E402


@pytest.fixture()
def test_db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestingSession() as db:
        tenant_ids = seed_database(db)
    yield TestingSession, tenant_ids
    engine.dispose()


@pytest.fixture()
def test_db_and_client(test_db_session):
    TestingSession, tenant_ids = test_db_session
    app = create_app()

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    client = TestClient(app)
    yield client, TestingSession, tenant_ids


def auth_headers(oidc_subject: str, email: str, tenant_slug: str | None = None, **extra: str) -> dict[str, str]:
    token = create_local_dev_token(oidc_subject=oidc_subject, email=email)
    headers = {"Authorization": f"Bearer {token}"}
    if tenant_slug:
        headers["X-Tenant-Id"] = tenant_slug
    headers.update(extra)
    return headers
