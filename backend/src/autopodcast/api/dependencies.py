"""Dépendances FastAPI centralisées (configuration, services)."""

from typing import Annotated

from fastapi import Depends, Request

from autopodcast.config.settings import Settings


def get_settings(request: Request) -> Settings:
    """Retourne la configuration attachée à l'application."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_settings)]
