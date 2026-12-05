"""Profils de podcast spécifiés. Seul le profil 01 dispose d'une spécification."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PodcastProfile:
    id: str
    name: str


ALTERNANCE_VOIX_CHANTS = PodcastProfile(
    id="alternance-voix-chants",
    name="Alternance voix / chants avec fonds superposés",
)

# Ne pas inventer d'autres profils : ils sont ajoutés quand leur spécification existe.
PROFILES: dict[str, PodcastProfile] = {ALTERNANCE_VOIX_CHANTS.id: ALTERNANCE_VOIX_CHANTS}
