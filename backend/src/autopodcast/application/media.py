"""Cas d'utilisation d'import de médias (indépendants de FastAPI)."""

from collections.abc import Iterator
from datetime import datetime, timezone
from threading import Lock
from pathlib import Path
from typing import BinaryIO, Protocol
from uuid import uuid4

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError, ConflictError, PayloadTooLargeError
from autopodcast.domain.media import MediaItem, MediaRole
from autopodcast.infrastructure.storage.upload_policy import UploadPolicy, detect_audio_format

_CHUNK = 1024 * 1024


class MediaStore(Protocol):
    def list_media(self, episode_id: str) -> list[MediaItem]: ...
    def save_source(self, item: MediaItem, chunks: Iterator[bytes]) -> MediaItem: ...
    def source_path(self, item: MediaItem) -> Path: ...
    def work_path(self, episode_id: str, name: str) -> Path: ...


class MediaService:
    def __init__(self, episodes: EpisodeService, store: MediaStore, policy: UploadPolicy) -> None:
        self._episodes = episodes
        self._store = store
        self._policy = policy
        self._lock = Lock()

    @property
    def max_size_bytes(self) -> int:
        return self._policy.max_size_bytes

    def source_path(self, item: MediaItem) -> Path:
        return self._store.source_path(item)

    def work_path(self, episode_id: str, name: str) -> Path:
        return self._store.work_path(episode_id, name)

    def list_media(self, episode_id: str) -> list[MediaItem]:
        self._episodes.get_episode(episode_id)
        return self._store.list_media(episode_id)

    def import_voice_off(self, episode_id: str, filename: str, stream: BinaryIO) -> MediaItem:
        self._episodes.get_episode(episode_id)
        safe_name = self._policy.sanitize_filename(filename)
        declared = "." + safe_name.rsplit(".", 1)[-1].lower()

        header = stream.read(16)
        actual = detect_audio_format(header)
        if actual is None or actual != declared:
            raise ApplicationError("invalid_audio_content", "Le contenu du fichier ne correspond pas à un format audio pris en charge.")

        with self._lock:
            if any(m.role is MediaRole.VOICE_OFF for m in self._store.list_media(episode_id)):
                raise ConflictError("voice_off_already_imported", "Cet épisode possède déjà une source de voix off.")
            item = MediaItem(
                id=uuid4().hex, episode_id=episode_id, role=MediaRole.VOICE_OFF,
                original_filename=safe_name, stored_name=f"voice_off{actual}", format=actual,
                size_bytes=0, created_at=datetime.now(timezone.utc),
            )
            return self._store.save_source(item, self._limited_chunks(header, stream))

    def _limited_chunks(self, header: bytes, stream: BinaryIO) -> Iterator[bytes]:
        total = len(header)
        self._policy.check_size(total)
        yield header
        while chunk := stream.read(_CHUNK):
            total += len(chunk)
            if total > self._policy.max_size_bytes:
                raise PayloadTooLargeError("file_too_large", "Le fichier dépasse la taille maximale autorisée.")
            yield chunk
