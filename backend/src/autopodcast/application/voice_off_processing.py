"""Segmentation de la voix off d'un épisode, exécutée comme tâche longue."""

from pathlib import Path
from typing import Any

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError, ConflictError
from autopodcast.application.media import MediaService
from autopodcast.application.segment_voice_off import segment_voice_off
from autopodcast.application.tasks import TaskManager
from autopodcast.domain.media import MediaRole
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
        self._episodes.get_episode(episode_id)
        threshold = self._default_threshold if threshold_dbfs is None else threshold_dbfs
        try:
            settings = SilenceMarkerSettings(silence_threshold_dbfs=threshold)
        except ValueError as exc:
            raise ApplicationError("invalid_threshold", str(exc)) from exc

        voice = next((m for m in self._media.list_media(episode_id) if m.role is MediaRole.VOICE_OFF), None)
        if voice is None:
            raise ConflictError("voice_off_missing", "Importez d'abord la source de voix off de cet épisode.")
        source = self._media.source_path(voice)
        output = self._media.work_path(episode_id, "voice_off_clean.wav")

        def job() -> dict[str, Any]:
            return self._segment(source, output, settings)

        return self._tasks.submit(TASK_KIND, episode_id, job)

    @staticmethod
    def _segment(source: Path, output: Path, settings: SilenceMarkerSettings) -> dict[str, Any]:
        output.parent.mkdir(parents=True, exist_ok=True)
        try:
            result = segment_voice_off(source, output, settings)
        except ValueError as exc:  # messages métier, sans chemin
            raise ApplicationError("segmentation_failed", str(exc)) from exc
        except (OSError, RuntimeError) as exc:  # lecture/décodage : message générique
            raise ApplicationError("audio_unreadable", "Le fichier audio n'a pas pu être lu.") from exc
        return {
            "threshold_dbfs": settings.silence_threshold_dbfs,
            "segments": [{"start_ms": s.start_ms, "end_ms": s.end_ms} for s in result.track.segments],
            "marker_silences_ms": list(result.marker_silences_ms),
            "removed_marker_duration_ms": result.removed_marker_duration_ms,
            "source_duration_ms": result.source_duration_ms,
            "cleaned_duration_ms": result.cleaned_duration_ms,
        }
