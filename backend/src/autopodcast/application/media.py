"""Cas d'utilisation d'import et de gestion des médias (indépendants de FastAPI).

Règles respectées :
- la voix off est unique par épisode (règle commune) ; un second import
  renvoie un conflit, la suppression explicite reste possible ;
- les génériques et le fond dédié sont uniques pour le profil 01 ;
- les chants sont multiples et ordonnés (ordre éditorial conservé) ;
- le contenu réel des fichiers est vérifié par signature (jamais le MIME) ;
- toute modification des médias invalide l'analyse et la timeline
  précédentes, et ramène l'épisode à l'état brouillon.
"""

from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from threading import Lock
from pathlib import Path
from typing import BinaryIO, Protocol
from uuid import uuid4

from autopodcast.application.episodes import EpisodeService
from autopodcast.application.errors import ApplicationError, ConflictError, NotFoundError, PayloadTooLargeError
from autopodcast.domain.episode import EpisodeStatus
from autopodcast.domain.media import MediaItem, MediaRole
from autopodcast.infrastructure.storage.episode_artifacts import EpisodeArtifactStore
from autopodcast.infrastructure.storage.upload_policy import (
    UploadPolicy,
    detect_audio_format,
    format_size_limit,
)

_CHUNK = 1024 * 1024

_ROLE_STEM = {
    MediaRole.VOICE_OFF: "voice_off",
    MediaRole.OPENING_JINGLE: "opening_jingle",
    MediaRole.ENDING_JINGLE: "ending_jingle",
    MediaRole.DEDICATED_BED: "dedicated_bed",
}


class MediaStore(Protocol):
    def list_media(self, episode_id: str) -> list[MediaItem]: ...
    def save_source(self, item: MediaItem, chunks: Iterator[bytes]) -> MediaItem: ...
    def delete_media(self, episode_id: str, media_id: str) -> MediaItem | None: ...
    def update_media(self, episode_id: str, media_id: str, changes: dict) -> MediaItem | None: ...
    def source_path(self, item: MediaItem) -> Path: ...
    def work_path(self, episode_id: str, name: str) -> Path: ...
    def output_path(self, episode_id: str, name: str) -> Path: ...


class MediaService:
    def __init__(
        self,
        episodes: EpisodeService,
        store: MediaStore,
        policy: UploadPolicy,
        artifacts: EpisodeArtifactStore,
        active_task_check: Callable[[str], bool] | None = None,
    ) -> None:
        self._episodes = episodes
        self._store = store
        self._policy = policy
        self._artifacts = artifacts
        self._active_task_check = active_task_check or (lambda episode_id: False)
        self._lock = Lock()

    @property
    def max_size_bytes(self) -> int:
        return self._policy.max_size_bytes

    @property
    def artifacts(self) -> EpisodeArtifactStore:
        return self._artifacts

    def episode_dir(self, episode_id: str) -> Path:
        """Dossier racine de l'épisode (sources, travail, sorties)."""
        return Path(self._store.work_path(episode_id, "placeholder")).parent.parent

    def source_path(self, item: MediaItem) -> Path:
        return self._store.source_path(item)

    def work_path(self, episode_id: str, name: str) -> Path:
        return self._store.work_path(episode_id, name)

    def output_path(self, episode_id: str, name: str) -> Path:
        return self._store.output_path(episode_id, name)

    def list_media(self, episode_id: str) -> list[MediaItem]:
        self._episodes.get_episode(episode_id)
        return self._store.list_media(episode_id)

    def get_media(self, episode_id: str, media_id: str) -> MediaItem:
        self._episodes.get_episode(episode_id)
        item = next((m for m in self._store.list_media(episode_id) if m.id == media_id), None)
        if item is None:
            raise NotFoundError("media_not_found", "Le média demandé n'existe pas.")
        return item

    def find_by_role(self, episode_id: str, role: MediaRole) -> MediaItem | None:
        items = self._store.list_media(episode_id)
        return next((m for m in items if m.role is role), None)

    def songs_in_order(self, episode_id: str) -> list[MediaItem]:
        items = [m for m in self._store.list_media(episode_id) if m.role is MediaRole.SONG]
        return sorted(items, key=lambda m: (
            m.order_index if m.order_index is not None else 10_000, m.created_at, m.id,
        ))

    def import_media(
        self, episode_id: str, role: MediaRole, filename: str, stream: BinaryIO,
        order: int | None = None,
    ) -> MediaItem:
        self._episodes.get_episode(episode_id)
        safe_name = self._policy.sanitize_filename(filename)
        declared = "." + safe_name.rsplit(".", 1)[-1].lower()

        header = stream.read(16)
        actual = detect_audio_format(header)
        if actual is None or actual != declared:
            raise ApplicationError(
                "invalid_audio_content",
                "Le contenu du fichier ne correspond pas à un format audio pris en charge.",
            )

        with self._lock:
            if role.is_unique_per_episode:
                if any(m.role is role for m in self._store.list_media(episode_id)):
                    if role is MediaRole.VOICE_OFF:
                        # Code conservé : contrat initial de l'import de voix off.
                        raise ConflictError(
                            "voice_off_already_imported",
                            "Cet épisode possède déjà une source de voix off ; "
                            "supprimez-la avant d'en importer une autre.",
                        )
                    label = role.value.replace("_", " ")
                    raise ConflictError(
                        "media_already_imported",
                        f"Cet épisode possède déjà un média de type « {label} » ; "
                        "supprimez-le avant d'en importer un autre.",
                    )
            stored_name = self._stored_name(episode_id, role, actual)
            order_index = self._next_song_order(episode_id) if role.is_ordered else None
            if role.is_ordered and order is not None:
                order_index = max(1, int(order))
            item = MediaItem(
                id=uuid4().hex, episode_id=episode_id, role=role,
                original_filename=safe_name, stored_name=stored_name, format=actual,
                size_bytes=0, created_at=datetime.now(timezone.utc), order_index=order_index,
            )
            saved = self._store.save_source(item, self._limited_chunks(header, stream))
        self._invalidate(episode_id)
        return saved

    def import_voice_off(self, episode_id: str, filename: str, stream: BinaryIO) -> MediaItem:
        return self.import_media(episode_id, MediaRole.VOICE_OFF, filename, stream)

    def delete_media(self, episode_id: str, media_id: str) -> MediaItem:
        if self._active_task_check(episode_id):
            raise ConflictError(
                "task_already_running",
                "Un traitement est en cours pour cet épisode : attendez sa fin avant de "
                "modifier les médias.",
            )
        self.get_media(episode_id, media_id)
        with self._lock:
            deleted = self._store.delete_media(episode_id, media_id)
        if deleted is None:  # pragma: no cover - course critique
            raise NotFoundError("media_not_found", "Le média demandé n'existe pas.")
        self._cleanup_work_files(episode_id, deleted)
        self._invalidate(episode_id)
        return deleted

    def set_song_order(self, episode_id: str, media_id: str, order: int) -> MediaItem:
        item = self.get_media(episode_id, media_id)
        if not item.role.is_ordered:
            raise ApplicationError("invalid_media_operation", "Seuls les chants peuvent être réordonnés.")
        if order < 1:
            raise ApplicationError("invalid_media_operation", "L'ordre doit être un entier positif.")
        # Sémantique d'insertion : le chant est placé à la position demandée et
        # les suivants sont renumérotés (ordre éditorial toujours complet 1..n).
        songs = self.songs_in_order(episode_id)
        songs = [song for song in songs if song.id != media_id]
        position = min(max(order - 1, 0), len(songs))
        songs.insert(position, item)
        updated = item
        for index, song in enumerate(songs, start=1):
            if song.order_index != index:
                result = self._store.update_media(episode_id, song.id, {"order_index": index})
                if song.id == media_id and result is not None:
                    updated = result
        self._invalidate(episode_id)
        return updated

    def _stored_name(self, episode_id: str, role: MediaRole, extension: str) -> str:
        if role in _ROLE_STEM:
            return f"{_ROLE_STEM[role]}{extension}"
        # Chants : nom unique par média, l'ordre étant porté par order_index.
        return f"song_{uuid4().hex[:12]}{extension}"

    def _next_song_order(self, episode_id: str) -> int:
        existing = [m.order_index for m in self._store.list_media(episode_id)
                    if m.role is MediaRole.SONG and m.order_index is not None]
        return max(existing, default=0) + 1

    def _limited_chunks(self, header: bytes, stream: BinaryIO) -> Iterator[bytes]:
        total = len(header)
        self._policy.check_size(total)
        yield header
        while chunk := stream.read(_CHUNK):
            total += len(chunk)
            if total > self._policy.max_size_bytes:
                raise PayloadTooLargeError(
                    "file_too_large",
                    "Le fichier dépasse la taille maximale autorisée "
                    f"({format_size_limit(self._policy.max_size_bytes)} par média).",
                )
            yield chunk

    def _cleanup_work_files(self, episode_id: str, deleted: MediaItem) -> None:
        """Supprime les fichiers de travail liés au média supprimé."""
        work_dir = Path(self._store.work_path(episode_id, "dummy")).parent
        candidates: list[Path] = []
        if deleted.role is MediaRole.VOICE_OFF:
            candidates.append(work_dir / "voice_off_clean.wav")
            candidates.append(work_dir / "audio" / "voice_clean.wav")
            candidates.append(work_dir / "audio" / "voice_clean.json")
        candidates.append(work_dir / "audio" / f"{deleted.id}.wav")
        candidates.append(work_dir / "audio" / f"{deleted.id}.json")
        for candidate in candidates:
            candidate.unlink(missing_ok=True)

    def _invalidate(self, episode_id: str) -> None:
        """Toute modification des médias invalide analyse et timeline."""
        self._artifacts.delete_analysis(episode_id)
        self._artifacts.delete_timeline(episode_id)
        episode = self._episodes.get_episode(episode_id)
        if episode.status is not EpisodeStatus.DRAFT:
            self._episodes.set_status(episode_id, EpisodeStatus.DRAFT)
