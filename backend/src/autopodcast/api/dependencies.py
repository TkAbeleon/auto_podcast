"""Dépendances FastAPI centralisées (configuration, services)."""

from typing import Annotated

from fastapi import Depends, Request

from autopodcast.application.analysis import MediaAnalysisService
from autopodcast.application.episodes import EpisodeService
from autopodcast.application.media import MediaService
from autopodcast.application.montage import MontageService
from autopodcast.application.tasks import TaskManager
from autopodcast.application.voice_off_processing import VoiceOffProcessingService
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


def get_task_manager(request: Request) -> TaskManager:
    return request.app.state.task_manager


TaskManagerDep = Annotated[TaskManager, Depends(get_task_manager)]


def get_processing_service(request: Request) -> VoiceOffProcessingService:
    return request.app.state.voice_off_processing


ProcessingServiceDep = Annotated[VoiceOffProcessingService, Depends(get_processing_service)]


def get_analysis_service(request: Request) -> MediaAnalysisService:
    return request.app.state.analysis_service


AnalysisServiceDep = Annotated[MediaAnalysisService, Depends(get_analysis_service)]


def get_montage_service(request: Request) -> MontageService:
    return request.app.state.montage_service


MontageServiceDep = Annotated[MontageService, Depends(get_montage_service)]
