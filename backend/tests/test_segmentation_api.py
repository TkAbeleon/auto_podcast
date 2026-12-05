"""Tests de la segmentation de la voix off via l'API et les tâches."""

import hashlib
import io
from pathlib import Path
import tempfile
import time
import unittest

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from autopodcast.api.app import create_app
from autopodcast.config.settings import Settings

PROFILE = "alternance-voix-chants"
RATE = 8000


def speech_marker_speech_wav(marker_s: float = 21.0) -> bytes:
    t = np.arange(RATE) / RATE
    tone = (0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32")
    audio = np.concatenate([tone, np.zeros(int(marker_s * RATE), dtype="float32"), tone])
    buffer = io.BytesIO()
    sf.write(buffer, audio, RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class SegmentationApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.app = create_app(Settings(data_dir=self.data))
        self.addCleanup(self.app.state.task_manager.shutdown)
        self.client = TestClient(self.app)
        self.episode = self.client.post("/api/v1/episodes", json={"title": "E", "profile_id": PROFILE}).json()["id"]
        self.seg_url = f"/api/v1/episodes/{self.episode}/voice-off/segmentation"

    def upload(self, content: bytes) -> None:
        response = self.client.post(
            f"/api/v1/episodes/{self.episode}/media/voice-off",
            files={"file": ("voix.wav", io.BytesIO(content), "audio/wav")},
        )
        self.assertEqual(response.status_code, 201, response.text)

    def wait(self, task_id: str) -> dict:
        for _ in range(100):
            task = self.client.get(f"/api/v1/tasks/{task_id}").json()
            if task["status"] in ("succeeded", "failed"):
                return task
            time.sleep(0.05)
        self.fail("La tâche ne se termine pas.")

    def test_segmentation_with_default_threshold(self) -> None:
        content = speech_marker_speech_wav()
        self.upload(content)
        source = self.data / "episodes" / self.episode / "source" / "voice_off.wav"
        before = hashlib.sha256(source.read_bytes()).hexdigest()

        response = self.client.post(self.seg_url)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "queued")

        task = self.wait(response.json()["id"])
        self.assertEqual(task["status"], "succeeded", task)
        self.assertEqual(task["progress"], 1.0)
        result = task["result"]
        self.assertEqual(result["threshold_dbfs"], -40.0)
        self.assertEqual(len(result["segments"]), 2)
        self.assertEqual(result["marker_silences_ms"], [21000])
        self.assertEqual(result["removed_marker_duration_ms"], 21000)
        self.assertAlmostEqual(result["cleaned_duration_ms"], 2000, delta=20)
        self.assertEqual(result["segments"][0]["start_ms"], 0)
        cleaned = self.data / "episodes" / self.episode / "work" / "voice_off_clean.wav"
        self.assertTrue(cleaned.is_file())
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
        self.assertNotIn(str(self.data), str(task))

    def test_short_pause_is_not_a_marker(self) -> None:
        self.upload(speech_marker_speech_wav(marker_s=19.0))
        task = self.wait(self.client.post(self.seg_url).json()["id"])
        self.assertEqual(task["status"], "succeeded")
        self.assertEqual(len(task["result"]["segments"]), 1)
        self.assertEqual(task["result"]["marker_silences_ms"], [])

    def test_custom_threshold_is_used(self) -> None:
        self.upload(speech_marker_speech_wav())
        response = self.client.post(self.seg_url, json={"silence_threshold_dbfs": -50})
        self.assertEqual(self.wait(response.json()["id"])["result"]["threshold_dbfs"], -50)

    def test_invalid_threshold_returns_400(self) -> None:
        self.upload(speech_marker_speech_wav())
        for value in (0, 5, -200):
            response = self.client.post(self.seg_url, json={"silence_threshold_dbfs": value})
            self.assertEqual(response.status_code, 400, value)
            self.assertEqual(response.json()["error"]["code"], "invalid_threshold")
        self.assertEqual(self.client.post(self.seg_url, json={"silence_threshold_dbfs": "x"}).status_code, 422)

    def test_requires_imported_voice_off(self) -> None:
        response = self.client.post(self.seg_url)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "voice_off_missing")

    def test_unknown_episode_and_task(self) -> None:
        self.assertEqual(self.client.post("/api/v1/episodes/inconnu/voice-off/segmentation").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/tasks/inconnue").status_code, 404)

    def test_undecodable_audio_fails_cleanly(self) -> None:
        self.upload(b"RIFF\x24\x00\x00\x00WAVE" + b"\x01" * 200)
        task = self.wait(self.client.post(self.seg_url).json()["id"])
        self.assertEqual(task["status"], "failed")
        self.assertIn(task["error"]["code"], ("audio_unreadable", "segmentation_failed"))
        self.assertNotIn(str(self.data), str(task))


if __name__ == "__main__":
    unittest.main()
