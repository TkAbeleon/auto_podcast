"""Segmentation de la voix off d'un épisode, exécutée comme tâche longue.

Les bornes détectées sont persistées dans ``work/voice_off_segments.json`` :
le résultat reste disponible après redémarrage et sert au planificateur de
timeline (le marqueur de 20 s n'est jamais diffusé ni comptabilisé).
"""

import json
from pathlib import Path
from typing import Any

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError, ConflictError
from autopodcast.application.media import MediaService
from autopodcast.application.segment_voice_off import segment_voice_off
from autopodcast.application.tasks import TaskManager
from autopodcast.domain.media import MediaRole
from autopodcast.domain.profiles import SESSIONS_VOIX_OFF
from autopodcast.domain.tasks import Task
from autopodcast.infrastructure.audio.voice_off_segmenter import SilenceMarkerSettings

TASK_KIND = "voice_off_segmentation"


class VoiceOffProcessingService:
    def __init__(
        self, episodes: EpisodeService, media: MediaService, tasks: TaskManager,
        default_threshold_dbfs: float,
    ) -> None:
        self._episodes = episodes
        self._media = media
        self._tasks = tasks
        self._default_threshold = default_threshold_dbfs

    def start_segmentation(self, episode_id: str, threshold_dbfs: float | None) -> Task:
        episode = self._episodes.get_episode(episode_id)
        threshold = self._default_threshold if threshold_dbfs is None else threshold_dbfs
        minimum_marker_ms = 7_000 if episode.profile_id == SESSIONS_VOIX_OFF.id else 20_000
        try:
            settings = SilenceMarkerSettings(silence_threshold_dbfs=threshold, minimum_marker_duration_ms=minimum_marker_ms)
        except ValueError as exc:
            raise ApplicationError("invalid_threshold", str(exc)) from exc

        voice = next((m for m in self._media.list_media(episode_id) if m.role is MediaRole.VOICE_OFF), None)
        if voice is None:
            raise ConflictError("voice_off_missing", "Importez d'abord la source de voix off de cet épisode.")
        source = self._media.source_path(voice)
        output = self._media.work_path(episode_id, "voice_off_clean.wav")
        bounds_path = self._media.work_path(episode_id, "voice_off_segments.json")

        def job(reporter) -> dict[str, Any]:
            reporter(0.05, "Analyse du marqueur de silence")
            reporter.log(
                f"Segmentation de « {voice.original_filename} » (seuil {settings.silence_threshold_dbfs} dBFS)"
            )
            result = self._segment(source, output, bounds_path, settings)
            reporter.log(
                f"{len(result['segments'])} intervention(s) conservée(s), "
                f"{result['removed_marker_duration_ms'] / 1000.0:.1f} s de marqueurs retirés, "
                f"piste nettoyée écrite ({result['cleaned_duration_ms'] / 1000.0:.1f} s).",
                level="success",
            )
            return result

        return self._tasks.submit(TASK_KIND, episode_id, job)

    @staticmethod
    def _segment(
        source: Path, output: Path, bounds_path: Path, settings: SilenceMarkerSettings,
    ) -> dict[str, Any]:
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            result = segment_voice_off(source, output, settings)
        except ValueError as exc:  # messages métier, sans chemin
            raise ApplicationError("segmentation_failed", str(exc)) from exc
        except (OSError, RuntimeError) as exc:  # lecture/décodage : message générique
            raise ApplicationError("audio_unreadable", "Le fichier audio n'a pas pu être lu.") from exc

        payload = {
            "silence_threshold_dbfs": settings.silence_threshold_dbfs,
            "minimum_marker_duration_ms": settings.minimum_marker_duration_ms,
            "cleaned_duration_ms": result.cleaned_duration_ms,
            "segments": [
                {"start_ms": segment.start_ms, "end_ms": segment.end_ms}
                for segment in result.track.segments
            ],
        }
        temporary = bounds_path.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(bounds_path)

        return {
            "threshold_dbfs": settings.silence_threshold_dbfs,
            "segments": payload["segments"],
            "marker_silences_ms": list(result.marker_silences_ms),
            "removed_marker_duration_ms": result.removed_marker_duration_ms,
            "source_duration_ms": result.source_duration_ms,
            "cleaned_duration_ms": result.cleaned_duration_ms,
        }
