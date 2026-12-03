"""Voyed Aether API — FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import jobs
from .config import get_settings
from .ratelimit import RateLimiter
from .routers import admin, analyses, earth_ai, infrastructure, orbital, science_v2, space_weather, system

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Single-process deployment assumption (Dockerfile runs one uvicorn worker): jobs left queued/processing
    # by a previous process can never finish, so they are marked failed instead of hanging forever.
    await jobs.recover_interrupted()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        lifespan=lifespan,
        title="Voyed Aether API",
        version=system.API_VERSION,
        description="Scientific intelligence API. Every scientific response carries data class, provenance, methodology and limitations.",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,  # bearer tokens, not cookies
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    limiter = RateLimiter(settings.rate_limit_per_minute)

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        if request.url.path.startswith("/v1/"):
            retry = limiter.check(request)
            if retry:
                return JSONResponse({"detail": {"code": "rate_limited", "message": "Too many requests; slow down."}}, status_code=429,
                                    headers={"Retry-After": str(retry)})
        return await call_next(request)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if not response.headers.get("Cache-Control"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        errors = [{"loc": list(e.get("loc", ())), "msg": str(e.get("msg", "")), "type": e.get("type")} for e in exc.errors()]
        message = "; ".join(e["msg"].removeprefix("Value error, ") for e in errors[:3]) or "Request validation failed."
        return JSONResponse(status_code=422, content={"detail": {"code": "invalid_request", "message": message, "errors": errors}})

    for r in (system.router, space_weather.router, orbital.router, admin.router, science_v2.router, analyses.router, infrastructure.router, earth_ai.router):
        app.include_router(r)
    return app


app = create_app()
