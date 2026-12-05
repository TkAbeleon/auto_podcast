"""Médias d'un épisode."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MediaRole(str, Enum):
    """Seul le rôle voix off est spécifié pour l'instant (source unique par épisode)."""

    VOICE_OFF = "voice_off"


@dataclass(frozen=True, slots=True)
class MediaItem:
    id: str
    episode_id: str
    role: MediaRole
    original_filename: str
    stored_name: str
    format: str
    size_bytes: int
    created_at: datetime
