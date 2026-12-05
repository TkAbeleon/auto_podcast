"""Cas d'utilisation des épisodes."""

from dataclasses import replace
from pathlib import Path
import shutil
from typing import Protocol
from uuid import uuid4

from autopodcast.application.errors import ApplicationError, ConflictError, NotFoundError
from autopodcast.domain.episode import Episode, EpisodeStatus
from autopodcast.domain.montage import MontageSettings


class EpisodeRepository(Protocol):
    def add(self, episode: Episode) -> None: ...
    def get(self, episode_id: str) -> Episode | None: ...
    def list_all(self) -> list[Episode]: ...
    def update(self, episode: Episode) -> None: ...
    def delete(self, episode_id: str) -> None: ...


class EpisodeService:
    def __init__(self, repository: EpisodeRepository, storage_dir: Path | None = None) -> None:
        self._repository = repository
        self._storage_dir = storage_dir

    def create_episode(self, title: str, profile_id: str) -> Episode:
        try:
            episode = Episode.create(uuid4().hex, title, profile_id)
        except ValueError as exc:
            raise ApplicationError("invalid_episode", str(exc)) from exc
        self._repository.add(episode)
        return episode

    def list_episodes(self) -> list[Episode]:
        return sorted(self._repository.list_all(), key=lambda e: e.updated_at, reverse=True)

    def get_episode(self, episode_id: str) -> Episode:
        episode = self._repository.get(episode_id)
        if episode is None:
            raise NotFoundError("episode_not_found", "L'épisode demandé n'existe pas.")
        return episode

    def rename_episode(self, episode_id: str, title: str) -> Episode:
        episode = self.get_episode(episode_id)
        try:
            validated = Episode.validate_title(title)
        except ValueError as exc:
            raise ApplicationError("invalid_episode", str(exc)) from exc
        updated = replace(episode.touch(), title=validated)
        self._repository.update(updated)
        return updated

    def update_settings(self, episode_id: str, settings: MontageSettings) -> Episode:
        episode = self.get_episode(episode_id)
        updated = episode.with_settings(settings)
        self._repository.update(updated)
        return updated

    def set_status(self, episode_id: str, status: EpisodeStatus) -> Episode:
        episode = self.get_episode(episode_id)
        updated = episode.with_status(status)
        self._repository.update(updated)
        return updated

    def delete_episode(self, episode_id: str) -> None:
        self.get_episode(episode_id)
        self._repository.delete(episode_id)
        if self._storage_dir is not None:
            episode_dir = Path(self._storage_dir) / "episodes" / episode_id
            if episode_dir.is_dir():
                shutil.rmtree(episode_dir, ignore_errors=True)
