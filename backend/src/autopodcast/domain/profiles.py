"""Profils activés dans l'application. Le profil 02 est documenté mais pas encore activé."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PodcastProfile:
    id: str
    name: str


ALTERNANCE_VOIX_CHANTS = PodcastProfile(
    id="alternance-voix-chants",
    name="Alternance voix / chants avec fonds dédiés",
)
SESSIONS_VOIX_OFF = PodcastProfile(
    id="sessions-voix-off",
    name="Sessions vocales autonomes",
)
PROFILES: dict[str, PodcastProfile] = {
    ALTERNANCE_VOIX_CHANTS.id: ALTERNANCE_VOIX_CHANTS,
    SESSIONS_VOIX_OFF.id: SESSIONS_VOIX_OFF,
}
