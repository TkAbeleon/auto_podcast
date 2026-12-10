"""Tests d'intégration du détecteur de silences-marqueurs."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from autopodcast.application.segment_voice_off import segment_voice_off
from autopodcast.infrastructure.audio.audio_analysis import ensure_soundfile_compatible
from autopodcast.infrastructure.audio.voice_off_segmenter import (
    SilenceMarkerSettings,
    VoiceOffAudioSegmenter,
)


SAMPLE_RATE = 8_000
SETTINGS = SilenceMarkerSettings(
    silence_threshold_dbfs=-50.0,
    frame_duration_ms=10.0,
)


def tone_block(duration_seconds: float, amplitude: float = 0.1) -> np.ndarray:
    """Produit un signal de test stable au-dessus du seuil de silence."""
    count = int(round(duration_seconds * SAMPLE_RATE))
    return np.full((count, 1), amplitude, dtype=np.float32)


def silence_block(duration_seconds: float) -> np.ndarray:
    count = int(round(duration_seconds * SAMPLE_RATE))
    return np.zeros((count, 1), dtype=np.float32)


class SilenceMarkerSettingsTests(unittest.TestCase):
    def test_silence_threshold_is_required(self) -> None:
        with self.assertRaises(TypeError):
            SilenceMarkerSettings()  # type: ignore[call-arg]

    def test_rejects_non_negative_threshold(self) -> None:
        with self.assertRaises(ValueError):
            SilenceMarkerSettings(silence_threshold_dbfs=0.0)

    def test_rejects_threshold_below_minus_120_dbfs(self) -> None:
        with self.assertRaises(ValueError):
            SilenceMarkerSettings(silence_threshold_dbfs=-121.0)


class VoiceOffAudioSegmenterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def write_source(self, name: str, samples: np.ndarray) -> Path:
        path = self.root / name
        sf.write(path, samples, SAMPLE_RATE, subtype="PCM_16")
        return path


    def test_mp3_is_decoded_by_system_ffmpeg_and_cached(self) -> None:
        source = self.root / "voice.mp3"
        source.write_bytes(b"ID3" + b"fake-mp3-data")
        calls = []

        def fake_run(command, **kwargs):
            calls.append(command)
            output = Path(command[-1])
            sf.write(output, tone_block(1.0), SAMPLE_RATE, subtype="PCM_16", format="WAV")

            class Result:
                returncode = 0
                stdout = ""
                stderr = ""

            return Result()

        with patch(
            "autopodcast.infrastructure.audio.audio_analysis.shutil.which",
            return_value="/usr/bin/ffmpeg",
        ), patch(
            "autopodcast.infrastructure.audio.audio_analysis.subprocess.run",
            side_effect=fake_run,
        ):
            decoded = ensure_soundfile_compatible(source, self.root / "work", "voice")
            self.assertEqual(decoded.suffix, ".wav")
            self.assertTrue(decoded.is_file())
            self.assertEqual(sf.info(decoded).samplerate, SAMPLE_RATE)
            self.assertEqual(sf.info(decoded).frames, SAMPLE_RATE)
            cached = ensure_soundfile_compatible(source, self.root / "work", "voice")
            self.assertEqual(cached, decoded)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][0], "/usr/bin/ffmpeg")
            self.assertIn("-map", calls[0])

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg système requis")
    def test_real_mp3_round_trip_uses_system_ffmpeg(self) -> None:
        wav = self.root / "voice_source.wav"
        mp3 = self.root / "voice_source.mp3"
        sf.write(wav, tone_block(1.0), SAMPLE_RATE, subtype="PCM_16")
        subprocess.run(
            [
                shutil.which("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "error",
                "-y", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "96k", str(mp3),
            ],
            check=True, capture_output=True,
        )
        decoded = ensure_soundfile_compatible(mp3, self.root / "work", "real_voice")
        info = sf.info(decoded)
        self.assertGreater(info.frames, 0)
        self.assertEqual(info.samplerate, SAMPLE_RATE)
        self.assertEqual(info.channels, 1)
        self.assertNotEqual(decoded, mp3)

    def test_mp3_reports_ffmpeg_stderr(self) -> None:
        source = self.root / "broken.mp3"
        source.write_bytes(b"ID3broken")

        class Result:
            returncode = 1
            stdout = ""
            stderr = "Invalid data found when processing input"

        with patch(
            "autopodcast.infrastructure.audio.audio_analysis.shutil.which",
            return_value="/usr/bin/ffmpeg",
        ), patch(
            "autopodcast.infrastructure.audio.audio_analysis.subprocess.run",
            return_value=Result(),
        ):
            with self.assertRaisesRegex(RuntimeError, "Invalid data found"):
                ensure_soundfile_compatible(source, self.root / "work", "broken")

    def test_detects_and_removes_internal_twenty_second_marker(self) -> None:
        source = self.write_source(
            "voice_source.wav",
            np.vstack(
                [
                    tone_block(1.0),
                    silence_block(20.25),
                    tone_block(1.5),
                ]
            ),
        )
        output = self.root / "clean" / "voice_clean.wav"

        result = segment_voice_off(source, output, SETTINGS)

        self.assertEqual(len(result.track.segments), 2)
        self.assertEqual(len(result.marker_silences_ms), 1)
        self.assertGreaterEqual(result.marker_silences_ms[0], 20_000)
        self.assertEqual(result.source_duration_ms, 22_750)
        self.assertEqual(result.cleaned_duration_ms, 2_500)
        self.assertEqual(result.removed_marker_duration_ms, 20_250)
        self.assertTrue(output.is_file())

        info = sf.info(output)
        self.assertEqual(info.samplerate, SAMPLE_RATE)
        self.assertEqual(info.channels, 1)
        self.assertEqual(info.frames, int(2.5 * SAMPLE_RATE))
        self.assertEqual(info.subtype, "FLOAT")

    def test_profile_02_detects_and_removes_seven_second_marker(self) -> None:
        settings = SilenceMarkerSettings(
            silence_threshold_dbfs=-50.0,
            frame_duration_ms=10.0,
            minimum_marker_duration_ms=7_000,
        )
        source = self.write_source(
            "voice_sessions.wav",
            np.vstack([tone_block(1.0), silence_block(7.2), tone_block(1.5)]),
        )
        output = self.root / "sessions_clean.wav"
        result = segment_voice_off(source, output, settings)
        self.assertEqual(len(result.track.segments), 2)
        self.assertGreaterEqual(result.marker_silences_ms[0], 7_000)
        self.assertEqual(result.cleaned_duration_ms, 2_500)
        self.assertEqual(result.track.minimum_marker_duration_ms, 7_000)

    def test_short_internal_pause_is_not_removed(self) -> None:
        source = self.write_source(
            "voice_short_pause.wav",
            np.vstack(
                [
                    tone_block(1.0),
                    silence_block(5.0),
                    tone_block(1.0),
                ]
            ),
        )
        output = self.root / "voice_short_pause_clean.wav"

        result = segment_voice_off(source, output, SETTINGS)

        self.assertEqual(len(result.track.segments), 1)
        self.assertEqual(result.marker_silences_ms, ())
        self.assertEqual(result.cleaned_duration_ms, 7_000)
        self.assertEqual(sf.info(output).frames, 7 * SAMPLE_RATE)

    def test_leading_and_trailing_silences_are_not_markers(self) -> None:
        source = self.write_source(
            "voice_edges.wav",
            np.vstack(
                [
                    silence_block(20.5),
                    tone_block(1.0),
                    silence_block(20.5),
                ]
            ),
        )
        output = self.root / "voice_edges_clean.wav"

        result = segment_voice_off(source, output, SETTINGS)

        self.assertEqual(len(result.track.segments), 1)
        self.assertEqual(result.marker_silences_ms, ())
        self.assertEqual(result.cleaned_duration_ms, 42_000)

    def test_output_must_not_overwrite_source(self) -> None:
        source = self.write_source(
            "voice_source.wav",
            np.vstack([tone_block(1.0), silence_block(20.0), tone_block(1.0)]),
        )
        segmenter = VoiceOffAudioSegmenter(SETTINGS)
        analysis = segmenter.analyze(source)

        with self.assertRaisesRegex(ValueError, "différent du fichier source"):
            segmenter.write_clean_track(source, source, analysis)

    def test_output_must_be_wav(self) -> None:
        source = self.write_source(
            "voice_source.wav",
            np.vstack([tone_block(1.0), silence_block(20.0), tone_block(1.0)]),
        )
        segmenter = VoiceOffAudioSegmenter(SETTINGS)
        analysis = segmenter.analyze(source)

        with self.assertRaisesRegex(ValueError, "format .wav"):
            segmenter.write_clean_track(
                source,
                self.root / "voice_clean.mp3",
                analysis,
            )


if __name__ == "__main__":
    unittest.main()
