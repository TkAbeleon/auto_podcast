"""Conversion Task -> TaskOut partagée par les routeurs."""

from autopodcast.api.schemas import ErrorBody, TaskLogOut, TaskOut
from autopodcast.domain.tasks import Task


def task_to_out(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id, kind=task.kind, episode_id=task.episode_id, status=task.status.value,
        progress=task.progress, message=task.message, result=task.result,
        error=ErrorBody(code=task.error.code, message=task.error.message) if task.error else None,
        created_at=task.created_at, updated_at=task.updated_at,
        logs=[TaskLogOut(timestamp=e.timestamp, level=e.level, message=e.message) for e in task.logs],
    )
