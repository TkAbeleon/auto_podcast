"""Fabrique de l'application FastAPI."""

from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from autopodcast import __version__
from autopodcast.api.errors import register_error_handlers
from autopodcast.api.routers import (
    audio,
    episodes,
    health,
    media,
    meta,
    montage,
    profiles,
    settings as settings_router,
    tasks,
    timeline,
)
from autopodcast.api.routers.processing import analysis_router, processing_router
from autopodcast.api.schemas import ErrorResponse
from autopodcast.application.analysis import MediaAnalysisService
from autopodcast.application.episodes import EpisodeService
from autopodcast.application.media import MediaService
from autopodcast.application.montage import MontageService
from autopodcast.application.tasks import TaskManager
from autopodcast.application.voice_off_processing import VoiceOffProcessingService
from autopodcast.config.settings import Settings
from autopodcast.infrastructure.logging_config import configure_logging
from autopodcast.infrastructure.storage.episode_artifacts import EpisodeArtifactStore
from autopodcast.infrastructure.storage.json_episode_repository import JsonEpisodeRepository
from autopodcast.infrastructure.storage.media_store import FileMediaStore
from autopodcast.infrastructure.storage.upload_policy import UploadPolicy

API_PREFIX = "/api/v1"


class TrailingSlashMiddleware:
    """Traite `/chemin/` comme `/chemin` (comportement de l'ancien routeur)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            path = scope["path"]
            if path.startswith(API_PREFIX) and len(path) > 1 and path.endswith("/"):
                scope = {**scope, "path": path.rstrip("/") or "/"}
        await self.app(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construit l'application et assemble routeurs, erreurs et configuration."""
    settings = settings or Settings.from_environment()
    configure_logging(settings.log_level)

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

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        """Évite une 404 inutile lorsque le navigateur demande le favicon."""
        return Response(status_code=204)

    episode_service = EpisodeService(JsonEpisodeRepository(settings.data_dir), settings.data_dir)
    artifacts = EpisodeArtifactStore(settings.data_dir)
    task_manager = TaskManager()
    media_service = MediaService(
        episode_service,
        FileMediaStore(settings.data_dir),
        UploadPolicy(max_size_bytes=settings.max_upload_bytes),
        artifacts,
        task_manager.has_active_for_episode,
    )

    app.state.settings = settings
    app.state.episode_service = episode_service
    app.state.media_service = media_service
    app.state.task_manager = task_manager
    app.state.voice_off_processing = VoiceOffProcessingService(
        episode_service, media_service, task_manager, settings.default_silence_threshold_dbfs,
    )
    app.state.analysis_service = MediaAnalysisService(episode_service, media_service, task_manager)
    app.state.montage_service = MontageService(
        episode_service, media_service, task_manager, settings.default_silence_threshold_dbfs,
    )
    app.add_middleware(TrailingSlashMiddleware)

    app.include_router(meta.router, prefix=API_PREFIX)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(profiles.router, prefix=API_PREFIX)
    app.include_router(episodes.router, prefix=API_PREFIX)
    app.include_router(settings_router.router, prefix=API_PREFIX)
    app.include_router(media.router, prefix=API_PREFIX)
    app.include_router(processing_router, prefix=API_PREFIX)
    app.include_router(analysis_router, prefix=API_PREFIX)
    app.include_router(montage.router, prefix=API_PREFIX)
    app.include_router(timeline.router, prefix=API_PREFIX)
    app.include_router(audio.router, prefix=API_PREFIX)
    app.include_router(tasks.router, prefix=API_PREFIX)
    app.include_router(tasks.episode_router, prefix=API_PREFIX)
    register_error_handlers(app)
    if settings.frontend_dir.is_dir():
        # Même origine que l'API : aucune politique CORS nécessaire.
        app.mount("/app", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app


def get_app() -> FastAPI:
    """Fabrique sans argument pour Uvicorn (--factory)."""
    return create_app()
