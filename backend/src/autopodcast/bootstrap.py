"""Assemblage des composants du backend."""

from autopodcast.api.http_server import ApiServer
from autopodcast.api.routes import build_router
from autopodcast.config.settings import Settings


def create_server(settings: Settings) -> ApiServer:
    """Construit le serveur et injecte ses dépendances."""
    router = build_router()
    return ApiServer((settings.host, settings.port), router)
