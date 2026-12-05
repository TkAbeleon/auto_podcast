"""Politique de validation des futurs imports audio (indépendante de FastAPI).

Le type MIME annoncé par le navigateur n'est jamais une preuve : la validation
du contenu réel (signature du fichier) reste à ajouter avec les routes d'import.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
import re

from autopodcast.application.errors import ApplicationError

_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True, slots=True)
class UploadPolicy:
    allowed_extensions: frozenset[str] = frozenset({".wav", ".flac", ".mp3", ".ogg"})
    max_size_bytes: int = 500 * 1024 * 1024

    def sanitize_filename(self, raw_name: str) -> str:
        """Retourne un nom sûr (sans chemin) ou lève ApplicationError."""
        if not raw_name or "\x00" in raw_name:
            raise ApplicationError("invalid_filename", "Le nom de fichier est invalide.")
        base = PureWindowsPath(PurePosixPath(raw_name).name).name
        cleaned = _SAFE_CHARS.sub("_", base).strip("._")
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
            raise ApplicationError("file_too_large", "Le fichier dépasse la taille maximale autorisée.")
