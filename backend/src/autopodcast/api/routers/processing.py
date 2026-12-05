"""Lancement des traitements audio d'un épisode (asynchrones : retour 202 + tâche)."""

from fastapi import APIRouter, status

from autopodcast.api.dependencies import AnalysisServiceDep, ProcessingServiceDep
from autopodcast.api.routers._task_output import task_to_out
from autopodcast.api.schemas import AnalysisItemOut, AnalysisOut, SegmentationRequest, TaskOut

processing_router = APIRouter(prefix="/episodes/{episode_id}/voice-off", tags=["processing"])


@processing_router.post("/segmentation", response_model=TaskOut,
                        status_code=status.HTTP_202_ACCEPTED,
                        summary="Lancer la segmentation de la voix off (tâche asynchrone)")
def start_segmentation(
    episode_id: str, service: ProcessingServiceDep, body: SegmentationRequest | None = None
) -> TaskOut:
    threshold = body.silence_threshold_dbfs if body else None
    return task_to_out(service.start_segmentation(episode_id, threshold))


analysis_router = APIRouter(prefix="/episodes/{episode_id}/analysis", tags=["analysis"])


@analysis_router.post("", response_model=TaskOut, status_code=status.HTTP_202_ACCEPTED,
                      summary="Analyser les médias importés (tâche asynchrone)")
def start_analysis(episode_id: str, service: AnalysisServiceDep) -> TaskOut:
    return task_to_out(service.start_analysis(episode_id))


@analysis_router.get("", response_model=AnalysisOut,
                     summary="Rapport d'analyse des médias")
def get_analysis(episode_id: str, service: AnalysisServiceDep) -> AnalysisOut:
    report = service.get_analysis(episode_id) or {"episode_id": episode_id, "items": []}
    items = report.get("items", [])
    all_readable = all(item.get("error") is None for item in items) if items else None
    return AnalysisOut(
        episode_id=episode_id,
        analyzed_at=report.get("analyzed_at"),
        all_readable=all_readable,
        items=[AnalysisItemOut(**item) for item in items],
    )
