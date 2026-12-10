"""Tests de la politique de validation des imports."""

import unittest

from autopodcast.application.errors import ApplicationError
from autopodcast.infrastructure.storage.upload_policy import UploadPolicy


class UploadPolicyTests(unittest.TestCase):
    policy = UploadPolicy(max_size_bytes=100)

    def test_strips_directories(self) -> None:
        self.assertEqual(self.policy.sanitize_filename("../../etc/voix off.WAV"), "voix_off.WAV")
        self.assertEqual(self.policy.sanitize_filename("C:\\tmp\\a.mp3"), "a.mp3")

    def test_preserves_accents(self) -> None:
        # Les lettres accentuées restent lisibles : le nom n'est jamais utilisé
        # comme chemin de stockage (fichier identifié par UUID).
        self.assertEqual(self.policy.sanitize_filename("Générique d'ouverture.wav"),
                         "Générique_d'ouverture.wav")
        self.assertEqual(self.policy.sanitize_filename("Épisode Été.flac"), "Épisode_Été.flac")

    def test_rejects_unsupported_extension(self) -> None:
        with self.assertRaises(ApplicationError) as ctx:
            self.policy.sanitize_filename("script.exe")
        self.assertEqual(ctx.exception.code, "unsupported_format")

    def test_rejects_invalid_names(self) -> None:
        for name in ("", "\x00.wav", "...", "/"):
            with self.assertRaises(ApplicationError):
                self.policy.sanitize_filename(name)

    def test_size_limits(self) -> None:
        self.policy.check_size(100)
        for size in (0, 101):
            with self.assertRaises(ApplicationError):
                self.policy.check_size(size)


if __name__ == "__main__":
    unittest.main()
