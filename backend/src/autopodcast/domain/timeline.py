"""Modèles de la timeline de montage et du rapport de validation.

La timeline décrit les positions temporelles finales calculées par le
planificateur d'un profil. Elle est sérialisée en JSON pour l'éditeur et
servir de plan d'exécution au mixeur DSP. Les positions sont en
millisecondes sur la timeline finale ; les positions source sont en
millisecondes relatives au fichier concerné.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class SegmentKind(str, Enum):
    """Types de segments présents sur la timeline."""

    JINGLE_IN = "jingle_in"
    JINGLE_OUT = "jingle_out"
    VOICE = "voice"
    SONG = "song"
    BED = "bed"


class CheckState(str, Enum):
    """État d'un contrôle de validation (jamais la couleur seule côté interface)."""

    PASS = "pass"
    WARNING = "warning"
    BLOCKED = "blocked"
    NOT_CHECKED = "not_checked"


@dataclass(frozen=True, slots=True)
class TimelineSegment:
    """Un bloc audio positionné sur la timeline finale.

    ``media_id`` désigne le média source (absent pour la voix, qui provient
    de la piste nettoyée unique). ``source_start_ms``/``source_end_ms``
    délimitent la plage lue dans ce fichier. ``gain_db`` est le niveau de
    référence du segment ; ``duck_intervals_ms`` et ``duck_gain_db`` ne
    s'appliquent qu'aux chants (profil 01, règle G).
    """

    kind: SegmentKind
    start_ms: int
    end_ms: int
    label: str
    media_id: str | None = None
    source_start_ms: int = 0
    source_end_ms: int = 0
    gain_db: float = 0.0
    duck_gain_db: float | None = None
    duck_intervals_ms: tuple[tuple[int, int], ...] = ()
    duck_gain_intervals_db: tuple[tuple[int, int, float], ...] = ()
    protected: bool = False

    def __post_init__(self) -> None:
        if self.end_ms <= self.start_ms:
            raise ValueError("Un segment de timeline doit avoir une durée strictement positive.")

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "start_ms": self.start_ms,
            "end_ms": self.end_ms,
            "duration_ms": self.duration_ms,
            "label": self.label,
            "media_id": self.media_id,
            "source_start_ms": self.source_start_ms,
            "source_end_ms": self.source_end_ms,
            "gain_db": self.gain_db,
            "duck_gain_db": self.duck_gain_db,
            "duck_intervals_ms": [list(interval) for interval in self.duck_intervals_ms],
            "duck_gain_intervals_db": [list(interval) for interval in self.duck_gain_intervals_db],
            "protected": self.protected,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimelineSegment":
        return cls(
            kind=SegmentKind(data["kind"]),
            start_ms=int(data["start_ms"]),
            end_ms=int(data["end_ms"]),
            label=data["label"],
            media_id=data.get("media_id"),
            source_start_ms=int(data.get("source_start_ms", 0)),
            source_end_ms=int(data.get("source_end_ms", 0)),
            gain_db=float(data.get("gain_db", 0.0)),
            duck_gain_db=data.get("duck_gain_db"),
            duck_intervals_ms=tuple(tuple(interval) for interval in data.get("duck_intervals_ms", [])),
            duck_gain_intervals_db=tuple(tuple(interval) for interval in data.get("duck_gain_intervals_db", [])),
            protected=bool(data.get("protected", False)),
        )


@dataclass(frozen=True, slots=True)
class ValidationCheck:
    """Un contrôle métier du profil, avec un état explicite et un détail."""

    check_id: str
    label: str
    state: CheckState
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "label": self.label,
            "state": self.state.value,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ValidationCheck":
        return cls(
            check_id=data["check_id"],
            label=data["label"],
            state=CheckState(data["state"]),
            detail=data.get("detail", ""),
        )


@dataclass(frozen=True, slots=True)
class TimelinePlan:
    """Résultat du planificateur : segments, repères et rapport de validation."""

    profile_id: str
    segments: tuple[TimelineSegment, ...] = ()
    checks: tuple[ValidationCheck, ...] = ()
    # Positions (source) des silences-marqueurs retirés : repères de
    # diagnostic uniquement, jamais diffusés (règle commune de voix off).
    removed_markers_ms: tuple[tuple[int, int], ...] = ()
    total_duration_ms: int = 0

    @property
    def has_blocking_conflicts(self) -> bool:
        return any(check.state is CheckState.BLOCKED for check in self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "segments": [segment.to_dict() for segment in self.segments],
            "checks": [check.to_dict() for check in self.checks],
            "removed_markers_ms": [list(marker) for marker in self.removed_markers_ms],
            "total_duration_ms": self.total_duration_ms,
            "has_blocking_conflicts": self.has_blocking_conflicts,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimelinePlan":
        return cls(
            profile_id=data["profile_id"],
            segments=tuple(TimelineSegment.from_dict(s) for s in data.get("segments", [])),
            checks=tuple(ValidationCheck.from_dict(c) for c in data.get("checks", [])),
            removed_markers_ms=tuple(tuple(m) for m in data.get("removed_markers_ms", [])),
            total_duration_ms=int(data.get("total_duration_ms", 0)),
        )
