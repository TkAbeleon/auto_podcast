"""Routeur HTTP minimal, indépendant du transport."""

from collections.abc import Callable
from urllib.parse import urlsplit

from autopodcast.api.response import ApiResponse


RouteHandler = Callable[[], ApiResponse]


class Router:
    """Associe une méthode et un chemin à une fonction de traitement."""

    def __init__(self) -> None:
        self._routes: dict[tuple[str, str], RouteHandler] = {}

    def add(self, method: str, path: str, handler: RouteHandler) -> None:
        """Enregistre une route."""
        key = (method.upper(), self._normalize_path(path))
        if key in self._routes:
            raise ValueError(f"Route déjà enregistrée : {key[0]} {key[1]}")
        self._routes[key] = handler

    def dispatch(self, method: str, raw_path: str) -> ApiResponse:
        """Exécute la route correspondante ou renvoie 404/405."""
        path = self._normalize_path(urlsplit(raw_path).path)
        normalized_method = method.upper()
        handler = self._routes.get((normalized_method, path))

        if handler is not None:
            return handler()

        allowed_methods = sorted(
            route_method
            for route_method, route_path in self._routes
            if route_path == path
        )

        if allowed_methods:
            return ApiResponse(
                status_code=405,
                body={
                    "error": {
                        "code": "method_not_allowed",
                        "message": "Cette méthode HTTP n'est pas autorisée pour cette route.",
                    }
                },
                headers={"Allow": ", ".join(allowed_methods)},
            )

        return ApiResponse(
            status_code=404,
            body={
                "error": {
                    "code": "not_found",
                    "message": "La route demandée n'existe pas.",
                }
            },
        )

    @staticmethod
    def _normalize_path(path: str) -> str:
        """Normalise les chemins sans supprimer les segments significatifs."""
        if not path:
            return "/"
        if path != "/" and path.endswith("/"):
            return path[:-1]
        return path
