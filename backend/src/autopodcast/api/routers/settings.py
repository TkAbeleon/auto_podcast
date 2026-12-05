"""Réglages de montage d'un épisode (validés par le domaine)."""

from fastapi import APIRouter

from autopodcast.api.dependencies import EpisodeServiceDep
from autopodcast.api.schemas import MontageSettingsModel
from autopodcast.application.errors import ApplicationError
from autopodcast.domain.montage import MontageSettings

router = APIRouter(prefix="/episodes/{episode_id}/settings", tags=["settings"])


@router.get("", response_model=MontageSettingsModel, summary="Lire les réglages de montage")
def get_settings(episode_id: str, service: EpisodeServiceDep) -> MontageSettingsModel:
    episode = service.get_episode(episode_id)
    return MontageSettingsModel(**episode.montage_settings.to_dict())


@router.put("", response_model=MontageSettingsModel, summary="Mettre à jour les réglages de montage")
def put_settings(episode_id: str, body: MontageSettingsModel, service: EpisodeServiceDep) -> MontageSettingsModel:
    try:
        settings = MontageSettings(**body.model_dump())
        updated = service.update_settings(episode_id, settings)
    except ValueError as exc:
        raise ApplicationError("invalid_settings", str(exc)) from exc
    return MontageSettingsModel(**updated.montage_settings.to_dict())
