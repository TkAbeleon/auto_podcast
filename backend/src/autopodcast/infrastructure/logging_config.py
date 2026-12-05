"""Configuration centralisée de la journalisation."""

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure une journalisation lisible pour le backend."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
