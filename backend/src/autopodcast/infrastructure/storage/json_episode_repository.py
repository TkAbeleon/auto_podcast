"""Dépôt d'épisodes dans un fichier JSON local (choix provisoire, voir docs).

Écriture atomique (fichier temporaire + remplacement). Ne contient que des
métadonnées : les fichiers audio ne sont jamais stockés ici.
"""

from datetime import datetime
import json
import os
from pathlib import Path
from threading import Lock

from autopodcast.domain.episode import Episode, EpisodeStatus


class JsonEpisodeRepository:
    def __init__(self, directory: Path) -> None:
        self._path = Path(directory) / "episodes.json"
        self._lock = Lock()

    def add(self, episode: Episode) -> None:
        with self._lock:
            items = self._read()
            items.append(self._to_dict(episode))
            self._write(items)

    def get(self, episode_id: str) -> Episode | None:
        with self._lock:
            return next((self._from_dict(d) for d in self._read() if d["id"] == episode_id), None)

    def list_all(self) -> list[Episode]:
        with self._lock:
            return [self._from_dict(d) for d in self._read()]

    def _read(self) -> list[dict]:
        if not self._path.exists():
            return []
        with self._path.open(encoding="utf-8") as handle:
            return json.load(handle)

    def _write(self, items: list[dict]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(".json.tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            json.dump(items, handle, ensure_ascii=False, indent=2)
        os.replace(temporary, self._path)

    @staticmethod
    def _to_dict(e: Episode) -> dict:
        return {
            "id": e.id, "title": e.title, "profile_id": e.profile_id, "status": e.status.value,
            "created_at": e.created_at.isoformat(), "updated_at": e.updated_at.isoformat(),
        }

    @staticmethod
    def _from_dict(d: dict) -> Episode:
        return Episode(
            d["id"], d["title"], d["profile_id"], EpisodeStatus(d["status"]),
            datetime.fromisoformat(d["created_at"]), datetime.fromisoformat(d["updated_at"]),
        )
