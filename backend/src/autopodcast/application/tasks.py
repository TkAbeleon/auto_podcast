"""Gestionnaire de tâches en mémoire (un travailleur, sans queue externe).

Limites assumées : l'état est perdu au redémarrage et il n'y a pas d'annulation.
Le contrat (Task) permet de le remplacer plus tard par un système durable.
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timezone
import logging
from threading import Lock
from typing import Any
from uuid import uuid4

from autopodcast.application.errors import ApplicationError, ConflictError, NotFoundError
from autopodcast.domain.tasks import Task, TaskError, TaskStatus

logger = logging.getLogger(__name__)

TaskJob = Callable[[], dict[str, Any]]


class TaskManager:
    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._lock = Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="autopodcast-task")

    def submit(self, kind: str, episode_id: str, job: TaskJob) -> Task:
        now = datetime.now(timezone.utc)
        with self._lock:
            if any(t.is_active and t.kind == kind and t.episode_id == episode_id for t in self._tasks.values()):
                raise ConflictError("task_already_running", "Ce traitement est déjà en cours pour cet épisode.")
            task = Task(uuid4().hex, kind, episode_id, TaskStatus.QUEUED, 0.0, None, None, now, now)
            self._tasks[task.id] = task
        self._executor.submit(self._run, task.id, job)
        return task

    def get(self, task_id: str) -> Task:
        with self._lock:
            task = self._tasks.get(task_id)
        if task is None:
            raise NotFoundError("task_not_found", "La tâche demandée n'existe pas.")
        return task

    def _update(self, task_id: str, **changes: Any) -> None:
        with self._lock:
            self._tasks[task_id] = replace(self._tasks[task_id], updated_at=datetime.now(timezone.utc), **changes)

    def _run(self, task_id: str, job: TaskJob) -> None:
        self._update(task_id, status=TaskStatus.RUNNING)
        try:
            result = job()
        except ApplicationError as exc:
            self._update(task_id, status=TaskStatus.FAILED, error=TaskError(exc.code, exc.message))
        except Exception:
            logger.exception("Échec inattendu de la tâche %s", task_id)
            self._update(task_id, status=TaskStatus.FAILED,
                         error=TaskError("task_failed", "Le traitement a échoué."))
        else:
            self._update(task_id, status=TaskStatus.SUCCEEDED, progress=1.0, result=result)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
