"""Analyse réelle des médias d'un épisode (tâche longue).

Pour chaque média importé : ouverture avec SoundFile (vrai décodage d'un
échantillon de contrôle), mesure de la durée, de la fréquence, du nombre de
canaux, de la crête et du RMS par blocs. Aucune estimation inventée : un
fichier illisible est signalé comme tel dans le rapport.
"""

from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError
from autopodcast.application.media import MediaService
from autopodcast.application.tasks import TaskManager
from autopodcast.domain.episode import EpisodeStatus
from autopodcast.domain.media import MediaRole
from autopodcast.infrastructure.audio.audio_analysis import AudioProbe, probe_audio

TASK_KIND = "media_analysis"

ProgressCallback = Callable[[float, str], None]


class MediaAnalysisService:
    def __init__(
        self, episodes: EpisodeService, media: MediaService, tasks: TaskManager,
    ) -> None:
        self._episodes = episodes
        self._media = media
        self._tasks = tasks

    def start_analysis(self, episode_id: str) -> Any:
        self._episodes.get_episode(episode_id)
        items = self._media.list_media(episode_id)
        if not items:
            raise ApplicationError(
                "no_media", "Importez au moins un média avant de lancer l'analyse."
            )

        def job(reporter: ProgressCallback) -> dict[str, Any]:
            report = self._analyze_all(items, reporter)
            self._media.artifacts.save_analysis(episode_id, report, _now_iso())
            all_ok = all(item.get("error") is None for item in report)
            self._episodes.set_status(
                episode_id, EpisodeStatus.READY_TO_CHECK if all_ok else EpisodeStatus.FAILED
            )
            return {
                "items": report,
                "all_readable": all_ok,
                "readable_count": sum(1 for item in report if item.get("error") is None),
                "media_count": len(report),
            }

        return self._tasks.submit(TASK_KIND, episode_id, job)

    def get_analysis(self, episode_id: str) -> dict[str, Any] | None:
        self._episodes.get_episode(episode_id)
        return self._media.artifacts.load_analysis(episode_id)

    def _analyze_all(self, items: list, reporter: ProgressCallback) -> list[dict[str, Any]]:
        report: list[dict[str, Any]] = []
        total = len(items)
        for index, item in enumerate(items):
            reporter(index / total, f"Analyse de {item.original_filename}")
            entry: dict[str, Any] = {
                "media_id": item.id,
                "role": item.role.value,
                "original_filename": item.original_filename,
                "format": item.format.lstrip("."),
                "size_bytes": item.size_bytes,
                "order_index": item.order_index,
            }
            try:
                probe: AudioProbe = probe_audio(self._media.source_path(item))
                entry.update({
                    "sample_rate": probe.sample_rate,
                    "channels": probe.channels,
                    "duration_ms": probe.duration_ms,
                    "peak_dbfs": _safe_round(probe.peak_dbfs),
                    "rms_dbfs": _safe_round(probe.rms_dbfs),
                    "audio_format": probe.format,
                    "error": None,
                })
                reporter.log(
                    f"« {item.original_filename} » lu : {probe.duration_ms / 1000.0:.1f} s, "
                    f"{probe.sample_rate} Hz, {probe.channels} canal(aux), "
                    f"crête {_safe_round(probe.peak_dbfs)} dBFS."
                )
            except (OSError, ValueError, RuntimeError) as exc:
                entry.update({"error": "audio_unreadable",
                              "message": "Le fichier audio n'a pas pu être lu ou décodé."})
                reporter.log(
                    f"« {item.original_filename} » illisible : le fichier n'a pas pu être décodé.",
                    level="error",
                )
                _log_unreadable(item, exc)
            report.append(entry)
        reporter(1.0, "Analyse terminée")
        return report


def _log_unreadable(item, exc: Exception) -> None:
    import logging

    logging.getLogger(__name__).warning(
        "Analyse : média illisible (role=%s, taille=%d octets) : %s",
        item.role.value, item.size_bytes, type(exc).__name__,
    )


def _safe_round(value: float) -> float | None:
    if value == float("-inf"):
        return None
    return round(value, 2)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
