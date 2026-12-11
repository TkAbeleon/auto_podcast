"""Diffusion des fichiers audio générés ou importés (écoute et téléchargement).

Artefacts disponibles par épisode :
- ``montage`` : mélange final rendu (output/montage.wav) ;
- ``outputs/<filename>`` : sorties multiples du profil sessions ;
- ``voice-off-clean`` : piste de voix off nettoyée (work/voice_off_clean.wav) ;
- ``media/<media_id>`` : source importée, pour l'aperçu dans la bibliothèque.

Deux modes :
- lecture inline (par défaut) : le lecteur du navigateur peut chercher
  temporellement grâce au support de ``Range`` (HTTP 206) ;
- téléchargement (``?download=1&filename=…``) : ``Content-Disposition``
  ``attachment`` avec le nom choisi par l'interface, encodé ASCII + RFC 5987.

Le contenu est toujours servi en streaming : chaque morceau est lu puis
envoyé, jamais accumulé. Un montage d'une heure trente (≈ 1 Go) est donc
diffusé avec une empreinte mémoire constante — c'était la cause du
téléchargement impossible des rendus longs du profil 01 (chargement intégral
du fichier en RAM avant la réponse). Aucun chemin interne n'est exposé.
"""

import re
import stat
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from autopodcast.api.dependencies import MediaServiceDep
from autopodcast.application.errors import NotFoundError

router = APIRouter(prefix="/episodes/{episode_id}/audio", tags=["audio"])

_RANGE_HEADER = re.compile(r"bytes=(\d*)-(\d*)$")
_CHUNK_SIZE = 256 * 1024


def _safe_output_path(service: MediaServiceDep, episode_id: str, name: str) -> Path:
    """Résout un chemin de sortie en traduisant un identifiant invalide en 404
    (les autres routeurs valident d'abord l'épisode ; ici on touche les chemins
    directement, donc la ValueError du magasin doit rester un 404, pas un 500)."""
    try:
        return service.output_path(episode_id, name)
    except ValueError as exc:
        raise NotFoundError("episode_not_found", "Cet épisode n'existe pas.") from exc


@router.get("/montage", summary="Écouter ou télécharger le montage final")
@router.head("/montage", include_in_schema=False)
def get_montage_audio(episode_id: str, request: Request, service: MediaServiceDep) -> StreamingResponse:
    path = _safe_output_path(service, episode_id, "montage.wav")
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le montage final n'a pas encore été généré.")
    return _serve_file(path, request, "montage.wav")


@router.get("/outputs/{filename}", summary="Écouter ou télécharger une sortie générée (profil sessions)")
@router.head("/outputs/{filename}", include_in_schema=False)
def get_generated_output(episode_id: str, filename: str, request: Request,
                         service: MediaServiceDep) -> StreamingResponse:
    # Seuls les fichiers explicitement déclarés dans le manifeste sont accessibles.
    manifest_path = _safe_output_path(service, episode_id, "montage.json")
    if not manifest_path.is_file():
        raise NotFoundError("artifact_not_found", "Aucune sortie générée.")
    try:
        import json
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise NotFoundError("artifact_not_found", "Le manifeste des sorties est illisible.")
    outputs = manifest.get("outputs", []) if isinstance(manifest, dict) else []
    allowed = {item.get("filename") for item in outputs if isinstance(item, dict)}
    if filename not in allowed or not re.fullmatch(r"[A-Za-z0-9_-]+_[1-9][0-9]*\.wav", filename):
        raise NotFoundError("artifact_not_found", "Cette sortie n'existe pas.")
    path = _safe_output_path(service, episode_id, filename)
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le fichier de sortie est introuvable.")
    return _serve_file(path, request, filename)


@router.get("/voice-off-clean", summary="Écouter ou télécharger la piste de voix off nettoyée")
@router.head("/voice-off-clean", include_in_schema=False)
def get_clean_voice_audio(episode_id: str, request: Request, service: MediaServiceDep) -> StreamingResponse:
    try:
        path = service.work_path(episode_id, "voice_off_clean.wav")
    except ValueError as exc:
        raise NotFoundError("episode_not_found", "Cet épisode n'existe pas.") from exc
    if not path.is_file():
        raise NotFoundError(
            "artifact_not_found", "La piste nettoyée n'existe pas : segmentez d'abord la voix off."
        )
    return _serve_file(path, request, "voice_off_clean.wav")


@router.get("/media/{media_id}", summary="Aperçu d'un média importé")
@router.head("/media/{media_id}", include_in_schema=False)
def get_media_audio(
    episode_id: str, media_id: str, request: Request, service: MediaServiceDep,
) -> StreamingResponse:
    try:
        media_items = service.list_media(episode_id)
    except ValueError as exc:
        raise NotFoundError("episode_not_found", "Cet épisode n'existe pas.") from exc
    item = next(
        (m for m in media_items if m.id == media_id), None
    )
    if item is None:
        raise NotFoundError("media_not_found", "Le média demandé n'existe pas.")
    path = service.source_path(item)
    if not path.is_file():
        raise NotFoundError("artifact_not_found", "Le fichier source est introuvable.")
    return _serve_file(path, request, item.original_filename)


def _serve_file(path: Path, request: Request, download_name: str) -> StreamingResponse:
    file_size = path.stat()[stat.ST_SIZE]
    media_type = _media_type(path)
    disposition = _disposition(request, download_name)
    range_header = request.headers.get("range")

    if range_header:
        match = _RANGE_HEADER.match(range_header.strip())
        if match is None:
            return _range_error(file_size, media_type, disposition)
        start_raw, end_raw = match.groups()
        start = int(start_raw) if start_raw else 0
        end = int(end_raw) if end_raw else file_size - 1
        if start >= file_size or (end_raw and end < start):
            return _range_error(file_size, media_type, disposition)
        end = min(end, file_size - 1)
        length = end - start + 1
        return StreamingResponse(
            _iter_file(path, start, length),
            status_code=206,
            media_type=media_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Disposition": disposition,
                "Content-Length": str(length),
            },
        )

    return StreamingResponse(
        _iter_file(path, 0, file_size),
        media_type=media_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Disposition": disposition,
            "Content-Length": str(file_size),
        },
    )


def _range_error(file_size: int, media_type: str, disposition: str) -> StreamingResponse:
    return StreamingResponse(
        iter(()),
        status_code=416,
        media_type=media_type,
        headers={"Content-Range": f"bytes */{file_size}", "Content-Disposition": disposition},
    )


def _iter_file(path: Path, start: int, length: int) -> Iterator[bytes]:
    """Lit le fichier par morceaux bornés : mémoire constante quel que soit le poids."""
    remaining = length
    with path.open("rb") as handle:
        handle.seek(start)
        while remaining > 0:
            chunk = handle.read(min(_CHUNK_SIZE, remaining))
            if not chunk:  # fichier tronqué entre-temps : on s'arrête net
                break
            remaining -= len(chunk)
            yield chunk


def _disposition(request: Request, download_name: str) -> str:
    """``inline`` pour la lecture ; ``attachment`` quand ``?download=1`` est présent."""
    wants_download = request.query_params.get("download", "").lower() in {"1", "true", "yes"}
    requested = request.query_params.get("filename") or download_name
    safe = _safe_name(requested)
    if not wants_download:
        return f'inline; filename="{safe}"'
    utf8 = quote(requested, safe="")
    return f'attachment; filename="{safe}"; filename*=UTF-8\'\'{utf8}'


def _safe_name(name: str) -> str:
    """Nom ASCII sûr pour le navigateur : accents translittérés, séparateurs unifiés."""
    without_accents = unicodedata.normalize("NFKD", name)
    ascii_only = without_accents.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", ascii_only).strip("_")
    return (cleaned or "audio")[:100]


def _media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".wav": "audio/wav",
        ".flac": "audio/flac",
        ".mp3": "audio/mpeg",
        ".ogg": "audio/ogg",
    }.get(suffix, "application/octet-stream")
