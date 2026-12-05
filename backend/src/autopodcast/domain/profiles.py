"""Profils activés dans l'application. Le profil 02 est documenté mais pas encore activé."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PodcastProfile:
    id: str
    name: str


ALTERNANCE_VOIX_CHANTS = PodcastProfile(
    id="alternance-voix-chants",
    name="Alternance voix / chants avec fonds superposés",
)

# Le profil 02 est spécifié, mais ne pas l'activer avant l'implémentation de ses sorties multiples.
PROFILES: dict[str, PodcastProfile] = {ALTERNANCE_VOIX_CHANTS.id: ALTERNANCE_VOIX_CHANTS}
