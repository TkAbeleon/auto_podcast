"""Cas d'utilisation des épisodes."""

from typing import Protocol
from uuid import uuid4

from autopodcast.application.errors import ApplicationError, NotFoundError
from autopodcast.domain.episode import Episode


class EpisodeRepository(Protocol):
    def add(self, episode: Episode) -> None: ...
    def get(self, episode_id: str) -> Episode | None: ...
    def list_all(self) -> list[Episode]: ...


class EpisodeService:
    def __init__(self, repository: EpisodeRepository) -> None:
        self._repository = repository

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
