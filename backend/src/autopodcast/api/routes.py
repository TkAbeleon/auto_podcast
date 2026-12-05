"""Déclaration centralisée des routes de l'API."""

from autopodcast.api.response import ApiResponse
from autopodcast.api.router import Router
from autopodcast.application.health import get_health_status


def get_api_information() -> ApiResponse:
    """Retourne les informations publiques sur cette version de l'API."""
    return ApiResponse(
        status_code=200,
        body={
            "name": "Auto Podcast API",
            "api_version": "v1",
            "endpoints": [
                {"method": "GET", "path": "/api/v1"},
                {"method": "GET", "path": "/api/v1/health"},
            ],
        },
    )


def get_health() -> ApiResponse:
    """Expose l'état du backend sans exposer de détails internes."""
    return ApiResponse(status_code=200, body=get_health_status())


def build_router() -> Router:
    """Construit le routeur de l'API."""
    router = Router()
    router.add("GET", "/api/v1", get_api_information)
    router.add("GET", "/api/v1/health", get_health)
    return router
