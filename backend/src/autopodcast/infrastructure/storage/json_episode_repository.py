"""Dépôt d'épisodes dans un fichier JSON local (choix provisoire, voir docs).

Écriture atomique (fichier temporaire + remplacement). Ne contient que des
métadonnées : les fichiers audio ne sont jamais stockés ici. Le dépôt est
derrière le protocole ``EpisodeRepository`` et remplaçable sans toucher aux
routes ni au domaine. Tolérant aux anciens fichiers sans réglages de montage.
"""

from datetime import datetime
import json
import os
from pathlib import Path
from threading import Lock

from autopodcast.domain.episode import Episode, EpisodeStatus
from autopodcast.domain.montage import MontageSettings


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

    def update(self, episode: Episode) -> None:
        with self._lock:
            items = self._read()
            updated = self._to_dict(episode)
            items = [updated if d["id"] == episode.id else d for d in items]
            self._write(items)

    def delete(self, episode_id: str) -> None:
        with self._lock:
            items = self._read()
            items = [d for d in items if d["id"] != episode_id]
            self._write(items)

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
            "montage_settings": e.montage_settings.to_dict(),
        }

    @staticmethod
    def _from_dict(d: dict) -> Episode:
        settings = MontageSettings.from_dict(d.get("montage_settings") or {})
        return Episode(
            d["id"], d["title"], d["profile_id"], EpisodeStatus(d["status"]),
            datetime.fromisoformat(d["created_at"]), datetime.fromisoformat(d["updated_at"]),
            settings,
        )
