"""Dépendances FastAPI centralisées (configuration, services)."""

from typing import Annotated

from fastapi import Depends, Request

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.media import MediaService
from autopodcast.config.settings import Settings


def get_settings(request: Request) -> Settings:
    """Retourne la configuration attachée à l'application."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_episode_service(request: Request) -> EpisodeService:
    return request.app.state.episode_service


EpisodeServiceDep = Annotated[EpisodeService, Depends(get_episode_service)]


def get_media_service(request: Request) -> MediaService:
    return request.app.state.media_service


MediaServiceDep = Annotated[MediaService, Depends(get_media_service)]
