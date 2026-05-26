"""FastAPI application factory.

Wires up CORS, structured logging, request-id middleware, exception handlers
and the v1 router. Lifespan starts/stops the session janitor.
"""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import AppError, ErrorCode
from app.core.logging import configure_logging, get_logger, set_request_id, set_session_id

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    log.info("startup", extra={"version": __version__})

    from app.services.session_service import get_session_store

    store = get_session_store()
    await store.start()
    try:
        yield
    finally:
        try:
            await store.stop()
        except Exception as exc:  # pragma: no cover - shutdown hardening
            log.exception("session_store_stop_failed", extra={"error": str(exc)})
        log.info("shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        default_response_class=JSONResponse,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.backend_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        set_request_id(request_id)
        session_id = request.headers.get("x-session-id")
        set_session_id(session_id)

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except AppError as exc:
            response = JSONResponse(
                status_code=exc.status_code,
                content={"error": exc.to_dict()},
            )
        except Exception as exc:
            log.exception("unhandled_exception", extra={"path": request.url.path, "error": str(exc)})
            response = JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": ErrorCode.INTERNAL_ERROR.value,
                        "message": "Internal server error.",
                        "details": {},
                    }
                },
            )
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["x-request-id"] = request_id
        log.info(
            "http_request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        log.warning(
            "app_error",
            extra={"code": exc.code.value, "err_message": exc.message, "details": exc.details},
        )
        return JSONResponse(status_code=exc.status_code, content={"error": exc.to_dict()})

    @app.exception_handler(ValidationError)
    async def validation_handler(_: Request, exc: ValidationError) -> JSONResponse:
        log.warning("validation_error", extra={"errors": exc.errors()})
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": ErrorCode.INVALID_INPUT.value,
                    "message": "Request validation failed.",
                    "details": {"errors": exc.errors()},
                }
            },
        )

    app.include_router(api_router)

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"name": settings.app_name, "version": __version__, "docs": "/docs"}

    return app


app = create_app()
