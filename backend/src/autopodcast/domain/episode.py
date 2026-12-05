"""Entité Episode (indépendante de tout framework)."""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum

from autopodcast.domain.profiles import PROFILES

TITLE_MAX_LENGTH = 120


class EpisodeStatus(str, Enum):
    """Seul l'état brouillon existe tant que l'analyse et le montage ne sont pas implémentés."""

    DRAFT = "draft"


@dataclass(frozen=True, slots=True)
class Episode:
    id: str
    title: str
    profile_id: str
    status: EpisodeStatus
    created_at: datetime
    updated_at: datetime

    @staticmethod
    def validate_title(title: str) -> str:
        cleaned = " ".join(title.split())
        if not cleaned:
            raise ValueError("Le titre de l'épisode est obligatoire.")
        if len(cleaned) > TITLE_MAX_LENGTH:
            raise ValueError(f"Le titre ne peut pas dépasser {TITLE_MAX_LENGTH} caractères.")
        return cleaned

    @classmethod
    def create(cls, episode_id: str, title: str, profile_id: str) -> "Episode":
        if profile_id not in PROFILES:
            raise ValueError("Le profil de podcast demandé n'existe pas.")
        now = datetime.now(timezone.utc)
        return cls(episode_id, cls.validate_title(title), profile_id, EpisodeStatus.DRAFT, now, now)

    def touch(self) -> "Episode":
        return replace(self, updated_at=datetime.now(timezone.utc))
