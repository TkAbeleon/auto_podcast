"""Cas d'utilisation liés à l'état de l'application."""

from autopodcast import __version__


def get_health_status() -> dict[str, str]:
    """Retourne un état minimal utilisable par l'interface Web."""
    return {
        "status": "ok",
        "service": "auto-podcast-backend",
        "version": __version__,
    }
