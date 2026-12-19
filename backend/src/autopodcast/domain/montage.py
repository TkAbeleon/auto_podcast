"""Réglages de montage d'un épisode, validés selon les règles du profil.

Les valeurs liées à une règle métier confirmée sont bornées en dur :
- la marge du fond dédié est limitée à 5 secondes avant/après la voix
  (profil 01, section 3) ;
- le seuil de silence reste un paramètre explicite, non calibré
  (règle commune de voix off).

Les valeurs d'atténuation, d'attaque, de relâchement et le délai d'entrée
des chants ne sont pas fixées par la spécification : ce sont des
**conventions d'implémentation** modifiables par épisode, documentées dans
docs/conception/profils/01-alternance-voix-chants.md (section « Implémentation »).
"""

from dataclasses import dataclass, fields, asdict
import math

BED_MAX_MARGIN_S = 5.0  # Règle du profil 01 : marge maximale du fond dédié.


@dataclass(frozen=True, slots=True)
class MontageSettings:
    """Paramètres de montage configurables par épisode."""

    # Voix off : seuil de détection des silences-marqueurs (dBFS, non calibré).
    silence_threshold_dbfs: float = -40.0
    # Chants : délai entre le début de la voix N et l'entrée du chant N (convention).
    song_entry_delay_s: float = 15.0
    # Fond dédié : marges autour de la voix (règle : au plus 5 s).
    bed_lead_in_s: float = 5.0
    bed_tail_out_s: float = 5.0
    # Fond dédié : gain de secours si la mesure RMS est indisponible (dB).
    bed_attenuation_db: float = -24.0
    # Chant sous une voix : gain de secours si une mesure RMS est indisponible.
    song_duck_attenuation_db: float = -24.0
    # Réduction minimale même quand le chant est déjà sous la voix (convention).
    song_duck_min_attenuation_db: float = -1.0
    # Écart RMS visé entre la voix et les fonds (convention, dB).
    voice_background_margin_db: float = 20.0
    # Transitions douces : attaque progressive et remontée plus lente (secondes).
    duck_attack_s: float = 0.8
    duck_release_s: float = 2.2
    # Sortie audio.
    sample_rate: int = 48_000
    output_format: str = "wav_16"  # wav_16 | wav_24 | wav_float
    # Durée cible du profil 01 : 1 h 25 – 1 h 35, idéal 1 h 30.
    # Si les médias ne suffisent pas, le moteur avertit sans ajouter de silence
    # artificiel, de boucle ou de répétition de contenu.
    target_duration_min_s: float = 5_100.0
    target_duration_max_s: float = 5_700.0
    # Durée visée dans la plage (ramenée entre min et max si elle en sort).
    target_duration_ideal_s: float = 5_400.0

    def __post_init__(self) -> None:
        self._check_range("silence_threshold_dbfs", self.silence_threshold_dbfs, -120.0, 0.0,
                          exclude_max=True)
        self._check_range("song_entry_delay_s", self.song_entry_delay_s, 0.1, 600.0)
        self._check_range("bed_lead_in_s", self.bed_lead_in_s, 0.0, BED_MAX_MARGIN_S)
        self._check_range("bed_tail_out_s", self.bed_tail_out_s, 0.0, BED_MAX_MARGIN_S)
        self._check_range("bed_attenuation_db", self.bed_attenuation_db, -60.0, 0.0,
                          exclude_max=True)
        self._check_range("song_duck_attenuation_db", self.song_duck_attenuation_db, -60.0, 0.0,
                          exclude_max=True)
        self._check_range("song_duck_min_attenuation_db", self.song_duck_min_attenuation_db, -60.0, 0.0,
                          exclude_max=True)
        self._check_range("voice_background_margin_db", self.voice_background_margin_db, 0.0, 40.0,
                          exclude_min=True, exclude_max=True)
        self._check_range("duck_attack_s", self.duck_attack_s, 0.01, 10.0)
        self._check_range("duck_release_s", self.duck_release_s, 0.01, 10.0)
        if self.sample_rate not in (44_100, 48_000):
            raise ValueError("La fréquence d'échantillonnage doit être 44100 ou 48000 Hz.")
        if self.output_format not in ("wav_16", "wav_24", "wav_float"):
            raise ValueError("Le format de sortie doit être wav_16, wav_24 ou wav_float.")
        self._check_range("target_duration_min_s", self.target_duration_min_s, 0.0, 36_000.0)
        self._check_range("target_duration_max_s", self.target_duration_max_s, 0.0, 36_000.0)
        self._check_range("target_duration_ideal_s", self.target_duration_ideal_s, 0.0, 36_000.0)
        if self.target_duration_max_s < self.target_duration_min_s:
            raise ValueError("La durée cible maximale doit être supérieure ou égale à la minimale.")

    @staticmethod
    def _check_range(name: str, value: float, low: float, high: float,
                     exclude_max: bool = False, exclude_min: bool = False) -> None:
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            raise ValueError(f"{name} doit être un nombre fini.")
        if value < low or value > high or (exclude_min and value == low) or (exclude_max and value == high):
            left = "]" if exclude_min else "["
            right = "[" if exclude_max else "]"
            bound = f"{left}{low}, {high}{right}"
            raise ValueError(f"{name} doit être compris entre {bound}.")

    @classmethod
    def from_dict(cls, data: dict) -> "MontageSettings":
        """Reconstruit les réglages et migre l'ancien ducking par défaut.

        Les réglages personnalisés restent inchangés. Seule l'ancienne
        combinaison complète de valeurs par défaut est migrée vers le nouveau
        préréglage voix-prioritaire pour les épisodes déjà enregistrés.
        """
        known = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in dict(data).items() if k in known}
        # Migration prudente des anciens préréglages intégrés : seules les
        # configurations correspondant exactement aux valeurs par défaut précédentes
        # sont migrées. Les réglages personnalisés de l'utilisateur restent intacts.
        previous_defaults = {
            "bed_attenuation_db": -18.0,
            "song_duck_attenuation_db": -18.0,
            "voice_background_margin_db": 18.0,
            "duck_attack_s": 0.25,
            "duck_release_s": 1.0,
        }
        legacy_defaults = {
            "bed_attenuation_db": -18.0,
            "song_duck_attenuation_db": -12.0,
            "voice_background_margin_db": 10.0,
            "duck_attack_s": 0.5,
            "duck_release_s": 1.5,
        }
        intermediate_defaults = {
            "bed_attenuation_db": -12.0,
            "song_duck_attenuation_db": -12.0,
            "voice_background_margin_db": 10.0,
            "duck_attack_s": 0.65,
            "duck_release_s": 1.8,
        }
        is_previous_default = all(
            filtered.get(name) == value for name, value in previous_defaults.items()
        )
        is_legacy_default = all(
            filtered.get(name) == value for name, value in legacy_defaults.items()
        )
        is_intermediate_default = all(
            filtered.get(name) == value for name, value in intermediate_defaults.items()
        )
        if is_previous_default or is_legacy_default or is_intermediate_default:
            filtered.update({
                "bed_attenuation_db": -24.0,
                "song_duck_attenuation_db": -24.0,
                "voice_background_margin_db": 20.0,
                "duck_attack_s": 0.8,
                "duck_release_s": 2.2,
            })
        return cls(**filtered)

    def to_dict(self) -> dict:
        return asdict(self)
