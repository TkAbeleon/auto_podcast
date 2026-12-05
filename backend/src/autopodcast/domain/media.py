"""Médias d'un épisode.

Les rôles correspondent aux éléments prévus par le profil 01
« Alternance voix / chants avec fonds superposés » :

- ``voice_off`` : source unique de voix off (règle commune) ;
- ``opening_jingle`` / ``ending_jingle`` : génériques protégés ;
- ``song`` : chants conservés intégralement, dans leur ordre éditorial ;
- ``dedicated_bed`` : fond musical dédié accompagnant les voix.

Les autres profils pourront ajouter leurs propres rôles quand leur
spécification existera.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class MediaRole(str, Enum):
    """Rôles de média spécifiés pour le profil 01."""

    VOICE_OFF = "voice_off"
    OPENING_JINGLE = "opening_jingle"
    ENDING_JINGLE = "ending_jingle"
    SONG = "song"
    DEDICATED_BED = "dedicated_bed"

    @property
    def is_unique_per_episode(self) -> bool:
        """Rôles ne pouvant contenir qu'un seul fichier par épisode.

        La voix off est unique (règle commune). Le profil 01 prévoit un
        générique d'ouverture, un générique de fin et un fond dédié.
        """
        return self in (
            MediaRole.VOICE_OFF,
            MediaRole.OPENING_JINGLE,
            MediaRole.ENDING_JINGLE,
            MediaRole.DEDICATED_BED,
        )

    @property
    def is_ordered(self) -> bool:
        """Rôles dont l'ordre éditorial doit être conservé."""
        return self is MediaRole.SONG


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
    order_index: int | None = None
