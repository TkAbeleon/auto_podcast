"""Lancement des traitements audio d'un épisode (asynchrones : retour 202 + tâche)."""

from fastapi import APIRouter, status

from autopodcast.api.dependencies import ProcessingServiceDep
from autopodcast.api.routers._task_output import task_to_out
from autopodcast.api.schemas import SegmentationRequest, TaskOut

router = APIRouter(prefix="/episodes/{episode_id}/voice-off", tags=["processing"])


@router.post("/segmentation", response_model=TaskOut, status_code=status.HTTP_202_ACCEPTED,
             summary="Lancer la segmentation de la voix off (tâche asynchrone)")
def start_segmentation(
    episode_id: str, service: ProcessingServiceDep, body: SegmentationRequest | None = None
) -> TaskOut:
    threshold = body.silence_threshold_dbfs if body else None
    return task_to_out(service.start_segmentation(episode_id, threshold))
