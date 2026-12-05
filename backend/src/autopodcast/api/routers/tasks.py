"""Suivi des tâches longues."""

from fastapi import APIRouter

from autopodcast.api.dependencies import TaskManagerDep
from autopodcast.api.routers._task_output import task_to_out
from autopodcast.api.schemas import TaskOut

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}", response_model=TaskOut, summary="État d'une tâche")
def get_task(task_id: str, manager: TaskManagerDep) -> TaskOut:
    return task_to_out(manager.get(task_id))
