"""Point d'entrée : python -m autopodcast."""

from autopodcast.bootstrap import create_server
from autopodcast.config.settings import Settings
from autopodcast.infrastructure.logging_config import configure_logging


def main() -> None:
    """Charge la configuration et démarre le serveur HTTP."""
    settings = Settings.from_environment()
    configure_logging(settings.log_level)

    server = create_server(settings)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt demandé.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
