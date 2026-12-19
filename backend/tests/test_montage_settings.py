"""Tests des réglages de montage validés par le domaine."""

import unittest

from autopodcast.domain.montage import MontageSettings


class MontageSettingsTests(unittest.TestCase):
    def test_defaults_are_documented_conventions(self) -> None:
        settings = MontageSettings()
        self.assertEqual(settings.silence_threshold_dbfs, -40.0)
        self.assertEqual(settings.sample_rate, 48_000)
        self.assertEqual(settings.output_format, "wav_16")
        self.assertEqual(settings.bed_attenuation_db, -24.0)
        self.assertEqual(settings.voice_background_margin_db, 20.0)
        self.assertEqual(settings.song_duck_min_attenuation_db, -1.0)
        self.assertEqual(settings.song_duck_attenuation_db, -24.0)
        self.assertEqual(settings.duck_attack_s, 0.8)
        self.assertEqual(settings.duck_release_s, 2.2)
        # Plage cible du profil 01 : 1 h 25 – 1 h 35.
        self.assertEqual(settings.target_duration_min_s, 5_100.0)
        self.assertEqual(settings.target_duration_max_s, 5_700.0)

    def test_bed_margins_cannot_exceed_five_seconds(self) -> None:
        # Règle du profil 01 : marge du fond dédié au plus 5 secondes.
        for value in (5.1, 30, 60):
            with self.assertRaises(ValueError, msg=value):
                MontageSettings(bed_lead_in_s=value)
            with self.assertRaises(ValueError, msg=value):
                MontageSettings(bed_tail_out_s=value)
        # Bornes incluses : 0 et 5 sont valides.
        self.assertEqual(MontageSettings(bed_lead_in_s=5.0, bed_tail_out_s=0.0).bed_lead_in_s, 5.0)

    def test_invalid_values_are_rejected(self) -> None:
        cases = [
            {"silence_threshold_dbfs": 0.0},      # exclu : doit être < 0
            {"silence_threshold_dbfs": -130.0},
            {"song_entry_delay_s": 0.0},          # strictement positif (règle A)
            {"bed_attenuation_db": 0.0},
            {"song_duck_attenuation_db": 5.0},
            {"song_duck_min_attenuation_db": 0.0},
            {"song_duck_min_attenuation_db": -61.0},
            {"voice_background_margin_db": 0.0},
            {"voice_background_margin_db": 40.0},
            {"duck_attack_s": 0.0},
            {"sample_rate": 22050},               # pas une fréquence du projet
            {"output_format": "mp3"},             # non pris en charge par le moteur v1
            {"target_duration_min_s": 6000.0, "target_duration_max_s": 5000.0},
        ]
        for kwargs in cases:
            with self.assertRaises(ValueError, msg=kwargs):
                MontageSettings(**kwargs)

    def test_nan_and_inf_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            MontageSettings(silence_threshold_dbfs=float("nan"))
        with self.assertRaises(ValueError):
            MontageSettings(song_entry_delay_s=float("inf"))

    def test_dict_roundtrip_tolerates_unknown_keys(self) -> None:
        settings = MontageSettings(song_entry_delay_s=22.0)
        payload = settings.to_dict()
        payload["future_field"] = "inconnu"
        restored = MontageSettings.from_dict(payload)
        self.assertEqual(restored.song_entry_delay_s, 22.0)
        self.assertEqual(restored, settings)

    def test_legacy_default_ducking_is_migrated_for_existing_episodes(self) -> None:
        payload = MontageSettings().to_dict()
        payload.update({
            "bed_attenuation_db": -18.0,
            "song_duck_attenuation_db": -12.0,
            "voice_background_margin_db": 10.0,
            "duck_attack_s": 0.5,
            "duck_release_s": 1.5,
        })
        restored = MontageSettings.from_dict(payload)
        self.assertEqual(restored.bed_attenuation_db, -24.0)
        self.assertEqual(restored.song_duck_attenuation_db, -24.0)
        self.assertEqual(restored.voice_background_margin_db, 20.0)
        self.assertEqual(restored.duck_attack_s, 0.8)
        self.assertEqual(restored.duck_release_s, 2.2)

    def test_previous_intermediate_defaults_are_migrated_to_voice_first_preset(self) -> None:
        payload = MontageSettings().to_dict()
        payload.update({
            "bed_attenuation_db": -12.0,
            "song_duck_attenuation_db": -12.0,
            "voice_background_margin_db": 10.0,
            "duck_attack_s": 0.65,
            "duck_release_s": 1.8,
        })
        restored = MontageSettings.from_dict(payload)
        self.assertEqual(restored.bed_attenuation_db, -24.0)
        self.assertEqual(restored.song_duck_attenuation_db, -24.0)
        self.assertEqual(restored.voice_background_margin_db, 20.0)
        self.assertEqual(restored.duck_attack_s, 0.8)
        self.assertEqual(restored.duck_release_s, 2.2)

    def test_custom_ducking_settings_are_not_migrated(self) -> None:
        payload = MontageSettings().to_dict()
        payload.update({
            "song_duck_attenuation_db": -10.0,
            "voice_background_margin_db": 12.0,
            "duck_attack_s": 0.4,
            "duck_release_s": 1.2,
        })
        restored = MontageSettings.from_dict(payload)
        self.assertEqual(restored.song_duck_attenuation_db, -10.0)
        self.assertEqual(restored.voice_background_margin_db, 12.0)
        self.assertEqual(restored.duck_attack_s, 0.4)
        self.assertEqual(restored.duck_release_s, 1.2)

    def test_bools_are_rejected_as_numbers(self) -> None:
        with self.assertRaises(ValueError):
            MontageSettings(bed_lead_in_s=True)


if __name__ == "__main__":
    unittest.main()
