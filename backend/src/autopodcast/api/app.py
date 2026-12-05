"""Fabrique de l'application FastAPI."""

from fastapi import FastAPI

from autopodcast import __version__
from autopodcast.api.errors import register_error_handlers
from autopodcast.api.routers import health, meta
from autopodcast.api.schemas import ErrorResponse
from autopodcast.config.settings import Settings

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application et assemble routeurs, erreurs et configuration."""
    settings = settings or Settings.from_environment()

    app = FastAPI(
        title="Auto Podcast API",
        version=__version__,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=f"{API_PREFIX}/redoc",
        responses={
            404: {"model": ErrorResponse},
            422: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
        },
    )
    app.state.settings = settings

    app.include_router(meta.router, prefix=API_PREFIX)
    app.include_router(health.router, prefix=API_PREFIX)
    register_error_handlers(app)
    return app


def get_app() -> FastAPI:
    """Fabrique sans argument pour Uvicorn (--factory)."""
    return create_app()
