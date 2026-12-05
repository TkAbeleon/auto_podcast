"""Détection et retrait des silences-marqueurs de la voix off.

Le traitement est effectué en deux passes et par blocs afin d'éviter de
charger un long enregistrement entier en mémoire.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path

import numpy as np
import soundfile as sf

from autopodcast.domain.voice_off import (
    MINIMUM_VOICE_GAP_MS,
    VoiceOffTrack,
    VoiceSegment,
)


@dataclass(frozen=True, slots=True)
class SilenceMarkerSettings:
    """Paramètres explicites de détection.

    Le seuil dBFS est obligatoire : aucun niveau arbitraire n'est choisi
    tant que le comportement réel des enregistrements n'a pas été validé.
    """

    silence_threshold_dbfs: float
    frame_duration_ms: float = 10.0
    windows_per_block: int = 512
    minimum_marker_duration_ms: int = MINIMUM_VOICE_GAP_MS

    def __post_init__(self) -> None:
        if not math.isfinite(self.silence_threshold_dbfs):
            raise ValueError("Le seuil de silence doit être un nombre fini.")
        if not -120.0 <= self.silence_threshold_dbfs < 0.0:
            raise ValueError(
                "Le seuil de silence doit être compris entre -120 dBFS et 0 dBFS exclu."
            )
        if not math.isfinite(self.frame_duration_ms):
            raise ValueError("La durée de fenêtre doit être un nombre fini.")
        if not 1.0 <= self.frame_duration_ms <= 100.0:
            raise ValueError("La durée de fenêtre doit être comprise entre 1 et 100 ms.")
        if (isinstance(self.minimum_marker_duration_ms, bool) or not isinstance(self.minimum_marker_duration_ms, int) or self.minimum_marker_duration_ms <= 0):
            raise ValueError("minimum_marker_duration_ms doit être un entier positif.")
        if (
            isinstance(self.windows_per_block, bool)
            or not isinstance(self.windows_per_block, int)
            or self.windows_per_block < 1
        ):
            raise ValueError("windows_per_block doit être un entier strictement positif.")


@dataclass(frozen=True, slots=True)
class VoiceOffAnalysis:
    """Résultat de l'analyse, avec positions exactes en frames source."""

    track: VoiceOffTrack
    sample_rate: int
    channels: int
    source_frames: int
    marker_frame_ranges: tuple[tuple[int, int], ...]
    speech_frame_ranges: tuple[tuple[int, int], ...]

    @property
    def marker_silences_ms(self) -> tuple[int, ...]:
        return tuple(
            _frames_to_ms(end - start, self.sample_rate)
            for start, end in self.marker_frame_ranges
        )

    @property
    def removed_marker_duration_ms(self) -> int:
        return sum(self.marker_silences_ms)

    @property
    def source_duration_ms(self) -> int:
        return _frames_to_ms(self.source_frames, self.sample_rate)

    @property
    def cleaned_duration_ms(self) -> int:
        total_frames = sum(end - start for start, end in self.speech_frame_ranges)
        return _frames_to_ms(total_frames, self.sample_rate)


class VoiceOffAudioSegmenter:
    """Analyse une source unique et retire uniquement ses marqueurs internes."""

    def __init__(self, settings: SilenceMarkerSettings) -> None:
        self.settings = settings

    def analyze(self, source_path: str | Path) -> VoiceOffAnalysis:
        """Détecte les silences-marqueurs sans charger le fichier entier."""
        source = Path(source_path)
        if not source.is_file():
            raise FileNotFoundError(f"Enregistrement de voix off introuvable : {source}")

        with sf.SoundFile(str(source), mode="r") as audio:
            sample_rate = int(audio.samplerate)
            channels = int(audio.channels)
            total_frames = int(audio.frames)

            if total_frames <= 0:
                raise ValueError("L'enregistrement de voix off est vide.")

            frame_samples = max(
                1,
                int(round(sample_rate * self.settings.frame_duration_ms / 1000.0)),
            )
            block_frames = frame_samples * self.settings.windows_per_block
            amplitude_threshold = 10.0 ** (self.settings.silence_threshold_dbfs / 20.0)
            minimum_marker_frames = math.ceil(
                self.settings.minimum_marker_duration_ms * sample_rate / 1000.0
            )

            silent_runs: list[tuple[int, int]] = []
            active_run_start: int | None = None
            active_run_end: int | None = None
            cursor = 0

            while cursor < total_frames:
                frames_to_read = min(block_frames, total_frames - cursor)
                block = audio.read(
                    frames=frames_to_read,
                    dtype="float32",
                    always_2d=True,
                )
                if block.shape[0] == 0:
                    break

                if not np.isfinite(block).all():
                    raise ValueError(
                        "L'enregistrement contient des échantillons NaN ou infinis."
                    )

                offset = 0
                while offset < block.shape[0]:
                    frame = block[offset : offset + frame_samples]
                    frame_start = cursor + offset
                    frame_end = frame_start + frame.shape[0]

                    # Tous les canaux doivent être sous le seuil pour
                    # considérer la fenêtre entière comme silencieuse.
                    frame64 = frame.astype(np.float64, copy=False)
                    channel_rms = np.sqrt(np.mean(frame64 * frame64, axis=0))
                    frame_rms = float(np.max(channel_rms))
                    is_silent = frame_rms <= amplitude_threshold

                    if is_silent:
                        if active_run_start is None:
                            active_run_start = frame_start
                        active_run_end = frame_end
                    elif active_run_start is not None:
                        assert active_run_end is not None
                        silent_runs.append((active_run_start, active_run_end))
                        active_run_start = None
                        active_run_end = None

                    offset += frame.shape[0]

                cursor += block.shape[0]

            if active_run_start is not None and active_run_end is not None:
                silent_runs.append((active_run_start, active_run_end))

        # Un marqueur doit séparer deux zones de contenu. Les silences
        # au tout début ou à la toute fin du fichier sont conservés.
        marker_ranges = tuple(
            (start, end)
            for start, end in silent_runs
            if start > 0
            and end < total_frames
            and end - start >= minimum_marker_frames
        )

        speech_ranges = self._complement_ranges(total_frames, marker_ranges)
        if not speech_ranges:
            raise ValueError("Aucune intervention vocale exploitable n'a été trouvée.")

        segments = tuple(
            VoiceSegment(
                start_ms=_frames_to_ms(start, sample_rate),
                end_ms=_frames_to_ms(end, sample_rate),
            )
            for start, end in speech_ranges
        )

        track = VoiceOffTrack(
            source_path=str(source.resolve()),
            segments=segments,
            minimum_marker_duration_ms=self.settings.minimum_marker_duration_ms,
        )

        return VoiceOffAnalysis(
            track=track,
            sample_rate=sample_rate,
            channels=channels,
            source_frames=total_frames,
            marker_frame_ranges=marker_ranges,
            speech_frame_ranges=speech_ranges,
        )

    def write_clean_track(
        self,
        source_path: str | Path,
        output_path: str | Path,
        analysis: VoiceOffAnalysis,
    ) -> Path:
        """Écrit les interventions bout à bout dans un WAV float32."""
        source = Path(source_path)
        destination = Path(output_path)

        if not source.is_file():
            raise FileNotFoundError(f"Enregistrement de voix off introuvable : {source}")
        if source.resolve() == destination.resolve():
            raise ValueError("Le fichier nettoyé doit être différent du fichier source.")
        if destination.suffix.lower() != ".wav":
            raise ValueError("La piste nettoyée doit être exportée au format .wav.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(
            f".{destination.stem}.partial{destination.suffix}"
        )

        try:
            with sf.SoundFile(str(source), mode="r") as reader:
                if (
                    int(reader.samplerate) != analysis.sample_rate
                    or int(reader.channels) != analysis.channels
                    or int(reader.frames) != analysis.source_frames
                ):
                    raise RuntimeError(
                        "Le fichier source a changé depuis l'analyse ; relancez la segmentation."
                    )

                with sf.SoundFile(
                    str(temporary),
                    mode="w",
                    samplerate=analysis.sample_rate,
                    channels=analysis.channels,
                    format="WAV",
                    subtype="FLOAT",
                ) as writer:
                    for start_frame, end_frame in analysis.speech_frame_ranges:
                        reader.seek(start_frame)
                        remaining = end_frame - start_frame

                        while remaining > 0:
                            block = reader.read(
                                frames=min(65_536, remaining),
                                dtype="float32",
                                always_2d=True,
                            )
                            if block.shape[0] == 0:
                                raise RuntimeError(
                                    "Lecture incomplète pendant l'extraction de la voix off."
                                )
                            writer.write(block)
                            remaining -= block.shape[0]

            temporary.replace(destination)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

        return destination.resolve()

    @staticmethod
    def _complement_ranges(
        total_frames: int,
        marker_ranges: tuple[tuple[int, int], ...],
    ) -> tuple[tuple[int, int], ...]:
        """Retourne les intervalles à conserver, dans l'ordre source."""
        speech_ranges: list[tuple[int, int]] = []
        cursor = 0

        for marker_start, marker_end in marker_ranges:
            if marker_start < cursor or marker_end > total_frames:
                raise RuntimeError("Les marqueurs détectés ne sont pas correctement ordonnés.")
            if marker_start > cursor:
                speech_ranges.append((cursor, marker_start))
            cursor = marker_end

        if cursor < total_frames:
            speech_ranges.append((cursor, total_frames))

        return tuple(speech_ranges)


def _frames_to_ms(frames: int, sample_rate: int) -> int:
    """Convertit une position ou une durée en millisecondes."""
    return int(round(frames * 1000.0 / sample_rate))
