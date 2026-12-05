"""Route d'état du service."""

from fastapi import APIRouter

from autopodcast.api.schemas import HealthStatus
from autopodcast.application.health import get_health_status

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthStatus, summary="État du backend")
def get_health() -> HealthStatus:
    return HealthStatus(**get_health_status())
