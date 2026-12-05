"""Import et consultation des médias d'un épisode."""

from fastapi import APIRouter, File, Request, UploadFile, status

from autopodcast.api.dependencies import MediaServiceDep
from autopodcast.api.schemas import MediaOut
from autopodcast.application.errors import PayloadTooLargeError
from autopodcast.domain.media import MediaItem

router = APIRouter(prefix="/episodes/{episode_id}/media", tags=["media"])

_MULTIPART_OVERHEAD = 64 * 1024


def _to_out(m: MediaItem) -> MediaOut:
    return MediaOut(id=m.id, episode_id=m.episode_id, role=m.role.value,
                    original_filename=m.original_filename, format=m.format.lstrip("."),
                    size_bytes=m.size_bytes, created_at=m.created_at)


@router.get("", response_model=list[MediaOut], summary="Lister les médias importés")
def list_media(episode_id: str, service: MediaServiceDep) -> list[MediaOut]:
    return [_to_out(m) for m in service.list_media(episode_id)]


@router.post("/voice-off", response_model=MediaOut, status_code=status.HTTP_201_CREATED,
             summary="Importer la source unique de voix off")
def import_voice_off(
    episode_id: str, request: Request, service: MediaServiceDep, file: UploadFile = File(...)
) -> MediaOut:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > service.max_size_bytes + _MULTIPART_OVERHEAD:
        raise PayloadTooLargeError("file_too_large", "Le fichier dépasse la taille maximale autorisée.")
    return _to_out(service.import_voice_off(episode_id, file.filename or "", file.file))
