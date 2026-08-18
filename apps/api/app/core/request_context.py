import contextvars
import logging
import re
import secrets
import time
from uuid import uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")
logger = logging.getLogger("pharmaiq.request")
TRACEPARENT_PATTERN = re.compile(
    r"^(?P<version>[0-9a-f]{2})-(?P<trace_id>[0-9a-f]{32})-(?P<span_id>[0-9a-f]{16})-"
    r"(?P<flags>[0-9a-f]{2})$"
)


def resolve_traceparent(value: str | None) -> tuple[str, str]:
    if value:
        match = TRACEPARENT_PATTERN.fullmatch(value.lower())
        if (
            match
            and match.group("version") != "ff"
            and match.group("trace_id") != "0" * 32
            and match.group("span_id") != "0" * 16
        ):
            trace_id = match.group("trace_id")
            return trace_id, f"00-{trace_id}-{secrets.token_hex(8)}-{match.group('flags')}"
    trace_id = secrets.token_hex(16)
    return trace_id, f"00-{trace_id}-{secrets.token_hex(8)}-01"


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        trace_id, response_traceparent = resolve_traceparent(request.headers.get("traceparent"))
        request_token = request_id_var.set(request_id)
        trace_token = trace_id_var.set(trace_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info(
                "request_completed method=%s path=%s duration_ms=%.2f tenant_id=%s",
                request.method,
                request.url.path,
                elapsed_ms,
                request.headers.get("X-Tenant-ID", "-"),
            )
            request_id_var.reset(request_token)
            trace_id_var.reset(trace_token)
        response.headers["X-Request-ID"] = request_id
        response.headers["Traceparent"] = response_traceparent
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response
