"""Tests du téléchargement des artefacts audio (mode attachment, streaming,
plages Range) et du journal des tâches.

Couvrent l'anomalie du profil 01 « 1 h 30 » : le rendu était chargé
intégralement en mémoire avant la réponse ; il est désormais diffusé par
morceaux, avec Content-Length conservé et un nom de fichier demandé
transmis au navigateur (accents compris).
"""

import io
import time
import unittest
from urllib.parse import quote

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings

RATE = 8000


def wav_bytes(duration_s: float, freq: float = 440.0) -> bytes:
    samples = (0.4 * np.sin(2 * np.pi * freq * np.arange(int(RATE * duration_s)) / RATE)).astype("float32")
    buffer = io.BytesIO()
    sf.write(buffer, samples, RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class DownloadApiTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app(Settings(data_dir=self.tmp.name))
        self.addCleanup(self.app.state.task_manager.shutdown)
        self.client = TestClient(self.app)
        self.episode = self.client.post(
            "/api/v1/episodes", json={"title": "Téléchargement", "profile_id": "alternance-voix-chants"}
        ).json()["id"]
        media = self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": ("Générique d'ouverture.wav", io.BytesIO(wav_bytes(3.0)), "audio/wav")},
            data={"role": "opening_jingle"},
        )
        self.assertEqual(media.status_code, 201, media.text)
        self.media = media.json()
        self.media_url = f"/api/v1/episodes/{self.episode}/audio/media/{self.media['id']}"
        self.expected_size = self.media["size_bytes"]

    # ----------------------------------------------------------- attachment

    def test_inline_by_default(self) -> None:
        response = self.client.get(self.media_url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("inline", response.headers["content-disposition"])

    def test_download_requests_attachment_with_requested_filename(self) -> None:
        url = f"{self.media_url}?download=1&filename={quote('Épisode Été 01.wav')}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        disposition = response.headers["content-disposition"]
        self.assertIn("attachment", disposition)
        # ASCII translittéré + RFC 5987 pour le nom exact.
        self.assertIn('filename="Episode_Ete_01.wav"', disposition)
        self.assertIn(f"filename*=UTF-8''{quote('Épisode Été 01.wav')}", disposition)
        self.assertEqual(len(response.content), self.expected_size)

    def test_download_without_filename_uses_server_name(self) -> None:
        response = self.client.get(f"{self.media_url}?download=1")
        disposition = response.headers["content-disposition"]
        self.assertIn("attachment", disposition)
        # Le nom ASCII translittéré du fichier source est proposé par défaut.
        self.assertIn('filename="Generique_d_ouverture.wav"', disposition)

    # -------------------------------------------------------------- streaming

    def test_full_download_matches_file_byte_for_byte(self) -> None:
        response = self.client.get(self.media_url)
        self.assertEqual(len(response.content), self.expected_size)
        # Le Content-Length annoncé est respecté (barre de progression fiable).
        self.assertEqual(int(response.headers["content-length"]), self.expected_size)

    def test_range_requests_return_requested_slice(self) -> None:
        first = self.client.get(self.media_url, headers={"Range": "bytes=0-99"})
        self.assertEqual(first.status_code, 206)
        self.assertEqual(first.headers["content-range"], f"bytes 0-99/{self.expected_size}")
        self.assertEqual(len(first.content), 100)
        whole = self.client.get(self.media_url).content
        self.assertEqual(first.content, whole[:100])
        tail = self.client.get(self.media_url,
                               headers={"Range": f"bytes={self.expected_size - 50}-"})
        self.assertEqual(tail.status_code, 206)
        self.assertEqual(tail.content, whole[-50:])

    def test_invalid_range_returns_416_with_full_size(self) -> None:
        response = self.client.get(self.media_url, headers={"Range": f"bytes={self.expected_size + 10}-"})
        self.assertEqual(response.status_code, 416)
        self.assertEqual(response.headers["content-range"], f"bytes */{self.expected_size}")

    def test_multi_range_header_is_rejected_as_416(self) -> None:
        response = self.client.get(self.media_url, headers={"Range": "bytes=0-1,5-9"})
        self.assertEqual(response.status_code, 416)

    # ------------------------------------------------------------- erreurs

    def test_missing_montage_returns_json_error_not_audio(self) -> None:
        response = self.client.get(f"/api/v1/episodes/{self.episode}/audio/montage?download=1")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "artifact_not_found")

    def test_unknown_media_returns_404(self) -> None:
        response = self.client.get(f"/api/v1/episodes/{self.episode}/audio/media/inconnu")
        self.assertEqual(response.status_code, 404)


class TaskJournalTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app = create_app(Settings(data_dir=self.tmp.name))
        self.addCleanup(self.app.state.task_manager.shutdown)
        self.client = TestClient(self.app)
        self.episode = self.client.post(
            "/api/v1/episodes", json={"title": "Journal", "profile_id": "alternance-voix-chants"}
        ).json()["id"]

    def upload(self, role: str, content: bytes) -> None:
        response = self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": (f"{role}.wav", io.BytesIO(content), "audio/wav")},
            data={"role": role},
        )
        self.assertEqual(response.status_code, 201, response.text)

    def wait_task(self, task_id: str) -> dict:
        for _ in range(400):
            task = self.client.get(f"/api/v1/tasks/{task_id}").json()
            if task["status"] in ("succeeded", "failed"):
                return task
            time.sleep(0.02)
        self.fail("La tâche ne se termine pas.")

    def test_analysis_task_has_structured_journal(self) -> None:
        self.upload("voice_off", wav_bytes(6.0, 220))
        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/analysis").json()["id"])
        self.assertEqual(task["status"], "succeeded")
        logs = task["logs"]
        self.assertTrue(logs, "le journal ne doit pas être vide")
        levels = {entry["level"] for entry in logs}
        self.assertIn("info", levels)
        self.assertIn("success", levels)
        # Horodatage ISO et message non vide pour chaque entrée.
        for entry in logs:
            self.assertIn("T", entry["timestamp"])
            self.assertTrue(entry["message"])
        # La lecture du média est journalisée avec son nom de fichier.
        self.assertTrue(any("voice_off.wav" in entry["message"] for entry in logs))

    def test_montage_journal_reports_stages_and_render_availability(self) -> None:
        # Voix : 2 interventions séparées par un marqueur de 21 s.
        tone = (0.4 * np.sin(2 * np.pi * 220 * np.arange(RATE * 6) / RATE)).astype("float32")
        silence = np.zeros(int(21 * RATE), dtype="float32")
        buffer = io.BytesIO()
        sf.write(buffer, np.concatenate([tone, silence, tone]), RATE, format="WAV", subtype="PCM_16")
        self.upload("voice_off", buffer.getvalue())
        self.upload("opening_jingle", wav_bytes(3.0, 300))
        self.upload("ending_jingle", wav_bytes(3.0, 350))
        self.upload("song", wav_bytes(45.0, 440))
        self.upload("dedicated_bed", wav_bytes(90.0, 220))

        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"])
        self.assertEqual(task["status"], "succeeded", task)
        messages = [entry["message"] for entry in task["logs"]]
        joined = " ".join(messages)
        self.assertIn("Segmentation", joined)
        self.assertIn("Timeline calculée", joined)
        self.assertIn("téléchargement prêt", joined)
        self.assertTrue(any(entry["level"] == "success" for entry in task["logs"]))

    def test_failed_task_logs_the_error(self) -> None:
        # Voix off avec signature WAV valide mais contenu indécodable : la
        # tâche de segmentation doit échouer et journaliser l'erreur.
        broken = b"RIFF\x24\x00\x00\x00WAVE" + b"\x01" * 200
        response = self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": ("broken.wav", io.BytesIO(broken), "audio/wav")},
            data={"role": "voice_off"},
        )
        self.assertEqual(response.status_code, 201)
        task = self.wait_task(
            self.client.post(f"/api/v1/episodes/{self.episode}/voice-off/segmentation").json()["id"]
        )
        self.assertEqual(task["status"], "failed", task)
        self.assertTrue(any(entry["level"] == "error" for entry in task["logs"]))


if __name__ == "__main__":
    unittest.main()
