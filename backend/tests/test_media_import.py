"""Tests de l'import de la source de voix off."""

import io
from pathlib import Path
import struct
import tempfile
import unittest

from fastapi.testclient import TestClient

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings
from autopodcast.infrastructure.storage.upload_policy import detect_audio_format

PROFILE = "alternance-voix-chants"


def wav_bytes(samples: int = 800) -> bytes:
    data = b"\x00\x00" * samples
    header = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 16000, 2, 16)
    return header + b"data" + struct.pack("<I", len(data)) + data


class MediaImportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.client = TestClient(create_app(Settings(data_dir=self.data, max_upload_bytes=5000)))
        self.episode = self.client.post("/api/v1/episodes", json={"title": "E", "profile_id": PROFILE}).json()["id"]
        self.url = f"/api/v1/episodes/{self.episode}/media/voice-off"

    def upload(self, name: str, content: bytes, url: str | None = None, mime: str = "audio/wav"):
        return self.client.post(url or self.url, files={"file": (name, io.BytesIO(content), mime)})

    def test_import_valid_wav_keeps_source_and_hides_paths(self) -> None:
        content = wav_bytes()
        response = self.upload("Ma voix.wav", content)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual((body["role"], body["format"], body["size_bytes"]), ("voice_off", "wav", len(content)))
        self.assertEqual(body["original_filename"], "Ma_voix.wav")
        self.assertNotIn(str(self.data), response.text)
        stored = self.data / "episodes" / self.episode / "source" / "voice_off.wav"
        self.assertEqual(stored.read_bytes(), content)
        self.assertEqual(len(self.client.get(f"/api/v1/episodes/{self.episode}/media").json()), 1)

    def test_second_voice_off_is_refused(self) -> None:
        self.assertEqual(self.upload("a.wav", wav_bytes()).status_code, 201)
        response = self.upload("b.wav", wav_bytes())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "voice_off_already_imported")

    def test_fake_audio_with_trusted_mime_is_refused(self) -> None:
        response = self.upload("faux.wav", b"ceci n'est pas de l'audio", mime="audio/wav")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_audio_content")

    def test_extension_must_match_real_format(self) -> None:
        self.assertEqual(self.upload("renomme.mp3", wav_bytes()).status_code, 400)

    def test_unsupported_extension_and_traversal_name(self) -> None:
        self.assertEqual(self.upload("x.exe", wav_bytes()).json()["error"]["code"], "unsupported_format")
        response = self.upload("../../evil.wav", wav_bytes())
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["original_filename"], "evil.wav")
        self.assertFalse((self.data.parent / "evil.wav").exists())

    def test_too_large_returns_413_and_leaves_no_file(self) -> None:
        response = self.upload("grand.wav", wav_bytes(4000))
        self.assertEqual(response.status_code, 413)
        body = response.json()
        self.assertEqual(body["error"]["code"], "file_too_large")
        self.assertIn("taille maximale", body["error"]["message"])
        self.assertIn("Ko", body["error"]["message"])  # limite formatée explicitement
        source = self.data / "episodes" / self.episode / "source"
        self.assertEqual(list(source.glob("*")) if source.exists() else [], [])
        self.assertEqual(self.client.get(f"/api/v1/episodes/{self.episode}/media").json(), [])

    def test_unknown_episode_returns_404_and_missing_file_422(self) -> None:
        self.assertEqual(self.upload("a.wav", wav_bytes(), "/api/v1/episodes/inconnu/media/voice-off").status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code, 422)

    def test_signature_detection(self) -> None:
        self.assertEqual(detect_audio_format(wav_bytes()[:16]), ".wav")
        self.assertEqual(detect_audio_format(b"fLaC" + b"\0" * 12), ".flac")
        self.assertEqual(detect_audio_format(b"OggS" + b"\0" * 12), ".ogg")
        self.assertEqual(detect_audio_format(b"ID3\x04" + b"\0" * 12), ".mp3")
        self.assertIsNone(detect_audio_format(b"MZ\x90\x00" + b"\0" * 12))


if __name__ == "__main__":
    unittest.main()
