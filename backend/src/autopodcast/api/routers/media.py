"""Import, consultation et gestion des médias d'un épisode."""

from fastapi import APIRouter, File, Form, Request, UploadFile, status

from autopodcast.api.dependencies import MediaServiceDep
from autopodcast.api.schemas import MediaOrderUpdate, MediaOut
from autopodcast.application.errors import ApplicationError, PayloadTooLargeError
from autopodcast.domain.media import MediaItem, MediaRole
from autopodcast.infrastructure.storage.upload_policy import format_size_limit

router = APIRouter(prefix="/episodes/{episode_id}/media", tags=["media"])

_MULTIPART_OVERHEAD = 64 * 1024


def _to_out(m: MediaItem) -> MediaOut:
    return MediaOut(id=m.id, episode_id=m.episode_id, role=m.role.value,
                    original_filename=m.original_filename, format=m.format.lstrip("."),
                    size_bytes=m.size_bytes, created_at=m.created_at, order_index=m.order_index)


def _parse_role(raw: str) -> MediaRole:
    try:
        return MediaRole(raw)
    except ValueError as exc:
        raise ApplicationError(
            "invalid_role",
            "Rôle inconnu : rôles disponibles : voice_off, opening_jingle, ending_jingle, "
            "song, dedicated_bed.",
        ) from exc


@router.get("", response_model=list[MediaOut], summary="Lister les médias importés")
def list_media(episode_id: str, service: MediaServiceDep) -> list[MediaOut]:
    return [_to_out(m) for m in service.list_media(episode_id)]


@router.post("", response_model=MediaOut, status_code=status.HTTP_201_CREATED,
             summary="Importer un média avec son rôle")
def import_media(
    episode_id: str,
    request: Request,
    service: MediaServiceDep,
    file: UploadFile = File(...),
    role: str = Form(...),
    order_index: int | None = Form(default=None),
) -> MediaOut:
    _check_content_length(request, service)
    parsed_role = _parse_role(role)
    item = service.import_media(episode_id, parsed_role, file.filename or "", file.file, order_index)
    return _to_out(item)


@router.post("/voice-off", response_model=MediaOut, status_code=status.HTTP_201_CREATED,
             summary="Importer la source unique de voix off")
def import_voice_off(
    episode_id: str, request: Request, service: MediaServiceDep, file: UploadFile = File(...)
) -> MediaOut:
    _check_content_length(request, service)
    item = service.import_voice_off(episode_id, file.filename or "", file.file)
    return _to_out(item)


@router.patch("/{media_id}", response_model=MediaOut,
              summary="Réordonner un chant (ordre éditorial)")
def update_media(
    episode_id: str, media_id: str, body: MediaOrderUpdate, service: MediaServiceDep,
) -> MediaOut:
    return _to_out(service.set_song_order(episode_id, media_id, body.order_index))


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Supprimer un média importé")
def delete_media(episode_id: str, media_id: str, service: MediaServiceDep) -> None:
    service.delete_media(episode_id, media_id)


def _check_content_length(request: Request, service: MediaServiceDep) -> None:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > service.max_size_bytes + _MULTIPART_OVERHEAD:
        limit = format_size_limit(service.max_size_bytes)
        raise PayloadTooLargeError(
            "file_too_large",
            f"Le fichier dépasse la taille maximale autorisée ({limit} par média).",
        )
