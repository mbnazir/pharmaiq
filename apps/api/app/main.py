from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.problems import install_problem_handlers
from app.core.request_context import RequestContextMiddleware
from app.core.version import APP_VERSION


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="PharmaIQ API",
        version=APP_VERSION,
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Traceparent",
            "X-Request-ID",
            "X-Tenant-ID",
        ],
        expose_headers=["Traceparent", "X-Request-ID"],
    )
    install_problem_handlers(application)
    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()
