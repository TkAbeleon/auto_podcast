"""Tests du flux complet de montage via l'API : analyse, segmentation,
génération (timeline + rendu), réglages, cycle de vie des épisodes.

Les fichiers audio sont synthétiques mais les traitements sont réels :
décodage, segmentation DSP, planification et mixage par blocs.
"""

import io
import time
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


def wav_bytes(duration_s: float, freq: float = 440.0) -> bytes:
    time = np.arange(int(RATE * duration_s)) / RATE
    signal = (0.4 * np.sin(2 * np.pi * freq * time)).astype("float32")
    buffer = io.BytesIO()
    sf.write(buffer, signal, RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def voice_three_segments() -> bytes:
    """Trois interventions séparées par des marqueurs de 21 secondes."""
    tone = (0.4 * np.sin(2 * np.pi * 220 * np.arange(RATE * 6) / RATE)).astype("float32")
    tone2 = (0.4 * np.sin(2 * np.pi * 330 * np.arange(RATE * 8) / RATE)).astype("float32")
    tone3 = (0.4 * np.sin(2 * np.pi * 196 * np.arange(RATE * 5) / RATE)).astype("float32")
    silence = np.zeros(int(21 * RATE), dtype="float32")
    audio = np.concatenate([tone, silence, tone2, silence, tone3])
    buffer = io.BytesIO()
    sf.write(buffer, audio, RATE, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class MontageFlowApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.app = create_app(Settings(data_dir=self.data))
        self.addCleanup(self.app.state.task_manager.shutdown)
        self.client = TestClient(self.app)
        self.episode = self.client.post(
            "/api/v1/episodes", json={"title": "Flux", "profile_id": PROFILE}
        ).json()["id"]

    def upload(self, role: str, content: bytes) -> dict:
        response = self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": (f"{role}.wav", io.BytesIO(content), "audio/wav")},
            data={"role": role},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def prepare_full_episode(self) -> None:
        self.upload("voice_off", voice_three_segments())
        self.upload("opening_jingle", wav_bytes(4.0, 300))
        self.upload("ending_jingle", wav_bytes(4.0, 350))
        self.upload("song", wav_bytes(45.0, 440))
        self.upload("song", wav_bytes(40.0, 523))
        self.upload("dedicated_bed", wav_bytes(90.0, 220))

    def wait_task(self, task_id: str) -> dict:
        for _ in range(400):
            task = self.client.get(f"/api/v1/tasks/{task_id}").json()
            if task["status"] in ("succeeded", "failed"):
                return task
            time.sleep(0.02)
        self.fail("La tâche ne se termine pas.")

    # ------------------------------------------------------------------ cycle

    def test_full_flow_analysis_segmentation_montage_audio(self) -> None:
        self.prepare_full_episode()

        # Analyse réelle des médias.
        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/analysis").json()["id"])
        self.assertEqual(task["status"], "succeeded", task)
        self.assertTrue(task["result"]["all_readable"])
        durations = {}
        for item in task["result"]["items"]:
            durations.setdefault(item["role"], []).append(item["duration_ms"])
        self.assertAlmostEqual(durations["song"][0], 45_000, delta=50)
        self.assertAlmostEqual(durations["song"][1], 40_000, delta=50)
        self.assertEqual(self.client.get(f"/api/v1/episodes/{self.episode}").json()["status"],
                         "ready_to_check")
        report = self.client.get(f"/api/v1/episodes/{self.episode}/analysis").json()
        self.assertEqual(len(report["items"]), 6)
        self.assertTrue(report["all_readable"])

        # Montage complet (segmentation inline + timeline + rendu).
        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"])
        self.assertEqual(task["status"], "succeeded", task)
        result = task["result"]
        self.assertTrue(result["rendered"], result)
        self.assertEqual(result["status"], "completed")
        for check in result["validation"]:
            self.assertNotEqual(check["state"], "blocked", check["check_id"])
            if check["check_id"] != "duration_target":
                # Durée cible : plage 1 h 25–1 h 30 inatteignable avec des
                # fichiers d'essai → avertissement attendu, jamais bloquant.
                self.assertEqual(check["state"], "pass", check["check_id"])

        # Statut terminal et artefacts.
        episode = self.client.get(f"/api/v1/episodes/{self.episode}").json()
        self.assertEqual(episode["status"], "completed")
        status = self.client.get(f"/api/v1/episodes/{self.episode}/montage").json()
        self.assertTrue(status["has_timeline"])
        self.assertTrue(status["has_render"])
        self.assertEqual(status["render"]["duration_ms"], result["output"]["duration_ms"])

        # Timeline consultable : génériques, voix, chants, fond.
        timeline = self.client.get(f"/api/v1/episodes/{self.episode}/timeline").json()
        kinds = {segment["kind"] for segment in timeline["segments"]}
        self.assertEqual(kinds, {"jingle_in", "jingle_out", "voice", "song", "bed"})
        self.assertFalse(timeline["has_blocking_conflicts"])
        self.assertEqual(len([s for s in timeline["segments"] if s["kind"] == "voice"]), 3)

        # Écoute du rendu : réponse complète et plage (206).
        audio = self.client.get(f"/api/v1/episodes/{self.episode}/audio/montage")
        self.assertEqual(audio.status_code, 200)
        self.assertTrue(audio.headers["content-type"].startswith("audio/wav"))
        self.assertEqual(int(audio.headers["content-length"]), result["output"]["size_bytes"])
        ranged = self.client.get(f"/api/v1/episodes/{self.episode}/audio/montage",
                                 headers={"Range": "bytes=0-1023"})
        self.assertEqual(ranged.status_code, 206)
        self.assertEqual(ranged.headers["content-range"], f"bytes 0-1023/{result['output']['size_bytes']}")
        invalid = self.client.get(f"/api/v1/episodes/{self.episode}/audio/montage",
                                  headers={"Range": f"bytes={result['output']['size_bytes'] + 10}-"})
        self.assertEqual(invalid.status_code, 416)

        # Voix nettoyée disponible (marqueurs retirés).
        cleaned = self.client.get(f"/api/v1/episodes/{self.episode}/audio/voice-off-clean")
        self.assertEqual(cleaned.status_code, 200)
        self.assertIn("audio/wav", cleaned.headers["content-type"])

    def test_short_dedicated_bed_is_duplicated_and_render_succeeds(self) -> None:
        # Fond de 4 s pour des voix de 6, 8 et 5 s : il est répété (bord à bord) pour
        # couvrir intégralement la première et la dernière voix, sans blocage.
        self.upload("voice_off", voice_three_segments())
        self.upload("opening_jingle", wav_bytes(4.0, 300))
        self.upload("ending_jingle", wav_bytes(4.0, 350))
        self.upload("song", wav_bytes(45.0, 440))
        self.upload("song", wav_bytes(40.0, 523))
        self.upload("dedicated_bed", wav_bytes(4.0, 220))

        task = self.wait_task(
            self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"]
        )
        self.assertEqual(task["status"], "succeeded", task)
        self.assertTrue(task["result"]["rendered"], task["result"])
        states = {c["check_id"]: c["state"] for c in task["result"]["validation"]}
        self.assertEqual(states["bed_coverage"], "pass")
        self.assertEqual(states["bed_duplication"], "pass")
        self.assertEqual(states["boundary_voice_bed"], "pass")

        timeline = self.client.get(f"/api/v1/episodes/{self.episode}/timeline").json()
        beds = [s for s in timeline["segments"] if s["kind"] == "bed"]
        self.assertTrue(any("répétition" in s["label"] for s in beds))
        self.assertTrue(all(s["duration_ms"] <= 4000 for s in beds))
        ordered = sorted(beds, key=lambda s: s["start_ms"])
        for previous, current in zip(ordered, ordered[1:]):
            self.assertGreaterEqual(current["start_ms"], previous["end_ms"])

    def test_montage_requires_voice_off(self) -> None:
        response = self.client.post(f"/api/v1/episodes/{self.episode}/montage")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "voice_off_missing")

    def test_conflicting_song_count_blocks_render(self) -> None:
        # 2 voix segmentées mais 2 chants : chaque chant exige une voix suivante.
        tone = (0.4 * np.sin(2 * np.pi * 220 * np.arange(RATE * 6) / RATE)).astype("float32")
        silence = np.zeros(int(21 * RATE), dtype="float32")
        audio = np.concatenate([tone, silence, tone])
        buffer = io.BytesIO()
        sf.write(buffer, audio, RATE, format="WAV", subtype="PCM_16")
        self.upload("voice_off", buffer.getvalue())
        self.upload("opening_jingle", wav_bytes(3.0, 300))
        self.upload("ending_jingle", wav_bytes(3.0, 350))
        self.upload("song", wav_bytes(45.0, 440))
        self.upload("song", wav_bytes(40.0, 523))
        self.upload("dedicated_bed", wav_bytes(80.0, 220))

        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"])
        self.assertEqual(task["status"], "succeeded")
        result = task["result"]
        self.assertFalse(result["rendered"])
        self.assertEqual(result["status"], "conflict_detected")
        blocked = [c for c in result["validation"] if c["state"] == "blocked"]
        self.assertTrue(any(c["check_id"] == "song_count" for c in blocked))
        episode = self.client.get(f"/api/v1/episodes/{self.episode}").json()
        self.assertEqual(episode["status"], "conflict_detected")
        timeline = self.client.get(f"/api/v1/episodes/{self.episode}/timeline").json()
        self.assertTrue(timeline["has_blocking_conflicts"])
        no_audio = self.client.get(f"/api/v1/episodes/{self.episode}/audio/montage")
        self.assertEqual(no_audio.status_code, 404)

    def test_settings_roundtrip_and_validation(self) -> None:
        response = self.client.put(f"/api/v1/episodes/{self.episode}/settings",
                                   json={"song_entry_delay_s": 25.0, "bed_lead_in_s": 3.0})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["song_entry_delay_s"], 25.0)
        # Marge du fond dédié : au plus 5 secondes (règle du profil).
        refused = self.client.put(f"/api/v1/episodes/{self.episode}/settings",
                                  json={"bed_lead_in_s": 12.0})
        self.assertEqual(refused.status_code, 400)
        self.assertEqual(refused.json()["error"]["code"], "invalid_settings")
        # Champs inconnus : 422.
        unknown = self.client.put(f"/api/v1/episodes/{self.episode}/settings",
                                  json={"inconnu": 1})
        self.assertEqual(unknown.status_code, 422)

    def test_episode_rename_and_delete(self) -> None:
        renamed = self.client.patch(f"/api/v1/episodes/{self.episode}", json={"title": "Nouveau titre"})
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.json()["title"], "Nouveau titre")
        bad = self.client.patch(f"/api/v1/episodes/{self.episode}", json={"title": "   "})
        self.assertEqual(bad.status_code, 400)
        self.upload("voice_off", wav_bytes(6))
        deleted = self.client.delete(f"/api/v1/episodes/{self.episode}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"/api/v1/episodes/{self.episode}").status_code, 404)
        episode_dir = self.data / "episodes" / self.episode
        self.assertFalse(episode_dir.exists())

    def test_analysis_reports_unreadable_file(self) -> None:
        # Signature WAV valide mais contenu indécodable.
        broken = b"RIFF\x24\x00\x00\x00WAVE" + b"\x01" * 200
        response = self.client.post(
            f"/api/v1/episodes/{self.episode}/media",
            files={"file": ("broken.wav", io.BytesIO(broken), "audio/wav")},
            data={"role": "opening_jingle"},
        )
        self.assertEqual(response.status_code, 201)  # la signature passe
        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/analysis").json()["id"])
        self.assertEqual(task["status"], "succeeded")
        self.assertFalse(task["result"]["all_readable"])
        items = task["result"]["items"]
        self.assertTrue(all(item["error"] is None for item in items if item["role"] != "opening_jingle"))
        failed_item = next(item for item in items if item["role"] == "opening_jingle")
        self.assertEqual(failed_item["error"], "audio_unreadable")
        self.assertEqual(self.client.get(f"/api/v1/episodes/{self.episode}").json()["status"], "failed")

    def test_episode_tasks_listing(self) -> None:
        self.upload("voice_off", wav_bytes(6))
        task = self.client.post(f"/api/v1/episodes/{self.episode}/analysis").json()
        self.wait_task(task["id"])
        listing = self.client.get(f"/api/v1/episodes/{self.episode}/tasks").json()
        self.assertEqual([t["id"] for t in listing], [task["id"]])
        self.assertIn("progress", listing[0])
        self.assertIn("message", listing[0])

    def test_ducking_uses_measured_voice_and_song_source_levels(self) -> None:
        low_voice = (0.1 * np.sin(2 * np.pi * 220 * np.arange(RATE * 60) / RATE)).astype("float32")
        next_voice = (0.4 * np.sin(2 * np.pi * 330 * np.arange(RATE * 60) / RATE)).astype("float32")
        silence = np.zeros(int(21 * RATE), dtype="float32")
        source = io.BytesIO()
        sf.write(
            source, np.concatenate([low_voice, silence, next_voice]),
            RATE, format="WAV", subtype="PCM_16",
        )
        self.upload("voice_off", source.getvalue())
        self.upload("opening_jingle", wav_bytes(3.0, 300))
        self.upload("ending_jingle", wav_bytes(3.0, 350))
        self.upload("song", wav_bytes(50.0, 440))
        self.upload("dedicated_bed", wav_bytes(4.0, 220))
        self.client.put(
            f"/api/v1/episodes/{self.episode}/settings",
            json={"target_duration_min_s": 0.0, "target_duration_max_s": 0.0, "target_duration_ideal_s": 0.0},
        )

        task = self.wait_task(
            self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"]
        )
        self.assertEqual(task["status"], "succeeded", task)
        self.assertTrue(task["result"]["rendered"], task["result"])

        timeline = self.client.get(f"/api/v1/episodes/{self.episode}/timeline").json()
        song = next(item for item in timeline["segments"] if item["kind"] == "song")
        self.assertEqual(len(song["duck_gain_intervals_db"]), 1)
        # Le chant est environ 12 dB au-dessus de la première voix.
        # Avec la marge cible par défaut de 18 dB, le gain attendu est
        # voice_rms - marge - song_rms, soit environ −30 dB.
        adaptive_gain = song["duck_gain_intervals_db"][0][2]
        self.assertAlmostEqual(adaptive_gain, -30.0, delta=0.5)

    def test_sessions_profile_creates_one_numbered_podcast_per_seven_second_marker(self) -> None:
        self.episode = self.client.post(
            "/api/v1/episodes", json={"title": "Sessions", "profile_id": "sessions-voix-off"}
        ).json()["id"]
        tone_a = (0.4 * np.sin(2 * np.pi * 220 * np.arange(RATE * 6) / RATE)).astype("float32")
        tone_b = (0.35 * np.sin(2 * np.pi * 330 * np.arange(RATE * 8) / RATE)).astype("float32")
        silence = np.zeros(int(7.2 * RATE), dtype="float32")
        voice = io.BytesIO()
        sf.write(voice, np.concatenate([tone_a, silence, tone_b]), RATE, format="WAV", subtype="PCM_16")
        self.upload("voice_off", voice.getvalue())
        self.upload("opening_jingle", wav_bytes(2.0, 300))
        self.upload("ending_jingle", wav_bytes(3.0, 350))

        task = self.wait_task(self.client.post(f"/api/v1/episodes/{self.episode}/montage").json()["id"])
        self.assertEqual(task["status"], "succeeded", task)
        result = task["result"]
        self.assertTrue(result["rendered"], result)
        self.assertEqual(result["output_count"], 2)
        self.assertEqual([item["filename"] for item in result["outputs"]], ["voice_off_1.wav", "voice_off_2.wav"])
        self.assertEqual([item["duration_ms"] for item in result["outputs"]], [11_000, 13_000])

        for item in result["outputs"]:
            audio = self.client.get(
                f"/api/v1/episodes/{self.episode}/audio/outputs/{item['filename']}"
            )
            self.assertEqual(audio.status_code, 200)
            self.assertTrue(audio.headers["content-type"].startswith("audio/wav"))
            self.assertGreater(len(audio.content), 1000)

    def test_profile_detail_endpoint(self) -> None:
        detail = self.client.get("/api/v1/profiles/alternance-voix-chants").json()
        self.assertEqual(detail["id"], PROFILE)
        roles = {media["role"] for media in detail["expected_media"]}
        self.assertEqual(roles, {"voice_off", "opening_jingle", "ending_jingle", "song", "dedicated_bed"})
        self.assertTrue(detail["constraints"])
        missing = self.client.get("/api/v1/profiles/inconnu")
        self.assertEqual(missing.status_code, 404)


if __name__ == "__main__":
    unittest.main()
