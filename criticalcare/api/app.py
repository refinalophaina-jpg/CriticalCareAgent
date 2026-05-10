"""FastAPI app factory."""

from fastapi import FastAPI

from criticalcare.api.middleware import APIKeyMiddleware, TimingMiddleware
from criticalcare.api.routes import health, query, schema


def create_app() -> FastAPI:
    app = FastAPI(
        title="CriticalCareAgent",
        description="Pharmacotherapy reasoning system for the acute care continuum (ED -> ICU)",
        version="0.1.0",
    )
    app.add_middleware(TimingMiddleware)
    app.add_middleware(APIKeyMiddleware)

    app.include_router(health.router, tags=["meta"])
    app.include_router(schema.router, tags=["meta"])
    app.include_router(query.router, tags=["reasoning"])

    return app


app = create_app()
