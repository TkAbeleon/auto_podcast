"""Politique de validation des imports audio (indépendante de FastAPI).

Le type MIME annoncé par le navigateur n'est jamais une preuve : la validation
portera toujours sur le contenu réel (signature du fichier).
"""

from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
import re

from autopodcast.application.errors import ApplicationError, PayloadTooLargeError

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")
_PATH_SEPARATORS = re.compile(r"[/\\]+")

# 5 Go (GiB) par fichier : les enregistrements source longs dépassent 1 Gio.
DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024 * 1024


def format_size_limit(size_bytes: int) -> str:
    """Formate une limite d'octets pour les messages utilisateur (ex. « 5,0 Go »)."""
    gib = size_bytes / (1024 ** 3)
    if gib >= 1:
        return f"{gib:.1f}".replace(".", ",") + " Go"
    mib = size_bytes / (1024 ** 2)
    if mib >= 1:
        return f"{mib:.0f} Mo"
    kib = size_bytes / 1024
    if kib >= 1:
        return f"{kib:.0f} Ko"
    return f"{size_bytes} o"


@dataclass(frozen=True, slots=True)
class UploadPolicy:
    allowed_extensions: frozenset[str] = frozenset({".wav", ".flac", ".mp3", ".ogg"})
    max_size_bytes: int = DEFAULT_MAX_UPLOAD_BYTES

    def sanitize_filename(self, raw_name: str) -> str:
        """Retourne un nom sûr (sans chemin, sans caractère de contrôle)
        ou lève ApplicationError.

        Le nom sert uniquement d'affichage et de téléchargement : le fichier
        est stocké sous un identifiant interne. Les lettres accentuées sont
        donc conservées (« Générique d'été.wav » ne devient plus
        « G_n_rique_d_t_.wav »).
        """
        if not raw_name or "\x00" in raw_name:
            raise ApplicationError("invalid_filename", "Le nom de fichier est invalide.")
        base = PureWindowsPath(PurePosixPath(raw_name).name).name
        base = _CONTROL_CHARS.sub("", base)
        cleaned = _PATH_SEPARATORS.sub("_", _WHITESPACE.sub("_", base)).strip("._")
        if not cleaned:
            raise ApplicationError("invalid_filename", "Le nom de fichier est invalide.")
        extension = PurePosixPath(cleaned).suffix.lower()
        if extension not in self.allowed_extensions:
            raise ApplicationError("unsupported_format", "Ce format de fichier n'est pas pris en charge.")
        return cleaned

    def check_size(self, size_bytes: int) -> None:
        if size_bytes <= 0:
            raise ApplicationError("empty_file", "Le fichier est vide.")
        if size_bytes > self.max_size_bytes:
            raise PayloadTooLargeError(
                "file_too_large",
                "Le fichier dépasse la taille maximale autorisée "
                f"({format_size_limit(self.max_size_bytes)} par média).",
            )


def detect_audio_format(header: bytes) -> str | None:
    """Identifie le format réel d'après la signature du fichier (jamais le MIME annoncé)."""
    if header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ".wav"
    if header[:4] == b"fLaC":
        return ".flac"
    if header[:4] == b"OggS":
        return ".ogg"
    if header[:3] == b"ID3" or (len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0):
        return ".mp3"
    return None
