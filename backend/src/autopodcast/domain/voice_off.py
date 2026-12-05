"""Modèle métier de la piste unique de voix off."""

from dataclasses import dataclass


MINIMUM_VOICE_GAP_MS = 20_000


@dataclass(frozen=True, slots=True)
class VoiceSegment:
    """Intervention vocale détectée dans l'enregistrement source.

    Les positions sont exprimées en millisecondes, relatives au début
    de l'enregistrement original.
    """

    start_ms: int
    end_ms: int

    def __post_init__(self) -> None:
        if self.start_ms < 0:
            raise ValueError("Le début d'un segment vocal ne peut pas être négatif.")
        if self.end_ms <= self.start_ms:
            raise ValueError("La fin d'un segment vocal doit être après son début.")


@dataclass(frozen=True, slots=True)
class VoiceOffTrack:
    """Unique enregistrement de voix off d'un épisode, segmenté dans l'ordre."""

    source_path: str
    segments: tuple[VoiceSegment, ...] = ()

    def __post_init__(self) -> None:
        normalized_path = self.source_path.strip()
        if not normalized_path:
            raise ValueError("La source de la piste de voix off est obligatoire.")

        object.__setattr__(self, "source_path", normalized_path)

        normalized_segments = tuple(self.segments)
        if any(not isinstance(segment, VoiceSegment) for segment in normalized_segments):
            raise TypeError("Chaque élément doit être un VoiceSegment.")

        object.__setattr__(self, "segments", normalized_segments)
        self._validate_order_and_silence()

    def _validate_order_and_silence(self) -> None:
        """Vérifie l'ordre et le séparateur silencieux minimal de 20 secondes."""
        previous_end_ms: int | None = None

        for position, segment in enumerate(self.segments, start=1):
            if previous_end_ms is not None:
                silence_ms = segment.start_ms - previous_end_ms

                if silence_ms < MINIMUM_VOICE_GAP_MS:
                    raise ValueError(
                        f"Les segments vocaux {position - 1} et {position} "
                        f"doivent être séparés par au moins "
                        f"{MINIMUM_VOICE_GAP_MS // 1000} secondes de silence "
                        f"(écart fourni : {silence_ms / 1000:.3f} s)."
                    )

            previous_end_ms = segment.end_ms
