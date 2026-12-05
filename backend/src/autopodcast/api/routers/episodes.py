"""Routes des épisodes : handlers minces, logique dans EpisodeService."""

from fastapi import APIRouter, status

from autopodcast.api.dependencies import EpisodeServiceDep
from autopodcast.api.schemas import EpisodeCreate, EpisodeOut
from autopodcast.domain.episode import Episode

router = APIRouter(prefix="/episodes", tags=["episodes"])


def _to_out(episode: Episode) -> EpisodeOut:
    return EpisodeOut(
        id=episode.id, title=episode.title, profile_id=episode.profile_id,
        status=episode.status.value, created_at=episode.created_at, updated_at=episode.updated_at,
    )


@router.post("", response_model=EpisodeOut, status_code=status.HTTP_201_CREATED, summary="Créer un épisode")
def create_episode(body: EpisodeCreate, service: EpisodeServiceDep) -> EpisodeOut:
    return _to_out(service.create_episode(body.title, body.profile_id))


@router.get("", response_model=list[EpisodeOut], summary="Lister les épisodes")
def list_episodes(service: EpisodeServiceDep) -> list[EpisodeOut]:
    return [_to_out(e) for e in service.list_episodes()]


@router.get("/{episode_id}", response_model=EpisodeOut, summary="Lire un épisode")
def get_episode(episode_id: str, service: EpisodeServiceDep) -> EpisodeOut:
    return _to_out(service.get_episode(episode_id))
