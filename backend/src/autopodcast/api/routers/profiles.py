"""Profils de podcast disponibles (lecture seule)."""

from fastapi import APIRouter

from autopodcast.api.schemas import ProfileDetailOut, ProfileOut
from autopodcast.application.errors import NotFoundError
from autopodcast.domain.profiles import PROFILES

router = APIRouter(prefix="/profiles", tags=["profiles"])

_PROFILE_DESCRIPTIONS = {
    "alternance-voix-chants": (
        "Générique d’ouverture, voix et chants intégraux avec fond dédié en relais, "
        "puis générique de fin. Durée cible : 1 h 25 – 1 h 35."
    ),
    "sessions-voix-off": (
        "Un seul enregistrement est segmenté par des silences internes d’au moins "
        "7 secondes. Chaque section devient un podcast autonome."
    ),
}

_PROFILE_EXPECTED_MEDIA = {
    "alternance-voix-chants": [
        {"role": "voice_off", "label": "Voix off (source unique)", "required": "oui",
         "detail": "Un enregistrement du même narrateur, interventions séparées par des "
                   "silences-marqueurs d'au moins 20 secondes."},
        {"role": "opening_jingle", "label": "Générique d'ouverture", "required": "oui",
         "detail": "Élément protégé : aucun montage interne."},
        {"role": "ending_jingle", "label": "Générique de fin", "required": "oui",
         "detail": "Élément protégé : aucun montage interne."},
        {"role": "song", "label": "Chants", "required": "recommandé",
         "detail": "Chants conservés intégralement, dans leur ordre ; un chant de moins de "
                   "30 secondes ne peut pas respecter la règle du chant seul."},
        {"role": "dedicated_bed", "label": "Fond dédié", "required": "oui",
         "detail": "Fond musical des première et dernière voix, en relais avec les chants ; "
                   "marges de 5 secondes maximum, tempo inchangé."},
    ],
    "sessions-voix-off": [
        {"role": "voice_off", "label": "Voix off (source du lot)", "required": "oui", "detail": "Sections séparées par des silences continus d’au moins 7 secondes."},
        {"role": "opening_jingle", "label": "Générique d’ouverture", "required": "oui", "detail": "Fichier protégé commun à toutes les sorties."},
        {"role": "ending_jingle", "label": "Générique de fermeture", "required": "oui", "detail": "Fichier distinct, protégé et commun à toutes les sorties."},
    ],
}

_PROFILE_CONSTRAINTS = {
    "alternance-voix-chants": [
        "Génériques d'ouverture et de fin protégés.",
        "Chants conservés intégralement, jamais coupés pour ajuster la durée.",
        "Aucun chevauchement ni crossfade entre deux chants.",
        "Le chant N commence après le début de la voix N et se termine avant la fin de la voix N+1.",
        "La voix N se termine avant la fin du chant N.",
        "Au moins 30 secondes continues de chant sans aucune voix.",
        "La voix N+1 commence au moins 30 secondes après la fin de la voix N.",
        "Le fond dédié se limite à 5 secondes de marge avant/après la voix, tempo inchangé.",
        "Le chant sous une voix est atténué puis remonte quand la voix se termine.",
    ],
    "sessions-voix-off": [
        "Un silence continu d’au moins 7 secondes sépare deux sessions ; le marqueur est supprimé.",
        "Chaque session produit un podcast indépendant, dans l’ordre source.",
        "Structure : générique d’ouverture → voix off complète → générique de fermeture.",
        "Les deux génériques sont des fichiers distincts, protégés et réutilisés à l’identique.",
        "Aucune durée cible ni limite de durée.",
        "Nommage : nom_source_1.wav, nom_source_2.wav, etc.",
    ],
}


@router.get("", response_model=list[ProfileOut], summary="Profils de podcast spécifiés")
def list_profiles() -> list[ProfileOut]:
    return [ProfileOut(id=p.id, name=p.name) for p in PROFILES.values()]


@router.get("/{profile_id}", response_model=ProfileDetailOut,
            summary="Détail d'un profil et de ses médias attendus")
def get_profile(profile_id: str) -> ProfileDetailOut:
    profile = PROFILES.get(profile_id)
    if profile is None:
        raise NotFoundError("profile_not_found", "Ce profil de podcast n'existe pas.")
    return ProfileDetailOut(
        id=profile.id,
        name=profile.name,
        description=_PROFILE_DESCRIPTIONS.get(profile.id, ""),
        expected_media=_PROFILE_EXPECTED_MEDIA.get(profile.id, []),
        constraints=_PROFILE_CONSTRAINTS.get(profile.id, []),
    )
