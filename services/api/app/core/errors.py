from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

PROBLEM_MEDIA_TYPE = "application/problem+json"


class ProblemError(Exception):
    """RFC 9457 Problem Details exception."""

    def __init__(
        self,
        *,
        status: int,
        title: str,
        detail: str,
        error_type: str = "about:blank",
        errors: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.title = title
        self.detail = detail
        self.error_type = error_type
        self.errors = errors


def problem_response(
    request: Request,
    *,
    status: int,
    title: str,
    detail: str,
    error_type: str = "about:blank",
    errors: list[dict[str, Any]] | None = None,
) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    body: dict[str, Any] = {
        "type": error_type,
        "title": title,
        "status": status,
        "detail": detail,
        "instance": str(request.url.path),
        "correlation_id": correlation_id,
    }
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(status_code=status, content=body, media_type=PROBLEM_MEDIA_TYPE)


async def problem_exception_handler(request: Request, exc: ProblemError) -> JSONResponse:
    return problem_response(
        request,
        status=exc.status,
        title=exc.title,
        detail=exc.detail,
        error_type=exc.error_type,
        errors=exc.errors,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    cleaned = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", "Invalid input"), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    return problem_response(
        request,
        status=422,
        title="Validation Error",
        detail="One or more request fields are invalid.",
        error_type="https://nexusos.invalid/problems/validation-error",
        errors=cleaned,
    )
