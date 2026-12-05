"""Route d'information sur l'API."""

from fastapi import APIRouter

from autopodcast.api.schemas import ApiInformation, EndpointInfo

router = APIRouter(tags=["meta"])


@router.get("", response_model=ApiInformation, summary="Informations sur l'API")
def get_api_information() -> ApiInformation:
    return ApiInformation(
        name="Auto Podcast API",
        api_version="v1",
        endpoints=[
            EndpointInfo(method="GET", path="/api/v1"),
            EndpointInfo(method="GET", path="/api/v1/health"),
            EndpointInfo(method="GET", path="/api/v1/profiles"),
            EndpointInfo(method="GET", path="/api/v1/episodes"),
            EndpointInfo(method="POST", path="/api/v1/episodes"),
            EndpointInfo(method="GET", path="/api/v1/episodes/{episode_id}"),
            EndpointInfo(method="GET", path="/api/v1/episodes/{episode_id}/media"),
            EndpointInfo(method="POST", path="/api/v1/episodes/{episode_id}/media/voice-off"),
            EndpointInfo(method="POST", path="/api/v1/episodes/{episode_id}/voice-off/segmentation"),
            EndpointInfo(method="GET", path="/api/v1/tasks/{task_id}"),
        ],
    )
