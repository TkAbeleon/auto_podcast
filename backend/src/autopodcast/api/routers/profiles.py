"""Profils de podcast disponibles (lecture seule)."""

from fastapi import APIRouter

from autopodcast.api.schemas import ProfileOut
from autopodcast.domain.profiles import PROFILES

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("", response_model=list[ProfileOut], summary="Profils de podcast spécifiés")
def list_profiles() -> list[ProfileOut]:
    return [ProfileOut(id=p.id, name=p.name) for p in PROFILES.values()]
