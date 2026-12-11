"""Chargement et validation de la configuration."""

from dataclasses import dataclass
import os
from pathlib import Path


_DEFAULT_FRONTEND_DIR = Path(__file__).resolve().parents[4] / "frontend"
_DEFAULT_DATA_DIR = Path(__file__).resolve().parents[4] / "data"
_ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}

# Limite d'upload par fichier : 5 Go (GiB). Les enregistrements radio longs
# dépassent couramment 1 Gio ; la valeur reste surchargeable par environnement.
DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Settings:
    """Configuration immuable du backend."""

    # Écoute sur toutes les interfaces réseau ; l'accès reste limité par le pare-feu.
    host: str = "0.0.0.0"
    port: int = 8765
    log_level: str = "INFO"
    frontend_dir: Path = _DEFAULT_FRONTEND_DIR
    data_dir: Path = _DEFAULT_DATA_DIR
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES
    # Valeur usuelle par convention (non calibrée sur les enregistrements du projet).
    default_silence_threshold_dbfs: float = -40.0

    @classmethod
    def from_environment(cls) -> "Settings":
        """Construit la configuration depuis les variables d'environnement."""
        host = os.getenv("AUTO_PODCAST_HOST", "0.0.0.0").strip()
        raw_port = os.getenv("AUTO_PODCAST_PORT", "8765").strip()
        log_level = os.getenv("AUTO_PODCAST_LOG_LEVEL", "INFO").strip().upper()

        frontend_dir = Path(os.getenv("AUTO_PODCAST_FRONTEND_DIR") or _DEFAULT_FRONTEND_DIR)

        data_dir = Path(os.getenv("AUTO_PODCAST_DATA_DIR") or _DEFAULT_DATA_DIR)

        if not host:
            raise ValueError("AUTO_PODCAST_HOST ne peut pas être vide.")

        try:
            port = int(raw_port)
        except ValueError as exc:
            raise ValueError("AUTO_PODCAST_PORT doit être un entier.") from exc

        if not 1 <= port <= 65535:
            raise ValueError("AUTO_PODCAST_PORT doit être compris entre 1 et 65535.")

        if log_level not in _ALLOWED_LOG_LEVELS:
            allowed = ", ".join(sorted(_ALLOWED_LOG_LEVELS))
            raise ValueError(f"AUTO_PODCAST_LOG_LEVEL doit être parmi : {allowed}.")

        max_upload_bytes = DEFAULT_MAX_UPLOAD_BYTES
        raw_max_upload = os.getenv("AUTO_PODCAST_MAX_UPLOAD_BYTES", "").strip()
        if raw_max_upload:
            try:
                max_upload_bytes = int(raw_max_upload)
            except ValueError as exc:
                raise ValueError(
                    "AUTO_PODCAST_MAX_UPLOAD_BYTES doit être un entier d'octets."
                ) from exc
            if max_upload_bytes <= 0:
                raise ValueError(
                    "AUTO_PODCAST_MAX_UPLOAD_BYTES doit être strictement positif."
                )

        return cls(
            host=host, port=port, log_level=log_level, frontend_dir=frontend_dir,
            data_dir=data_dir, max_upload_bytes=max_upload_bytes,
        )
