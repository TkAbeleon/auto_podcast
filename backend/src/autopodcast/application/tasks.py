"""Gestionnaire de tâches en mémoire (un travailleur, sans queue externe).

Limites assumées : l'état est perdu au redémarrage et il n'y a pas d'annulation.
Le contrat (Task) permet de le remplacer plus tard par un système durable.

Les tâches longues peuvent rapporter leur progression au fil du traitement
via un callback : le rendu du mixage signale chaque bloc traité, la
segmentation reste grossière (le segmenteur DSP n'émet pas d'étape intermédiaire).

Deux niveaux de traçabilité sont tenus pour chaque tâche :
- les **logs applicatifs** (module ``autopodcast.application.tasks``) :
  changement d'étape ou tranche de progression de 10 %, cycle de vie complet ;
- le **journal de la tâche** (``Task.logs``, exposé par l'API) : entrées
  horodatées avec niveau, alimentées par les messages de progression
  (sans dupliquer deux messages consécutifs identiques — le mixage signale
  chaque bloc) et par les services via ``reporter.log``.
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
from autopodcast.domain.tasks import Task, TaskLogEntry, TaskError, TaskStatus

logger = logging.getLogger(__name__)

TaskJob = Callable[["ProgressReporter"], dict[str, Any]]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProgressReporter:
    """Fusionne les signalements concurrents, borne la progression, tient le
    journal de la tâche et trace les étapes dans les logs applicatifs."""

    def __init__(self, task_id: str, manager: "TaskManager") -> None:
        self._task_id = task_id
        self._manager = manager
        self._last = 0.0
        self._last_stage = ""
        self._last_logged_bucket = -1
        self._last_message: str | None = None

    def __call__(self, progress: float, message: str = "") -> None:
        progress = max(0.0, min(1.0, float(progress)))
        if progress < self._last:
            progress = self._last
        self._last = progress
        if message and message != self._last_message:
            self._append_journal(message, "info")
            self._last_message = message
        self._manager._update(self._task_id, progress=progress, message=message or None)
        # Logs applicatifs : changement d'étape ou tranche de 10 % franchie.
        # Les mises à jour très rapprochées restent visibles dans l'état de
        # tâche mais ne saturent pas le journal applicatif.
        bucket = int(progress * 10)
        stage_changed = bool(message) and message != self._last_stage
        if stage_changed or bucket > self._last_logged_bucket:
            logger.info(
                "Tâche %s — %s (%.0f%%)",
                self._task_id, message or "Traitement en cours", progress * 100.0,
            )
            self._last_stage = message
            self._last_logged_bucket = max(self._last_logged_bucket, bucket)

    def log(self, message: str, level: str = "info") -> None:
        """Ajoute une entrée horodatée au journal de la tâche."""
        self._append_journal(message, level)

    def _append_journal(self, message: str, level: str) -> None:
        entry = TaskLogEntry(timestamp=_now_iso(), level=level, message=message)
        append = getattr(self._manager, "_append_log", None)
        if callable(append):
            append(self._task_id, entry)


# Ancien nom du rapporteur, conservé pour compatibilité : la classe tient
# désormais aussi le journal de la tâche.
TaskReporter = ProgressReporter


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
            task = Task(uuid4().hex, kind, episode_id, TaskStatus.QUEUED, 0.0, None, None, now, now,
                        logs=(TaskLogEntry(_now_iso(), "info", "Tâche en file d'attente"),))
            self._tasks[task.id] = task
        logger.info(
            "Tâche mise en file : type=%s épisode=%s tâche=%s",
            kind, episode_id, task.id,
        )
        reporter = ProgressReporter(task.id, self)
        self._executor.submit(self._run, task.id, job, reporter)
        return task

    def get(self, task_id: str) -> Task:
        with self._lock:
            task = self._tasks.get(task_id)
        if task is None:
            raise NotFoundError("task_not_found", "La tâche demandée n'existe pas.")
        return task

    def list_for_episode(self, episode_id: str) -> list[Task]:
        """Tâches d'un épisode, les plus récentes d'abord."""
        with self._lock:
            tasks = [t for t in self._tasks.values() if t.episode_id == episode_id]
        return sorted(tasks, key=lambda t: (t.created_at, t.id), reverse=True)

    def has_active_for_episode(self, episode_id: str) -> bool:
        with self._lock:
            return any(t.is_active and t.episode_id == episode_id for t in self._tasks.values())

    def _update(self, task_id: str, **changes: Any) -> None:
        with self._lock:
            self._tasks[task_id] = replace(self._tasks[task_id], updated_at=datetime.now(timezone.utc), **changes)

    def _append_log(self, task_id: str, entry: TaskLogEntry) -> None:
        with self._lock:
            task = self._tasks[task_id]
            self._tasks[task_id] = replace(task, logs=task.logs + (entry,))

    def _run(self, task_id: str, job: TaskJob, reporter: ProgressReporter) -> None:
        self._update(task_id, status=TaskStatus.RUNNING)
        task = self.get(task_id)
        reporter.log("Traitement démarré")
        logger.info(
            "Démarrage de tâche : type=%s épisode=%s tâche=%s",
            task.kind, task.episode_id, task_id,
        )
        try:
            result = job(reporter)
        except ApplicationError as exc:
            reporter.log(f"Échec : {exc.message}", level="error")
            logger.error(
                "Tâche échouée : épisode=%s tâche=%s code=%s message=%s",
                task.episode_id, task_id, exc.code, exc.message,
            )
            self._update(task_id, status=TaskStatus.FAILED, error=TaskError(exc.code, exc.message))
        except Exception:
            logger.exception("Échec inattendu de la tâche %s", task_id)
            reporter.log("Échec : erreur inattendue pendant le traitement.", level="error")
            self._update(task_id, status=TaskStatus.FAILED,
                         error=TaskError("task_failed", "Le traitement a échoué."))
        else:
            reporter.log("Traitement terminé", level="success")
            result_status = result.get("status", "succès") if isinstance(result, dict) else "succès"
            logger.info(
                "Tâche terminée : épisode=%s tâche=%s résultat=%s",
                task.episode_id, task_id, result_status,
            )
            self._update(task_id, status=TaskStatus.SUCCEEDED, progress=1.0, message=None, result=result)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
