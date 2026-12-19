"""Tests du mixeur DSP : gains, ducking, durées, formats et limites.

Chaque test vérifie des mesures réelles sur le WAV produit (RMS par fenêtre),
pas seulement des métadonnées.
"""

import io
import unittest
from pathlib import Path
import tempfile

import numpy as np
import soundfile as sf

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.timeline import SegmentKind, TimelinePlan, TimelineSegment
from autopodcast.infrastructure.audio.audio_analysis import measure_rms_dbfs
from autopodcast.infrastructure.audio.mixer import (
    MissingSourceError,
    RenderSources,
    TimelineRenderer,
    song_envelope_points,
)

RATE = 48_000


def tone(path: Path, freq: float, duration_s: float, amplitude: float = 0.5) -> Path:
    time = np.arange(int(RATE * duration_s)) / RATE
    signal = (amplitude * np.sin(2 * np.pi * freq * time)).astype("float32")
    sf.write(path, signal, RATE, subtype="FLOAT")
    return path


def rms_window(data: np.ndarray, start_ms: float, end_ms: float) -> float:
    start = int(start_ms * RATE / 1000)
    end = int(end_ms * RATE / 1000)
    if end <= start:
        return 0.0
    return float(np.sqrt(np.mean(data[start:end] ** 2)))


class MixerRenderingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.sources = RenderSources(
            jingle_in=tone(self.tmp / "jingle_in.wav", 300, 4),
            jingle_out=tone(self.tmp / "jingle_out.wav", 350, 4),
            bed=tone(self.tmp / "bed.wav", 220, 40, amplitude=0.3),
            voice_clean=tone(self.tmp / "voice.wav", 500, 22, amplitude=0.6),
            songs=(tone(self.tmp / "song.wav", 440, 45),),
        )
        self.settings = MontageSettings(
            sample_rate=RATE, output_format="wav_float",
            song_entry_delay_s=1.0, bed_lead_in_s=2.0, duck_attack_s=0.5, duck_release_s=1.5,
        )

    def _plan(self) -> TimelinePlan:
        voice = TimelineSegment(kind=SegmentKind.VOICE, start_ms=4_000, end_ms=16_000,
                                label="Voix 1", source_start_ms=0, source_end_ms=12_000)
        song = TimelineSegment(kind=SegmentKind.SONG, start_ms=5_000, end_ms=50_000,
                               label="Chant 1", source_end_ms=45_000,
                               duck_gain_db=-12.0, duck_intervals_ms=((5_000, 16_000), (46_000, 50_000)))
        bed = TimelineSegment(kind=SegmentKind.BED, start_ms=2_000, end_ms=5_000,
                              label="Fond dédié", gain_db=self.settings.bed_attenuation_db,
                              source_end_ms=3_000)
        return TimelinePlan(profile_id="alternance-voix-chants",
                            segments=(bed, voice, song), total_duration_ms=50_000)

    def test_render_produces_expected_duration_and_channels(self) -> None:
        plan = self._plan()
        renderer = TimelineRenderer(plan, self.sources, self.settings)
        result = renderer.render(self.tmp / "out.wav")
        self.assertEqual(result["duration_ms"], 50_000)
        self.assertEqual(result["sample_rate"], RATE)
        self.assertEqual(result["channels"], 2)
        data, rate = sf.read(self.tmp / "out.wav", dtype="float64", always_2d=True)
        self.assertEqual(rate, RATE)
        self.assertEqual(data.shape[0], int(50_000 * RATE / 1000))
        self.assertEqual(data.shape[1], 2)

    def test_song_is_ducked_under_voice_and_full_alone(self) -> None:
        plan = self._plan()
        renderer = TimelineRenderer(plan, self.sources, self.settings)
        renderer.render(self.tmp / "out.wav")
        data, _ = sf.read(self.tmp / "out.wav", dtype="float64", always_2d=True)
        # Sous la voix : voix (0.6/√2) + chant atténué (-12 dB → 0.251).
        expected_duck = np.sqrt((0.6 / np.sqrt(2)) ** 2 + (0.5 / np.sqrt(2) * 10 ** (-12 / 20)) ** 2)
        self.assertAlmostEqual(rms_window(data, 7_000, 12_000), expected_duck, delta=0.01)
        # Chant seul : niveau nominal.
        self.assertAlmostEqual(rms_window(data, 30_000, 40_000), 0.5 / np.sqrt(2), delta=0.01)

    def test_bed_gain_is_attenuated(self) -> None:
        plan = self._plan()
        renderer = TimelineRenderer(plan, self.sources, self.settings)
        renderer.render(self.tmp / "out.wav")
        data, _ = sf.read(self.tmp / "out.wav", dtype="float64", always_2d=True)
        expected = 0.3 / np.sqrt(2) * 10 ** (self.settings.bed_attenuation_db / 20)
        self.assertAlmostEqual(rms_window(data, 2_500, 3_500), expected, delta=0.005)

    def test_output_respects_requested_subtype(self) -> None:
        for output_format, expected_subtype in (("wav_16", "PCM_16"), ("wav_24", "PCM_24"), ("wav_float", "FLOAT")):
            settings = replace_settings(self.settings, output_format=output_format)
            renderer = TimelineRenderer(self._plan(), self.sources, settings)
            result = renderer.render(self.tmp / f"out_{output_format}.wav")
            info = sf.info(self.tmp / f"out_{output_format}.wav")
            self.assertEqual(info.subtype, expected_subtype)
            self.assertGreater(result["size_bytes"], 0)

    def test_progress_is_reported_per_block(self) -> None:
        plan = self._plan()
        renderer = TimelineRenderer(plan, self.sources, self.settings)
        calls: list[tuple[float, str]] = []
        renderer.render(self.tmp / "out.wav", progress=lambda p, m: calls.append((p, m)))
        self.assertGreaterEqual(len(calls), 50)
        self.assertEqual(calls[-1][0], 1.0)
        self.assertTrue(all(message for _, message in calls))

    def test_missing_source_raises_clean_error(self) -> None:
        plan = self._plan()
        renderer = TimelineRenderer(plan, RenderSources(voice_clean=self.sources.voice_clean), self.settings)
        with self.assertRaises(MissingSourceError):
            renderer.render(self.tmp / "out.wav")

    def test_source_shorter_than_segment_is_padded_with_silence(self) -> None:
        # Fond dédié de 1 s pour un segment de 3 s : le rendu ne plante pas.
        sources = replace_sources(self.sources, bed=tone(self.tmp / "short_bed.wav", 220, 1, amplitude=0.3))
        renderer = TimelineRenderer(self._plan(), sources, self.settings)
        result = renderer.render(self.tmp / "out.wav")
        self.assertEqual(result["duration_ms"], 50_000)
        data, _ = sf.read(self.tmp / "out.wav", dtype="float64", always_2d=True)
        # Le chant (45 s) reste entier : aucune perte de contenu ailleurs.
        self.assertAlmostEqual(rms_window(data, 30_000, 40_000), 0.5 / np.sqrt(2), delta=0.01)

    def test_sample_rate_mismatch_is_rejected(self) -> None:
        other = self.tmp / "wrong_rate.wav"
        sf.write(other, np.zeros(1000, dtype="float32"), 44_100, subtype="FLOAT")
        sources = replace_sources(self.sources, voice_clean=other)
        renderer = TimelineRenderer(self._plan(), sources, self.settings)
        with self.assertRaises(ValueError):
            renderer.render(self.tmp / "out.wav")


class SongEnvelopeTests(unittest.TestCase):
    def _song(self, duck_intervals) -> TimelineSegment:
        return TimelineSegment(
            kind=SegmentKind.SONG, start_ms=0, end_ms=45_000, label="Chant 1",
            duck_gain_db=-12.0, duck_intervals_ms=tuple(duck_intervals),
        )

    def test_envelope_starts_at_zero_and_reaches_duck(self) -> None:
        from autopodcast.infrastructure.audio.mixer import _interpolate

        settings = MontageSettings(duck_attack_s=0.5)
        segment = self._song(((0, 20_000),))
        points = song_envelope_points(segment, settings)
        self.assertEqual(points[0], (0.0, 0.0))
        # En plein dans l'intervalle ducké : niveau atténué (-12 dB).
        duck = 10 ** (-12 / 20)
        self.assertAlmostEqual(_interpolate(points, 10_000), duck, places=4)

    def test_envelope_returns_to_full_after_voice(self) -> None:
        from autopodcast.infrastructure.audio.mixer import _interpolate

        settings = MontageSettings(duck_release_s=1.0)
        segment = self._song(((5_000, 20_000),))
        points = song_envelope_points(segment, settings)
        # Après le relâchement (20 s + 1 s), le chant est au niveau nominal.
        self.assertAlmostEqual(_interpolate(points, 35_000), 1.0, places=4)

    def test_adaptive_envelope_uses_a_different_gain_for_each_voice(self) -> None:
        from autopodcast.infrastructure.audio.mixer import _interpolate

        settings = MontageSettings(duck_attack_s=0.5, duck_release_s=1.0)
        segment = TimelineSegment(
            kind=SegmentKind.SONG,
            start_ms=0,
            end_ms=45_000,
            label="Chant adaptatif",
            duck_gain_db=-18.0,
            duck_intervals_ms=((5_000, 15_000), (25_000, 35_000)),
            duck_gain_intervals_db=((5_000, 15_000, -6.0), (25_000, 35_000, -18.0)),
        )
        points = song_envelope_points(segment, settings)
        self.assertAlmostEqual(_interpolate(points, 10_000), 10 ** (-6.0 / 20.0), places=4)
        self.assertAlmostEqual(_interpolate(points, 30_000), 10 ** (-18.0 / 20.0), places=4)
        self.assertAlmostEqual(_interpolate(points, 20_000), 1.0, places=4)

    def test_no_duck_means_full_level(self) -> None:
        from autopodcast.infrastructure.audio.mixer import _interpolate

        settings = MontageSettings()
        segment = self._song(())
        points = song_envelope_points(segment, settings)
        self.assertAlmostEqual(_interpolate(points, 20_000), 1.0, places=6)

    def test_attack_and_release_are_smooth_and_gradual(self) -> None:
        from autopodcast.infrastructure.audio.mixer import _interpolate, _smooth_interpolate_envelope

        settings = MontageSettings(duck_attack_s=0.6, duck_release_s=1.8)
        segment = self._song(((0, 20_000),))
        points = song_envelope_points(segment, settings)
        duck = 10 ** (-12.0 / 20.0)
        self.assertEqual(points[0], (0.0, 0.0))
        self.assertEqual(points[1][0], 600.0)
        self.assertAlmostEqual(points[1][1], duck, places=6)
        # À mi-attaque, smoothstep atteint la moitié de l'amplitude cible.
        self.assertAlmostEqual(_interpolate(points, 300.0), duck / 2.0, places=5)
        rendered_curve = _smooth_interpolate_envelope(
            np.asarray([0.0, 300.0, 600.0]), [(0.0, 0.0), (600.0, 1.0)]
        )
        np.testing.assert_allclose(rendered_curve, [0.0, 0.5, 1.0], atol=1e-7)



def replace_settings(settings: MontageSettings, **kwargs) -> MontageSettings:
    from dataclasses import replace

    return replace(settings, **kwargs)


def replace_sources(sources: RenderSources, **kwargs) -> RenderSources:
    from dataclasses import replace

    return replace(sources, **kwargs)


class AudioRmsMeasurementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def test_measures_source_level_and_selected_voice_range(self) -> None:
        quiet = tone(self.tmp / "quiet.wav", 440, 4, amplitude=0.05)
        loud = tone(self.tmp / "loud.wav", 440, 4, amplitude=0.5)
        quiet_rms = measure_rms_dbfs(quiet)
        loud_rms = measure_rms_dbfs(loud)
        self.assertAlmostEqual(loud_rms - quiet_rms, 20.0, delta=0.1)

        selected = measure_rms_dbfs(loud, 1_000, 3_000)
        self.assertAlmostEqual(selected, loud_rms, delta=0.1)


if __name__ == "__main__":
    unittest.main()
