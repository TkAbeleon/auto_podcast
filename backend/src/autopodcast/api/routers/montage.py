"""Montage automatique : lancement du traitement et consultation du résultat."""

import json

from fastapi import APIRouter, status

from autopodcast.api.dependencies import EpisodeServiceDep, MediaServiceDep, MontageServiceDep
from autopodcast.api.routers._task_output import task_to_out
from autopodcast.api.schemas import MontageStatusOut, TaskOut

router = APIRouter(prefix="/episodes/{episode_id}/montage", tags=["montage"])


@router.post("", response_model=TaskOut, status_code=status.HTTP_202_ACCEPTED,
             summary="Générer le montage (timeline + rendu audio, tâche asynchrone)")
def start_montage(episode_id: str, service: MontageServiceDep) -> TaskOut:
    return task_to_out(service.start_montage(episode_id))


@router.get("", response_model=MontageStatusOut, summary="État du montage de l'épisode")
def get_montage(
    episode_id: str, service: MontageServiceDep, episodes: EpisodeServiceDep,
    media: MediaServiceDep,
) -> MontageStatusOut:
    episode = episodes.get_episode(episode_id)
    timeline = media.artifacts.load_timeline(episode_id)
    render_info = _stored_render(media, episode_id)
    return MontageStatusOut(
        episode_status=episode.status.value,
        has_timeline=timeline is not None,
        has_render=render_info is not None,
        render=render_info,
    )


def _stored_render(media: MediaServiceDep, episode_id: str) -> dict | None:
    """Mesures du rendu persistées par le montage (lecture rapide, sans décoder)."""
    path = media.output_path(episode_id, "montage.json")
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
