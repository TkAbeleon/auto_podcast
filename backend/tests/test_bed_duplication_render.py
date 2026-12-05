"""Validateur (fautes injectées) et rendu réel du fond dédié dupliqué."""

from pathlib import Path
import tempfile
import unittest

import numpy as np
import soundfile as sf

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.planning import check_timeline_constraints
from autopodcast.domain.timeline import CheckState, SegmentKind, TimelinePlan, TimelineSegment
from autopodcast.infrastructure.audio.mixer import RenderSources, TimelineRenderer

RATE = 48_000


def seg(kind, start, end, label="x", **kw):
    return TimelineSegment(kind, start, end, label, source_end_ms=end - start, **kw)


def states(segments, **kw):
    return {c.check_id: c.state for c in check_timeline_constraints(segments, **kw)}


def base():
    return [
        seg(SegmentKind.BED, 0, 70_000, "Fond dédié"),
        seg(SegmentKind.VOICE, 5_000, 65_000, "Voix 1"),
        seg(SegmentKind.SONG, 20_000, 140_000, "Chant 1"),
        seg(SegmentKind.BED, 100_000, 150_000, "Fond dédié"),
        seg(SegmentKind.VOICE, 95_000, 145_000, "Voix 2"),
    ]


class ValidatorNewChecksTests(unittest.TestCase):
    def test_detects_song_entry_delay_violation(self) -> None:
        self.assertEqual(states(base(), song_entry_delay_ms=20_000)["song_entry_delay"], CheckState.BLOCKED)
        self.assertEqual(states(base(), song_entry_delay_ms=15_000)["song_entry_delay"], CheckState.PASS)

    def test_detects_overlapping_bed_pieces(self) -> None:
        segments = base() + [seg(SegmentKind.BED, 60_000, 90_000, "Fond dédié (répétition 2)")]
        self.assertEqual(states(segments)["bed_no_overlap"], CheckState.BLOCKED)

    def test_detects_bed_doubling_a_song_under_intermediate_voice(self) -> None:
        segments = [
            seg(SegmentKind.BED, 0, 70_000), seg(SegmentKind.VOICE, 5_000, 65_000, "V1"),
            seg(SegmentKind.SONG, 66_000, 200_000, "C1"),
            seg(SegmentKind.VOICE, 100_000, 150_000, "V2"),
            seg(SegmentKind.BED, 100_000, 150_000),          # sous V2 (intermédiaire) avec C1
            seg(SegmentKind.VOICE, 230_000, 260_000, "V3"), seg(SegmentKind.BED, 225_000, 265_000),
        ]
        self.assertEqual(states(segments)["bed_song_exclusivity"], CheckState.BLOCKED)

    def test_detects_stretched_or_oversized_bed_piece(self) -> None:
        segments = base()
        self.assertEqual(states(segments, bed_source_ms=70_000)["bed_duplication"], CheckState.PASS)
        self.assertEqual(states(segments, bed_source_ms=60_000)["bed_duplication"], CheckState.BLOCKED)


class BedRenderTests(unittest.TestCase):
    def test_duplicated_bed_keeps_gain_and_never_sums_at_joints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bed.wav"
            sf.write(str(source), np.full(RATE * 4, 0.5, dtype="float32"), RATE, subtype="FLOAT")
            settings = MontageSettings(bed_attenuation_db=-6.0)
            gain = 10 ** (-6.0 / 20)
            plan = TimelinePlan("alternance-voix-chants", segments=(
                TimelineSegment(SegmentKind.BED, 0, 4_000, "Fond dédié", gain_db=-6.0, source_end_ms=4_000),
                TimelineSegment(SegmentKind.BED, 4_000, 8_000, "Fond dédié (répétition 2)", gain_db=-6.0,
                                source_end_ms=4_000),
                TimelineSegment(SegmentKind.BED, 8_000, 9_500, "Fond dédié (répétition 3)", gain_db=-6.0,
                                source_end_ms=1_500),
            ))
            output = Path(tmp) / "out.wav"
            result = TimelineRenderer(plan, RenderSources(bed=source), settings).render(output)
            data, rate = sf.read(str(output), always_2d=True)
        self.assertEqual(result["duration_ms"], 9_500)
        expected = 0.5 * gain
        for second in (2.0, 6.0, 9.0):                         # milieu de chaque portion
            self.assertAlmostEqual(float(data[int(second * rate), 0]), expected, places=3)
        self.assertLessEqual(float(np.max(np.abs(data))), expected + 1e-3)   # jamais de gain cumulé
        joint = data[int(3.99 * rate): int(4.01 * rate), 0]
        self.assertGreater(float(np.mean(joint)), 0.5 * expected)  # raccord court, pas de coupure audible


if __name__ == "__main__":
    unittest.main()
