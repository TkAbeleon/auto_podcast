"""Tests HTTP de la gestion des médias par rôle (imports, ordre, suppression)."""

import io
from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings

PROFILE = "alternance-voix-chants"
RATE = 8000


def wav_bytes(duration_s: float = 1.0, freq: float = 440.0) -> bytes:
    time = np.arange(int(RATE * duration_s)) / RATE
    signal = (0.4 * np.sin(2 * np.pi * freq * time)).astype("float32")
    buffer = io.BytesIO()
    sf.write(buffer, signal, RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class MediaRolesApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.client = TestClient(create_app(Settings(data_dir=self.data)))
        self.episode = self.client.post(
            "/api/v1/episodes", json={"title": "M", "profile_id": PROFILE}
        ).json()["id"]

    def _upload(self, role: str, name: str = None, content: bytes = None, order: int = None):
        data = {"role": role}
        if order is not None:
            data["order_index"] = str(order)
        return self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": (name or f"{role}.wav", io.BytesIO(content or wav_bytes()), "audio/wav")},
            data=data,
        )

    def test_import_every_role_of_profile(self) -> None:
        for role in ("voice_off", "opening_jingle", "ending_jingle", "dedicated_bed"):
            response = self._upload(role)
            self.assertEqual(response.status_code, 201, response.text)
            self.assertEqual(response.json()["role"], role)
            self.assertIsNone(response.json()["order_index"])

    def test_unique_roles_refuse_second_import(self) -> None:
        self._upload("opening_jingle")
        response = self._upload("opening_jingle")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "media_already_imported")

    def test_voice_off_conflict_keeps_contract_code(self) -> None:
        # Contrat initial : un second import de voix off renvoie 409 voice_off_already_imported.
        self._upload("voice_off")
        response = self._upload("voice_off")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "voice_off_already_imported")

    def test_songs_get_sequential_order(self) -> None:
        first = self._upload("song", name="a.wav").json()
        second = self._upload("song", name="b.wav").json()
        third = self._upload("song", name="c.wav").json()
        self.assertEqual([first["order_index"], second["order_index"], third["order_index"]], [1, 2, 3])

    def test_song_can_be_reordered(self) -> None:
        first = self._upload("song", name="a.wav").json()
        second = self._upload("song", name="b.wav").json()
        response = self.client.patch(
            f"/api/v1/episodes/{self.episode}/media/{second['id']}",
            json={"order_index": 1},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["order_index"], 1)
        listing = self.client.get(f"/api/v1/episodes/{self.episode}/media").json()
        songs = sorted((m for m in listing if m["role"] == "song"), key=lambda m: m["order_index"])
        self.assertEqual(songs[0]["id"], second["id"])

    def test_reordering_non_song_is_rejected(self) -> None:
        item = self._upload("voice_off").json()
        response = self.client.patch(
            f"/api/v1/episodes/{self.episode}/media/{item['id']}", json={"order_index": 1}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_media_operation")

    def test_unknown_role_returns_400(self) -> None:
        response = self._upload("chorale_mystere")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_role")

    def test_delete_media_removes_file_and_resets_status(self) -> None:
        # Analyse puis suppression : l'analyse est invalidée et le statut revient à brouillon.
        self._upload("voice_off")
        task = self.client.post(f"/api/v1/episodes/{self.episode}/analysis").json()
        while task["status"] in ("queued", "running"):
            import time

            time.sleep(0.02)
            task = self.client.get(f"/api/v1/tasks/{task['id']}").json()
        self.assertEqual(
            self.client.get(f"/api/v1/episodes/{self.episode}").json()["status"], "ready_to_check"
        )
        media = self.client.get(f"/api/v1/episodes/{self.episode}/media").json()[0]
        deleted = self.client.delete(f"/api/v1/episodes/{self.episode}/media/{media['id']}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/api/v1/episodes/{self.episode}/media").json(), [])
        self.assertEqual(
            self.client.get(f"/api/v1/episodes/{self.episode}").json()["status"], "draft"
        )
        report = self.client.get(f"/api/v1/episodes/{self.episode}/analysis").json()
        self.assertEqual(report["items"], [])

    def test_delete_unknown_media_returns_404(self) -> None:
        response = self.client.delete(f"/api/v1/episodes/{self.episode}/media/0123456789abcdef0123456789abcdef")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "media_not_found")

    def test_media_preview_audio_is_served(self) -> None:
        item = self._upload("opening_jingle", content=wav_bytes(0.5)).json()
        response = self.client.get(f"/api/v1/episodes/{self.episode}/audio/media/{item['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("audio/wav"))
        self.assertGreater(len(response.content), 1000)


if __name__ == "__main__":
    unittest.main()
