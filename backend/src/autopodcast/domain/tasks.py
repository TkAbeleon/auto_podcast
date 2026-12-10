"""Modèle des tâches longues (identifiant, état, progression, journal, résultat, erreur).

Chaque tâche conserve un journal horodaté des étapes réellement exécutées :
c'est ce journal que l'interface affiche pour expliquer ce que fait le
moteur (segmentation, préparation des sources, timeline, mixage…).
"""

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
class TaskLogEntry:
    timestamp: str
    level: str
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
    logs: tuple[TaskLogEntry, ...] = ()

    @property
    def is_active(self) -> bool:
        return self.status in (TaskStatus.QUEUED, TaskStatus.RUNNING)
