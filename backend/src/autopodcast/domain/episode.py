"""Entité Episode (indépendante de tout framework).

Les statuts suivent le cycle décrit par l'interface :
brouillon → (analyse) → prêt à vérifier → (montage) → terminé,
avec les états intermédiaires et d'échec.
"""

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.profiles import PROFILES

TITLE_MAX_LENGTH = 120


class EpisodeStatus(str, Enum):
    """Cycle de vie d'un épisode.

    - ``draft`` : brouillon, médias en préparation ;
    - ``analyzing`` : analyse des médias en cours ;
    - ``ready_to_check`` : médias analysés, prêt pour le montage ;
    - ``conflict_detected`` : le planificateur a détecté un conflit bloquant ;
    - ``rendering`` : montage (timeline + rendu audio) en cours ;
    - ``completed`` : montage terminé, résultat disponible ;
    - ``failed`` : la dernière opération a échoué.
    """

    DRAFT = "draft"
    ANALYZING = "analyzing"
    READY_TO_CHECK = "ready_to_check"
    CONFLICT_DETECTED = "conflict_detected"
    RENDERING = "rendering"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Episode:
    id: str
    title: str
    profile_id: str
    status: EpisodeStatus
    created_at: datetime
    updated_at: datetime
    montage_settings: MontageSettings = MontageSettings()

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
        return cls(
            episode_id, cls.validate_title(title), profile_id,
            EpisodeStatus.DRAFT, now, now, MontageSettings(),
        )

    def touch(self) -> "Episode":
        return replace(self, updated_at=datetime.now(timezone.utc))

    def with_status(self, status: "EpisodeStatus") -> "Episode":
        return replace(self.touch(), status=status)

    def with_settings(self, settings: MontageSettings) -> "Episode":
        return replace(self.touch(), montage_settings=settings)
