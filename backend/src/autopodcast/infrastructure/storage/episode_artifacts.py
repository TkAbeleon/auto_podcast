"""Persistance des artefacts d'épisode : analyse des médias et timeline.

Ces fichiers JSON vivent à côté des sources :
- ``analysis.json`` : métadonnées mesurées de chaque média (analyse réelle) ;
- ``timeline.json`` : plan de montage calculé et rapport de validation.

Écritures atomiques, aucune exposition de chemin dans l'API.
"""

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any

from autopodcast.domain.timeline import TimelinePlan


class EpisodeArtifactStore:
    def __init__(self, data_dir: Path) -> None:
        self._root = Path(data_dir) / "episodes"
        self._lock = Lock()

    def _episode_dir(self, episode_id: str) -> Path:
        if not episode_id or "/" in episode_id or "\\" in episode_id:
            raise ValueError("Identifiant d'épisode invalide.")
        return self._root / episode_id

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, path)

    # -- Analyse des médias -------------------------------------------------

    def save_analysis(self, episode_id: str, items: list[dict[str, Any]], analyzed_at: str) -> None:
        with self._lock:
            self._write_json(
                self._episode_dir(episode_id) / "analysis.json",
                {"episode_id": episode_id, "analyzed_at": analyzed_at, "items": items},
            )

    def load_analysis(self, episode_id: str) -> dict[str, Any] | None:
        path = self._episode_dir(episode_id) / "analysis.json"
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def delete_analysis(self, episode_id: str) -> None:
        path = self._episode_dir(episode_id) / "analysis.json"
        path.unlink(missing_ok=True)

    # -- Timeline de montage ------------------------------------------------

    def save_timeline(self, episode_id: str, plan: TimelinePlan) -> None:
        with self._lock:
            self._write_json(
                self._episode_dir(episode_id) / "timeline.json",
                plan.to_dict(),
            )

    def load_timeline(self, episode_id: str) -> TimelinePlan | None:
        path = self._episode_dir(episode_id) / "timeline.json"
        if not path.is_file():
            return None
        try:
            return TimelinePlan.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    def delete_timeline(self, episode_id: str) -> None:
        path = self._episode_dir(episode_id) / "timeline.json"
        path.unlink(missing_ok=True)
