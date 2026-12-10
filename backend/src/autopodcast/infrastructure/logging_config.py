"""Configuration centralisée de la journalisation."""

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure une journalisation lisible pour le backend."""
    numeric_level = getattr(logging, level.upper())
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # Uvicorn peut déjà avoir installé ses handlers : régler explicitement
    # le niveau du logger applicatif garantit alors que nos événements passent.
    logging.getLogger("autopodcast").setLevel(numeric_level)
