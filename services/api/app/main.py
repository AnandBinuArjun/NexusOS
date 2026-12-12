from __future__ import annotations

import logging
import os
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.ai.router import router as ai_router
from app.audit.router import router as audit_router
from app.core.config import get_settings
from app.core.errors import ProblemError, problem_exception_handler, problem_response, validation_exception_handler
from app.core.logging import configure_logging
from app.core.rate_limit import RedisRateLimiter, SlidingWindowRateLimiter
from app.db.base import Base, SessionLocal, engine
from app.domains.compliance.router import router as compliance_router
from app.domains.crm.router import router as crm_router
from app.domains.finance.ledger_router import router as ledger_router
from app.domains.finance.router import router as finance_router
from app.domains.identity.router import router as identity_router
from app.domains.inventory.router import router as inventory_router
from app.domains.onboarding.router import router as onboarding_router
from app.domains.projects.router import router as projects_hr_router
from app.domains.reports.router import router as reports_router
from app.domains.sales.router import router as sales_router
from app.domains.support.router import router as support_router
from app.domains.workflows.router import router as workflows_router
from app.integrations.contact_center_router import router as contact_center_router
from app.policy.approvals_router import router as approvals_router
from app.rag.router import router as rag_router

logger = logging.getLogger("nexusos.api")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="NexusOS API",
        version="0.1.0",
        description="AI-native autonomous ERP & CRM platform (Phase 0–2: Identity, CRM, Sales, Draft Invoices, Approvals, Workflows, Audit).",
        openapi_url="/api/v1/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Tenant-Id",
            "X-CSRF-Token",
            "Idempotency-Key",
            "If-Match",
            "X-Correlation-Id",
        ],
    )

    app.add_exception_handler(ProblemError, problem_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore[arg-type]

    redis_url = os.environ.get("REDIS_URL", "").strip()
    rate_limiter: RedisRateLimiter | SlidingWindowRateLimiter = SlidingWindowRateLimiter(
        max_requests=240, window_seconds=60
    )
    auth_rate_limiter: RedisRateLimiter | SlidingWindowRateLimiter = SlidingWindowRateLimiter(
        max_requests=30, window_seconds=60
    )
    if redis_url:
        try:
            import redis as redis_pkg  # type: ignore[import-not-found]

            redis_client = redis_pkg.from_url(redis_url, socket_timeout=1.0)
            rate_limiter = RedisRateLimiter(
                redis_client,
                max_requests=240,
                window_seconds=60,
            )
            auth_rate_limiter = RedisRateLimiter(
                redis_client,
                max_requests=30,
                window_seconds=60,
                prefix="nexusos:rl:auth:",
            )
            logger.info("Configured Redis-backed distributed rate limiter.")
        except Exception as exc:
            logger.warning("Redis client unavailable (%s); using in-process sliding-window rate limiter.", exc)

    sensitive_prefixes = (
        "/api/v1/auth/oidc",
        "/api/v1/auth/dev-token",
        "/api/v1/onboarding/workspaces",
        "/api/v1/invitations",
    )

    @app.middleware("http")
    async def correlation_and_logging_middleware(request: Request, call_next):
        correlation_id = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        if request.url.path not in {"/healthz", "/readyz"} and settings.environment != "test":
            client_ip = request.client.host if request.client else "unknown"
            # Key by client IP (never unverified X-Tenant-Id header, which clients could rotate to evade quotas).
            limiter = auth_rate_limiter if request.url.path.startswith(sensitive_prefixes) else rate_limiter
            allowed, retry_after = limiter.allow(f"ip:{client_ip}")
            if not allowed:
                resp = problem_response(
                    request,
                    status=429,
                    title="Too Many Requests",
                    detail="Rate limit exceeded. Retry after the indicated window.",
                    error_type="https://nexusos.invalid/problems/rate-limited",
                )
                resp.headers["Retry-After"] = str(retry_after)
                return resp
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled server exception", extra={"correlation_id": correlation_id, "path": request.url.path})
            return problem_response(
                request,
                status=500,
                title="Internal Server Error",
                detail="An unexpected error occurred.",
            )
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Correlation-Id"] = correlation_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if settings.environment in {"staging", "production"}:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        if request.url.path.startswith("/api/v1/auth"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        logger.info(
            "request_completed",
            extra={
                "correlation_id": correlation_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response

    @app.get("/healthz", tags=["System"])
    def healthz() -> dict[str, str]:
        return {"status": "ok", "environment": settings.environment}

    @app.get("/readyz", tags=["System"])
    def readyz() -> dict[str, str]:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {
            "status": "ready",
            "database_engine": "postgresql" if settings.is_postgres else "sqlite_local_dev_only",
        }

    # For zero-dependency local SQLite dev only; Postgres uses migrations/sql/0001_phase0_phase1_schema_rls.sql.
    if not settings.is_postgres and settings.environment in {"local", "test"}:
        Base.metadata.create_all(bind=engine)

    app.include_router(identity_router, prefix="/api/v1")
    app.include_router(crm_router, prefix="/api/v1")
    app.include_router(sales_router, prefix="/api/v1")
    app.include_router(finance_router, prefix="/api/v1")
    app.include_router(ledger_router, prefix="/api/v1")
    app.include_router(inventory_router, prefix="/api/v1")
    app.include_router(onboarding_router, prefix="/api/v1")
    app.include_router(projects_hr_router, prefix="/api/v1")
    app.include_router(approvals_router, prefix="/api/v1")
    app.include_router(workflows_router, prefix="/api/v1")
    app.include_router(support_router, prefix="/api/v1")
    app.include_router(rag_router, prefix="/api/v1")
    app.include_router(ai_router, prefix="/api/v1")
    app.include_router(contact_center_router, prefix="/api/v1")
    app.include_router(reports_router, prefix="/api/v1")
    app.include_router(compliance_router, prefix="/api/v1")
    app.include_router(audit_router, prefix="/api/v1")
    return app


app = create_app()
