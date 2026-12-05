"""Objets de réponse indépendants du serveur HTTP."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class ApiResponse:
    """Réponse normalisée retournée par le routeur."""

    status_code: int
    body: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)
