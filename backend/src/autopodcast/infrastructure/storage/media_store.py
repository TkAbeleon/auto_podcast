"""Stockage local des sources importées.

Disposition : <data>/episodes/<episode_id>/source/<fichier> + media.json.
Les sources ne sont jamais réécrites ni écrasées : les traitements écrivent ailleurs.
"""

from dataclasses import replace
from datetime import datetime
import json
import os
from pathlib import Path
import re
from threading import Lock
from collections.abc import Iterator

from autopodcast.domain.media import MediaItem, MediaRole

_EPISODE_ID = re.compile(r"^[0-9a-f]{32}$")


class FileMediaStore:
    def __init__(self, data_dir: Path) -> None:
        self._root = Path(data_dir) / "episodes"
        self._lock = Lock()

    def _episode_dir(self, episode_id: str) -> Path:
        if not _EPISODE_ID.fullmatch(episode_id):
            raise ValueError("Identifiant d'épisode invalide.")
        return self._root / episode_id

    def source_path(self, item: MediaItem) -> Path:
        return self._episode_dir(item.episode_id) / "source" / item.stored_name

    def work_path(self, episode_id: str, name: str) -> Path:
        """Fichier de travail, distinct de la source (jamais écrasée)."""
        return self._episode_dir(episode_id) / "work" / name

    def list_media(self, episode_id: str) -> list[MediaItem]:
        meta = self._episode_dir(episode_id) / "media.json"
        with self._lock:
            if not meta.exists():
                return []
            return [self._from_dict(d) for d in json.loads(meta.read_text(encoding="utf-8"))]

    def save_source(self, item: MediaItem, chunks: Iterator[bytes]) -> MediaItem:
        directory = self._episode_dir(item.episode_id)
        source_dir = directory / "source"
        source_dir.mkdir(parents=True, exist_ok=True)
        target = source_dir / item.stored_name
        temporary = source_dir / f".{item.id}.part"
        size = 0
        try:
            with temporary.open("xb") as handle:
                for chunk in chunks:
                    handle.write(chunk)
                    size += len(chunk)
            if target.exists():
                raise FileExistsError("La source existe déjà et ne sera pas écrasée.")
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)

        saved = replace(item, size_bytes=size)
        with self._lock:
            items = self.list_media_unlocked(directory) + [saved]
            tmp_meta = directory / "media.json.tmp"
            tmp_meta.write_text(json.dumps([self._to_dict(i) for i in items], ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp_meta, directory / "media.json")
        return saved

    def list_media_unlocked(self, directory: Path) -> list[MediaItem]:
        meta = directory / "media.json"
        if not meta.exists():
            return []
        return [self._from_dict(d) for d in json.loads(meta.read_text(encoding="utf-8"))]

    @staticmethod
    def _to_dict(m: MediaItem) -> dict:
        return {"id": m.id, "episode_id": m.episode_id, "role": m.role.value,
                "original_filename": m.original_filename, "stored_name": m.stored_name,
                "format": m.format, "size_bytes": m.size_bytes, "created_at": m.created_at.isoformat()}

    @staticmethod
    def _from_dict(d: dict) -> MediaItem:
        return MediaItem(d["id"], d["episode_id"], MediaRole(d["role"]), d["original_filename"],
                         d["stored_name"], d["format"], d["size_bytes"], datetime.fromisoformat(d["created_at"]))
