"""Consultation de la timeline de montage calculée par le planificateur."""

from fastapi import APIRouter

from autopodcast.api.dependencies import EpisodeServiceDep, MediaServiceDep
from autopodcast.api.schemas import TimelineOut
from autopodcast.application.errors import NotFoundError

router = APIRouter(prefix="/episodes/{episode_id}/timeline", tags=["timeline"])


@router.get("", response_model=TimelineOut, summary="Timeline calculée et rapport de validation")
def get_timeline(episode_id: str, episodes: EpisodeServiceDep, media: MediaServiceDep) -> TimelineOut:
    episodes.get_episode(episode_id)
    plan = media.artifacts.load_timeline(episode_id)
    if plan is None:
        raise NotFoundError(
            "timeline_not_found",
            "Aucune timeline calculée pour cet épisode : lancez la génération du montage.",
        )
    return TimelineOut(
        profile_id=plan.profile_id,
        segments=[_segment_out(segment.to_dict()) for segment in plan.segments],
        checks=[
            {
                "check_id": check.check_id, "label": check.label,
                "state": check.state.value, "detail": check.detail,
            }
            for check in plan.checks
        ],
        removed_markers_ms=[list(marker) for marker in plan.removed_markers_ms],
        total_duration_ms=plan.total_duration_ms,
        has_blocking_conflicts=plan.has_blocking_conflicts,
    )


def _segment_out(data: dict) -> dict:
    data["duck_intervals_ms"] = [list(interval) for interval in data.get("duck_intervals_ms", [])]
    return data
