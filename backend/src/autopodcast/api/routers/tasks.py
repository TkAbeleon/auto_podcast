"""Suivi des tâches longues."""

from fastapi import APIRouter

from autopodcast.api.dependencies import EpisodeServiceDep, TaskManagerDep
from autopodcast.api.routers._task_output import task_to_out
from autopodcast.api.schemas import TaskOut

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}", response_model=TaskOut, summary="État d'une tâche")
def get_task(task_id: str, manager: TaskManagerDep) -> TaskOut:
    return task_to_out(manager.get(task_id))


episode_router = APIRouter(prefix="/episodes/{episode_id}/tasks", tags=["tasks"])


@episode_router.get("", response_model=list[TaskOut], summary="Tâches d'un épisode")
def list_episode_tasks(episode_id: str, manager: TaskManagerDep,
                       episodes: EpisodeServiceDep) -> list[TaskOut]:
    episodes.get_episode(episode_id)
    return [task_to_out(task) for task in manager.list_for_episode(episode_id)]
