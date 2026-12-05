"""Modèle métier de la piste unique de voix off.

Les silences d'au moins 20 secondes sont des marqueurs présents dans
l'enregistrement source. Ils servent à repérer les interventions, puis
sont retirés de la piste vocale extraite.
"""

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
    """Enregistrement unique, segmenté dans l'ordre, marqueurs exclus de la voix."""

    source_path: str
    segments: tuple[VoiceSegment, ...] = ()
    minimum_marker_duration_ms: int = MINIMUM_VOICE_GAP_MS

    def __post_init__(self) -> None:
        normalized_path = self.source_path.strip()
        if not normalized_path:
            raise ValueError("La source de la piste de voix off est obligatoire.")

        object.__setattr__(self, "source_path", normalized_path)

        if (isinstance(self.minimum_marker_duration_ms, bool) or not isinstance(self.minimum_marker_duration_ms, int) or self.minimum_marker_duration_ms <= 0):
            raise ValueError("La durée minimale du marqueur doit être un entier positif.")
        normalized_segments = tuple(self.segments)
        if any(not isinstance(segment, VoiceSegment) for segment in normalized_segments):
            raise TypeError("Chaque élément doit être un VoiceSegment.")

        object.__setattr__(self, "segments", normalized_segments)
        self._validate_order_and_markers()

    def _validate_order_and_markers(self) -> None:
        """Vérifie l'ordre source et la présence du silence-marqueur de 20 s."""
        previous_end_ms: int | None = None

        for position, segment in enumerate(self.segments, start=1):
            if previous_end_ms is not None:
                marker_silence_ms = segment.start_ms - previous_end_ms

                if marker_silence_ms < self.minimum_marker_duration_ms:
                    raise ValueError(
                        f"Les segments vocaux {position - 1} et {position} "
                        f"doivent être séparés dans la source par un marqueur "
                        f"silencieux d'au moins "
                        f"{self.minimum_marker_duration_ms / 1000:g} secondes "
                        f"(durée fournie : {marker_silence_ms / 1000:.3f} s)."
                    )

            previous_end_ms = segment.end_ms

    @property
    def marker_silences_ms(self) -> tuple[int, ...]:
        """Durées des silences-marqueurs détectés dans la source, dans l'ordre."""
        return tuple(
            current.start_ms - previous.end_ms
            for previous, current in zip(self.segments, self.segments[1:])
        )

    @property
    def removed_marker_duration_ms(self) -> int:
        """Durée cumulée des silences-marqueurs qui ne doivent pas être exportés."""
        return sum(self.marker_silences_ms)

    @property
    def compacted_segments(self) -> tuple[VoiceSegment, ...]:
        """Positions des interventions après retrait des marqueurs.

        Les segments sont replacés bout à bout dans une piste vocale nettoyée.
        Cette piste compacte sert de matériau d'entrée au planificateur du
        profil ; elle ne fixe pas leurs positions dans le montage final.
        """
        compacted: list[VoiceSegment] = []
        cursor_ms = 0

        for segment in self.segments:
            duration_ms = segment.end_ms - segment.start_ms
            compacted.append(
                VoiceSegment(
                    start_ms=cursor_ms,
                    end_ms=cursor_ms + duration_ms,
                )
            )
            cursor_ms += duration_ms

        return tuple(compacted)
