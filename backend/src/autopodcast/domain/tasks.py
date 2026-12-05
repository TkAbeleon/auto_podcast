"""Modèle des tâches longues (identifiant, état, progression, résultat, erreur)."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class TaskError:
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    kind: str
    episode_id: str
    status: TaskStatus
    progress: float
    result: dict[str, Any] | None
    error: TaskError | None
    created_at: datetime
    updated_at: datetime
    message: str | None = None

    @property
    def is_active(self) -> bool:
        return self.status in (TaskStatus.QUEUED, TaskStatus.RUNNING)
