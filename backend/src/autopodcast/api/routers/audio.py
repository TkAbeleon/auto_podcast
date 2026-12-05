"""Diffusion des fichiers audio générés ou importés (écoute et téléchargement).

Artefacts disponibles par épisode :
- ``montage`` : mélange final rendu (output/montage.wav) ;
- ``voice-off-clean`` : piste de voix off nettoyée (work/voice_off_clean.wav) ;
- ``media/<media_id>`` : source importée, pour l'aperçu dans la bibliothèque.

Les réponses gèrent l'en-tête ``Range`` (HTTP 206) pour permettre la
recherche temporelle dans le lecteur audio du navigateur. Aucun chemin
interne n'est exposé : les noms sont validés et les fichiers servis depuis
les dossiers dédiés de l'épisode.
"""

import re
import stat
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import Response

from autopodcast.api.dependencies import MediaServiceDep
from autopodcast.application.errors import ApplicationError, NotFoundError
from autopodcast.domain.media import MediaRole

router = APIRouter(prefix="/episodes/{episode_id}/audio", tags=["audio"])

_RANGE_HEADER = re.compile(r"bytes=(\d*)-(\d*)$")
_CHUNK_SIZE = 256 * 1024


@router.get("/montage", summary="Écouter ou télécharger le montage final")
def get_montage_audio(episode_id: str, request: Request, service: MediaServiceDep) -> Response:
    path = service.output_path(episode_id, "montage.wav")
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le montage final n'a pas encore été généré.")
    return _serve_file(path, request, "montage.wav")



@router.get("/outputs/{filename}", summary="Télécharger une sortie générée")
def get_generated_output(episode_id: str, filename: str, request: Request, service: MediaServiceDep) -> Response:
    # Seuls les fichiers explicitement déclarés dans le manifeste sont accessibles.
    manifest_path = service.output_path(episode_id, "montage.json")
    if not manifest_path.is_file():
        raise NotFoundError("artifact_not_found", "Aucune sortie générée.")
    try:
        import json
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise NotFoundError("artifact_not_found", "Le manifeste des sorties est illisible.")
    outputs = manifest.get("outputs", []) if isinstance(manifest, dict) else []
    allowed = {item.get("filename") for item in outputs if isinstance(item, dict)}
    if filename not in allowed or not re.fullmatch(r"[A-Za-z0-9_-]+_[1-9][0-9]*\\.wav", filename):
        raise NotFoundError("artifact_not_found", "Cette sortie n'existe pas.")
    path = service.output_path(episode_id, filename)
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le fichier de sortie est introuvable.")
    return _serve_file(path, request, filename)


@router.get("/voice-off-clean", summary="Écouter la piste de voix off nettoyée")
def get_clean_voice_audio(episode_id: str, request: Request, service: MediaServiceDep) -> Response:
    path = service.work_path(episode_id, "voice_off_clean.wav")
    if not path.is_file():
        raise NotFoundError(
            "artifact_not_found", "La piste nettoyée n'existe pas : segmentez d'abord la voix off."
        )
    return _serve_file(path, request, "voice_off_clean.wav")


@router.get("/media/{media_id}", summary="Aperçu d'un média importé")
def get_media_audio(
    episode_id: str, media_id: str, request: Request, service: MediaServiceDep,
) -> Response:
    item = next(
        (m for m in service.list_media(episode_id) if m.id == media_id), None
    )
    if item is None:
        raise NotFoundError("media_not_found", "Le média demandé n'existe pas.")
    path = service.source_path(item)
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le fichier source est introuvable.")
    return _serve_file(path, request, item.original_filename)


def _serve_file(path: Path, request: Request, download_name: str) -> Response:
    file_size = path.stat()[stat.ST_SIZE]
    media_type = _media_type(path)
    range_header = request.headers.get("range")
    disposition = f'inline; filename="{_safe_name(download_name)}"'

    if range_header:
        match = _RANGE_HEADER.match(range_header.strip())
        if match is None:
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}"},
                media_type=media_type,
            )
        start_raw, end_raw = match.groups()
        start = int(start_raw) if start_raw else 0
        end = int(end_raw) if end_raw else file_size - 1
        if start >= file_size or (end_raw and end < start):
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}"},
                media_type=media_type,
            )
        end = min(end, file_size - 1)
        length = end - start + 1
        with path.open("rb") as handle:
            handle.seek(start)
            data = handle.read(length)
        return Response(
            content=data,
            status_code=206,
            media_type=media_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Disposition": disposition,
            },
        )

    with path.open("rb") as handle:
        data = handle.read(_CHUNK_SIZE)
        # Fichier servi en une réponse : pour les gros fichiers, lecture par
        # morceaux accumulés (les navigateurs utilisent Range de toute façon).
        remaining = file_size - len(data)
        while remaining > 0:
            data += handle.read(min(_CHUNK_SIZE, remaining))
            remaining -= min(_CHUNK_SIZE, remaining)
    return Response(
        content=data,
        media_type=media_type,
        headers={"Accept-Ranges": "bytes", "Content-Disposition": disposition},
    )


def _media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".wav": "audio/wav",
        ".flac": "audio/flac",
        ".mp3": "audio/mpeg",
        ".ogg": "audio/ogg",
    }.get(suffix, "application/octet-stream")


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name)
    return cleaned[:80] or "audio"
