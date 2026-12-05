"""Point d'entrée : python -m autopodcast."""

import uvicorn

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings
from autopodcast.infrastructure.logging_config import configure_logging


def main() -> None:
    """Charge la configuration et démarre Uvicorn."""
    settings = Settings.from_environment()
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
