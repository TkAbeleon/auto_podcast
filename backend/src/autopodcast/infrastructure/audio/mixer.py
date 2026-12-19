"""Mixeur DSP de la timeline (déterministe, par blocs).

Le rendu lit chaque segment de la timeline dans son fichier source préparé,
applique les gains calculés (ducking des chants, atténuation du fond dédié)
et écrit le mélange par blocs d'une seconde : aucun épisode complet n'est
chargé en mémoire.

Enveloppes :
- génériques et voix : niveau de référence (0 dB), jamais modifiés ;
- chants : niveau nominal, atténué avec un gain RMS propre à chaque voix
  recouverte (règle G), des rampes d'attaque/relâchement linéaires configurables, et
  fondu d'entrée/sortie de 20 ms pour éviter les clics aux bornes ;
- fond dédié : niveau constant atténué, avec les mêmes fondus de bornes
  (le fond est le seul élément que le profil autorise à couper).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math
import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.timeline import SegmentKind, TimelinePlan, TimelineSegment

BLOCK_SECONDS = 1.0
EDGE_FADE_MS = 20.0
SONG_EDGE_FADE_MS = 120.0  # Fondu musical doux aux bornes d'un chant.
BED_EDGE_FADE_MS = 180.0  # Le fond dédié entre/sort sans changement brusque.
JOINT_FADE_MS = 5.0  # Raccord bord à bord entre deux répétitions du fond dédié.
OUTPUT_CHANNELS = 2

ProgressCallback = Callable[[float, str], None]

logger = logging.getLogger(__name__)


class MissingSourceError(RuntimeError):
    """Un fichier source nécessaire au rendu est absent."""


@dataclass(frozen=True, slots=True)
class RenderSources:
    """Fichiers préparés (à la fréquence du projet) pour chaque élément."""

    jingle_in: Path | None = None
    jingle_out: Path | None = None
    bed: Path | None = None
    voice_clean: Path | None = None
    songs: tuple[Path, ...] = ()

    def path_for(self, segment: TimelineSegment) -> Path:
        if segment.kind is SegmentKind.JINGLE_IN:
            if self.jingle_in is None:
                raise MissingSourceError("Le générique d'ouverture est manquant pour le rendu.")
            return self.jingle_in
        if segment.kind is SegmentKind.JINGLE_OUT:
            if self.jingle_out is None:
                raise MissingSourceError("Le générique de fin est manquant pour le rendu.")
            return self.jingle_out
        if segment.kind is SegmentKind.VOICE:
            if self.voice_clean is None:
                raise MissingSourceError("La piste de voix off nettoyée est manquante.")
            return self.voice_clean
        if segment.kind is SegmentKind.BED:
            if self.bed is None:
                raise MissingSourceError("Le fond dédié est manquant pour le rendu.")
            return self.bed
        if segment.kind is SegmentKind.SONG:
            index = _song_number(segment.label) - 1
            if index < 0 or index >= len(self.songs):
                raise MissingSourceError(f"Le fichier du chant {index + 1} est manquant.")
            return self.songs[index]
        raise ValueError(f"Type de segment inconnu : {segment.kind}")


def _song_number(label: str) -> int:
    digits = "".join(character for character in label if character.isdigit())
    return int(digits) if digits else 0


def _db_to_linear(db: float) -> float:
    return 10.0 ** (db / 20.0)


def _interpolate(points: list[tuple[float, float]], time_ms: float) -> float:
    if time_ms <= points[0][0]:
        return points[0][1]
    if time_ms >= points[-1][0]:
        return points[-1][1]
    for (t0, g0), (t1, g1) in zip(points, points[1:]):
        if t0 <= time_ms <= t1:
            if t1 <= t0:
                return g1
            ratio = (time_ms - t0) / (t1 - t0)
            # Courbe smoothstep : pente nulle au départ et à l'arrivée.
            eased = ratio * ratio * (3.0 - 2.0 * ratio)
            return g0 + (g1 - g0) * eased
    return points[-1][1]


def _fade_points(start_ms: float, end_ms: float, gain: float) -> list[tuple[float, float]]:
    return [(start_ms, 0.0), (start_ms + EDGE_FADE_MS, gain)]


def song_envelope_points(segment: TimelineSegment, settings: MontageSettings) -> list[tuple[float, float]]:
    """Construit une enveloppe musicale douce, avec un gain propre à chaque voix.

    Le chant qui commence déjà sous une voix monte progressivement jusqu'à son
    niveau ducké. Les autres entrées utilisent un fondu court avant l'attaque.
    Les attaques et relâchements sont ensuite interpolés avec une courbe smoothstep.
    """
    start = float(segment.start_ms)
    end = float(segment.end_ms)
    full = 1.0
    attack_ms = settings.duck_attack_s * 1000.0
    release_ms = settings.duck_release_s * 1000.0

    if segment.duck_gain_intervals_db:
        gain_intervals = tuple(
            (float(a), float(b), _db_to_linear(gain_db))
            for a, b, gain_db in segment.duck_gain_intervals_db
        )
    else:
        # Compatibilité avec les timelines sauvegardées avant le ducking adaptatif.
        duck = _db_to_linear(segment.duck_gain_db if segment.duck_gain_db is not None else 0.0)
        gain_intervals = tuple(
            (float(a), float(b), duck) for a, b in segment.duck_intervals_ms
        )

    # Détermine le niveau de départ : si le chant entre déjà sous une voix,
    # le fondu initial rejoint progressivement le niveau ducké (pas en 20 ms).
    first_overlap = next(
        ((a, b, gain) for a, b, gain in gain_intervals if a <= start < b),
        None,
    )
    if first_overlap is not None:
        fade_end = min(start + max(SONG_EDGE_FADE_MS, attack_ms), first_overlap[1], end)
        first_gain = first_overlap[2]
    else:
        next_duck_start = min((a for a, _, _ in gain_intervals if a > start), default=end)
        fade_end = min(start + SONG_EDGE_FADE_MS, next_duck_start, end)
        first_gain = full
    if fade_end <= start:
        fade_end = min(start + 1.0, end)

    points: list[tuple[float, float]] = [(start, 0.0), (fade_end, first_gain)]

    for interval_start, interval_end, duck in gain_intervals:
        a = max(interval_start, start)
        b = min(interval_end, end)
        if a >= end or b <= start:
            continue
        if a > start and a >= points[-1][0]:
            # Rejoint le niveau nominal, puis baisse progressivement sous la voix.
            if a > points[-1][0]:
                points.append((a, full))
            attack_end = min(a + attack_ms, b)
            points.append((attack_end, duck))
        # Une voix déjà présente au début est traitée par le fondu initial.
        if b < end:
            points.append((b, duck))
            release_end = min(b + release_ms, end)
            if release_end > b:
                points.append((release_end, full))
        else:
            points.append((b, duck))

    # Le fondu de fin reste présent même si la voix couvre jusqu'à la fin du chant.
    fade_start = max(start, end - SONG_EDGE_FADE_MS)
    fade_gain = _interpolate(points, fade_start)
    points = [(time_ms, gain) for time_ms, gain in points if time_ms < fade_start]
    points.extend(((fade_start, fade_gain), (end, 0.0)))
    return sorted(points, key=lambda item: item[0])


def bed_envelope_points(
    segment: TimelineSegment, fade_in_ms: float = BED_EDGE_FADE_MS, fade_out_ms: float = BED_EDGE_FADE_MS,
) -> list[tuple[float, float]]:
    """Fond dédié à niveau fixe, avec des fondus de début et de fin progressifs.

    Aux raccords entre répétitions (portions consécutives du même fond), le fondu
    est réduit à ``JOINT_FADE_MS`` : aucune superposition, donc aucun gain cumulé.
    """
    gain = _db_to_linear(segment.gain_db)
    start, end = float(segment.start_ms), float(segment.end_ms)
    half = (end - start) / 2.0
    fade_in = min(fade_in_ms, half)
    fade_out = min(fade_out_ms, half)
    return [(start, 0.0), (start + fade_in, gain), (end - fade_out, gain), (end, 0.0)]


def _smooth_interpolate_envelope(
    times_ms: np.ndarray, points: list[tuple[float, float]],
) -> np.ndarray:
    """Interpolation vectorisée smoothstep pour éviter les changements de gain brusques."""
    if len(points) < 2:
        return np.zeros_like(times_ms, dtype="float64")
    point_times = np.asarray([point[0] for point in points], dtype="float64")
    point_gains = np.asarray([point[1] for point in points], dtype="float64")
    indices = np.searchsorted(point_times, times_ms, side="right") - 1
    indices = np.clip(indices, 0, len(points) - 2)
    left_time = point_times[indices]
    right_time = point_times[indices + 1]
    span = right_time - left_time
    ratio = np.divide(
        times_ms - left_time, span,
        out=np.ones_like(times_ms, dtype="float64"), where=span > 0.0,
    )
    ratio = np.clip(ratio, 0.0, 1.0)
    eased = ratio * ratio * (3.0 - 2.0 * ratio)
    gains = point_gains[indices] + (point_gains[indices + 1] - point_gains[indices]) * eased
    gains = np.where(times_ms < point_times[0], 0.0, gains)
    return np.where(times_ms >= point_times[-1], 0.0, gains)


class TimelineRenderer:
    """Rend le mélange final d'une timeline par blocs d'une seconde."""

    def __init__(self, plan: TimelinePlan, sources: RenderSources, settings: MontageSettings) -> None:
        self.plan = plan
        self.sources = sources
        self.settings = settings
        self._sample_rate = settings.sample_rate
        self._handles: dict[int, sf.SoundFile] = {}
        self._segment_index: dict[int, int] = {
            id(segment): index for index, segment in enumerate(plan.segments)
        }

    def render(self, output_path: str | Path, progress: ProgressCallback | None = None) -> dict:
        """Écrit le WAV final et retourne ses mesures (durée, crête, taille)."""
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        segments = [s for s in self.plan.segments]
        if not segments:
            raise ValueError("La timeline ne contient aucun segment à rendre.")

        total_ms = max(segment.end_ms for segment in segments)
        logger.info(
            "Mixage DSP : sortie=%s segments=%d durée=%.2f min fréquence=%d Hz",
            output.name, len(segments), total_ms / 60_000.0, self._sample_rate,
        )
        total_frames = int(math.ceil(total_ms * self._sample_rate / 1000.0))
        block_frames = int(BLOCK_SECONDS * self._sample_rate)
        peak = 0.0

        envelope_cache = self._build_envelopes()
        temporary = output.with_name(f".{output.stem}.partial{output.suffix}")
        try:
            with sf.SoundFile(
                str(temporary), mode="w", samplerate=self._sample_rate,
                channels=OUTPUT_CHANNELS, format="WAV",
                subtype=self._wav_subtype(),
            ) as writer:
                written = 0
                while written < total_frames:
                    count = min(block_frames, total_frames - written)
                    block_start_ms = written * 1000.0 / self._sample_rate
                    block_end_ms = (written + count) * 1000.0 / self._sample_rate
                    mix = np.zeros((count, OUTPUT_CHANNELS), dtype="float64")

                    for segment in segments:
                        if segment.start_ms >= block_end_ms or segment.end_ms <= block_start_ms:
                            continue
                        gain = self._segment_gain(segment, block_start_ms, count, envelope_cache)
                        data = self._read_segment_frames(segment, written, count)
                        mix += data * gain[:, None]
                        peak = max(peak, float(np.max(np.abs(data * gain[:, None]))))

                    writer.write(mix.astype("float32"))
                    written += count
                    if progress is not None:
                        progress(min(written / total_frames, 1.0), "Mixage audio")
        except Exception:
            temporary.unlink(missing_ok=True)
            self._close_handles()
            raise

        self._close_handles()
        temporary.replace(output)
        peak_dbfs = _db_to_linear_to_dbfs(peak)
        logger.info(
            "Mixage DSP terminé : sortie=%s durée=%.2f min crête=%.2f dBFS taille=%d octets",
            output.name, total_ms / 60_000.0, peak_dbfs, output.stat().st_size,
        )
        return {
            "duration_ms": total_ms,
            "frames": total_frames,
            "sample_rate": self._sample_rate,
            "channels": OUTPUT_CHANNELS,
            "peak_dbfs": peak_dbfs,
            "size_bytes": output.stat().st_size,
            "path": str(output),
        }

    def _wav_subtype(self) -> str:
        return {"wav_16": "PCM_16", "wav_24": "PCM_24", "wav_float": "FLOAT"}[
            self.settings.output_format
        ]

    def _build_envelopes(self) -> dict[int, list[tuple[float, float]]]:
        cache: dict[int, list[tuple[float, float]]] = {}
        for index, segment in enumerate(self.plan.segments):
            if segment.kind is SegmentKind.SONG:
                cache[index] = song_envelope_points(segment, self.settings)
            elif segment.kind is SegmentKind.BED:
                joined_before = any(
                    other.kind is SegmentKind.BED and other.end_ms == segment.start_ms
                    for other in self.plan.segments
                )
                joined_after = any(
                    other.kind is SegmentKind.BED and other.start_ms == segment.end_ms
                    for other in self.plan.segments
                )
                cache[index] = bed_envelope_points(
                    segment,
                    JOINT_FADE_MS if joined_before else BED_EDGE_FADE_MS,
                    JOINT_FADE_MS if joined_after else BED_EDGE_FADE_MS,
                )
        return cache

    def _segment_gain(
        self,
        segment: TimelineSegment,
        block_start_ms: float,
        count: int,
        envelope_cache: dict[int, list[tuple[float, float]]],
    ) -> np.ndarray:
        times = block_start_ms + np.arange(count) * 1000.0 / self._sample_rate
        if segment.kind in (SegmentKind.SONG, SegmentKind.BED):
            points = envelope_cache[self._index_of(segment)]
            return _smooth_interpolate_envelope(times, points)
        return np.full(count, _db_to_linear(segment.gain_db))

    def _index_of(self, segment: TimelineSegment) -> int:
        try:
            return self._segment_index[id(segment)]
        except KeyError as exc:
            raise KeyError("Segment absent du plan.") from exc

    def _read_segment_frames(
        self, segment: TimelineSegment, block_start_frame: int, count: int
    ) -> np.ndarray:
        """Lit la portion du fichier source qui chevauche le bloc courant."""
        rate = self._sample_rate
        segment_start_frame = int(round(segment.start_ms * rate / 1000.0))
        segment_end_frame = int(round(segment.end_ms * rate / 1000.0))
        block_start_ms = block_start_frame * 1000.0 / rate
        block_end_ms = (block_start_frame + count) * 1000.0 / rate

        overlap_start_ms = max(block_start_ms, segment.start_ms)
        overlap_end_ms = min(block_end_ms, segment.end_ms)
        if overlap_end_ms <= overlap_start_ms:
            return np.zeros((count, OUTPUT_CHANNELS))

        source_start_ms = segment.source_start_ms + (overlap_start_ms - segment.start_ms)
        source_end_ms = segment.source_start_ms + (overlap_end_ms - segment.start_ms)
        first_frame = int(round(source_start_ms * rate / 1000.0))
        frames_to_read = int(math.ceil((source_end_ms - source_start_ms) * rate / 1000.0))

        handle = self._handle_for(segment)
        file_frames = len(handle)
        first_frame = min(first_frame, file_frames)
        frames_to_read = min(frames_to_read, file_frames - first_frame)
        if frames_to_read <= 0:
            # Source plus courte que le segment (ex. fond dédié trop court) :
            # le silence comble la fin du segment, sans erreur bloquante.
            return np.zeros((count, OUTPUT_CHANNELS))
        handle.seek(first_frame)
        data = handle.read(frames=frames_to_read, dtype="float64", always_2d=True)
        if data.shape[0] == 0:
            return np.zeros((count, OUTPUT_CHANNELS))
        data = self._to_stereo(data)

        offset_frames = int(round((overlap_start_ms - block_start_ms) * rate / 1000.0))
        result = np.zeros((count, OUTPUT_CHANNELS), dtype="float64")
        end_position = min(offset_frames + data.shape[0], count)
        if offset_frames < count and end_position > offset_frames:
            result[offset_frames:end_position] = data[: end_position - offset_frames]
        return result

    def _to_stereo(self, data: np.ndarray) -> np.ndarray:
        if data.shape[1] == OUTPUT_CHANNELS:
            return data
        if data.shape[1] == 1:
            return np.repeat(data, OUTPUT_CHANNELS, axis=1)
        return data[:, :OUTPUT_CHANNELS]

    def _handle_for(self, segment: TimelineSegment) -> sf.SoundFile:
        key = self._index_of(segment)
        if key not in self._handles:
            path = self.sources.path_for(segment)
            handle = sf.SoundFile(str(path), mode="r")
            if int(handle.samplerate) != self._sample_rate:
                handle.close()
                raise ValueError(
                    "Un fichier source n'est pas à la fréquence du projet : "
                    "la préparation des médias est requise."
                )
            self._handles[key] = handle
        return self._handles[key]

    def _close_handles(self) -> None:
        for handle in self._handles.values():
            try:
                handle.close()
            except Exception:  # pragma: no cover - fermeture best effort
                pass
        self._handles.clear()


def _db_to_linear_to_dbfs(peak_linear: float) -> float:
    if peak_linear <= 0.0:
        return -math.inf
    return 20.0 * math.log10(peak_linear)
