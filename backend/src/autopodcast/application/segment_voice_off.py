"""Cas d'utilisation : segmenter et nettoyer une source de voix off."""

from dataclasses import dataclass
from pathlib import Path

from autopodcast.domain.voice_off import VoiceOffTrack
from autopodcast.infrastructure.audio.voice_off_segmenter import (
    SilenceMarkerSettings,
    VoiceOffAudioSegmenter,
)


@dataclass(frozen=True, slots=True)
class VoiceOffSegmentationResult:
    """Résumé métier du nettoyage réalisé."""

    track: VoiceOffTrack
    cleaned_file: Path
    sample_rate: int
    channels: int
    source_duration_ms: int
    cleaned_duration_ms: int
    marker_silences_ms: tuple[int, ...]

    @property
    def removed_marker_duration_ms(self) -> int:
        return sum(self.marker_silences_ms)


def segment_voice_off(
    source_path: str | Path,
    output_path: str | Path,
    settings: SilenceMarkerSettings,
) -> VoiceOffSegmentationResult:
    """Détecte les marqueurs de 20 s et écrit la voix sans ces marqueurs.

    Le seuil dBFS est fourni explicitement dans settings ; aucun seuil
    de silence implicite n'est appliqué.
    """
    segmenter = VoiceOffAudioSegmenter(settings)
    analysis = segmenter.analyze(source_path)
    cleaned_file = segmenter.write_clean_track(
        source_path=source_path,
        output_path=output_path,
        analysis=analysis,
    )

    return VoiceOffSegmentationResult(
        track=analysis.track,
        cleaned_file=cleaned_file,
        sample_rate=analysis.sample_rate,
        channels=analysis.channels,
        source_duration_ms=analysis.source_duration_ms,
        cleaned_duration_ms=analysis.cleaned_duration_ms,
        marker_silences_ms=analysis.marker_silences_ms,
    )
