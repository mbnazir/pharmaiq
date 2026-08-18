import logging
from http import HTTPStatus

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from app.core.request_context import request_id_var

logger = logging.getLogger("pharmaiq.error")


def problem_response(
    request: Request,
    *,
    status_code: int,
    detail: str,
    title: str | None = None,
    headers: dict[str, str] | None = None,
    extensions: dict[str, object] | None = None,
) -> JSONResponse:
    try:
        default_title = HTTPStatus(status_code).phrase
    except ValueError:
        default_title = "Error"
    body: dict[str, object] = {
        "type": "about:blank",
        "title": title or default_title,
        "status": status_code,
        "detail": detail,
        "instance": request.url.path,
        "request_id": request_id_var.get(),
    }
    if extensions:
        body.update(extensions)
    return JSONResponse(
        body,
        status_code=status_code,
        headers=headers,
        media_type="application/problem+json",
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "The request could not be completed"
    return problem_response(
        request,
        status_code=exc.status_code,
        detail=detail,
        headers=exc.headers,
    )


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    errors = [
        {
            "type": error["type"],
            "location": [str(part) for part in error["loc"]],
            "message": error["msg"],
        }
        for error in exc.errors()
    ]
    return problem_response(
        request,
        status_code=422,
        title="Validation failed",
        detail="One or more request fields are invalid",
        extensions={"errors": errors},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_exception path=%s request_id=%s",
        request.url.path,
        request_id_var.get(),
        exc_info=exc,
    )
    return problem_response(
        request,
        status_code=500,
        detail="An unexpected error occurred",
    )


def install_problem_handlers(application: FastAPI) -> None:
    application.add_exception_handler(StarletteHTTPException, http_exception_handler)
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, validation_exception_handler)
    application.add_exception_handler(Exception, unhandled_exception_handler)
