"""Route d'information sur l'API."""

from fastapi import APIRouter

from autopodcast.api.schemas import ApiInformation, EndpointInfo

router = APIRouter(tags=["meta"])

_ENDPOINTS = [
    ("GET", "/api/v1"),
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/profiles"),
    ("GET", "/api/v1/profiles/{profile_id}"),
    ("GET", "/api/v1/episodes"),
    ("POST", "/api/v1/episodes"),
    ("GET", "/api/v1/episodes/{episode_id}"),
    ("PATCH", "/api/v1/episodes/{episode_id}"),
    ("DELETE", "/api/v1/episodes/{episode_id}"),
    ("GET", "/api/v1/episodes/{episode_id}/settings"),
    ("PUT", "/api/v1/episodes/{episode_id}/settings"),
    ("GET", "/api/v1/episodes/{episode_id}/media"),
    ("POST", "/api/v1/episodes/{episode_id}/media"),
    ("POST", "/api/v1/episodes/{episode_id}/media/voice-off"),
    ("PATCH", "/api/v1/episodes/{episode_id}/media/{media_id}"),
    ("DELETE", "/api/v1/episodes/{episode_id}/media/{media_id}"),
    ("POST", "/api/v1/episodes/{episode_id}/analysis"),
    ("GET", "/api/v1/episodes/{episode_id}/analysis"),
    ("POST", "/api/v1/episodes/{episode_id}/voice-off/segmentation"),
    ("POST", "/api/v1/episodes/{episode_id}/montage"),
    ("GET", "/api/v1/episodes/{episode_id}/montage"),
    ("GET", "/api/v1/episodes/{episode_id}/timeline"),
    ("GET", "/api/v1/episodes/{episode_id}/audio/montage"),
    ("GET", "/api/v1/episodes/{episode_id}/audio/voice-off-clean"),
    ("GET", "/api/v1/episodes/{episode_id}/audio/media/{media_id}"),
    ("GET", "/api/v1/episodes/{episode_id}/tasks"),
    ("GET", "/api/v1/tasks/{task_id}"),
]


@router.get("", response_model=ApiInformation, summary="Informations sur l'API")
def get_api_information() -> ApiInformation:
    return ApiInformation(
        name="Auto Podcast API",
        api_version="v1",
        endpoints=[EndpointInfo(method=method, path=path) for method, path in _ENDPOINTS],
    )
