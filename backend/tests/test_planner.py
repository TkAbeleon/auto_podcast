"""Tests du planificateur du profil 01 et du validateur des règles A–G.

Les règles testées proviennent du document de conception du profil :
- A : le chant N commence strictement après le début de la voix N ;
- B : la voix N se termine avant la fin du chant N ;
- C : au moins 30 secondes continues de chant sans aucune voix ;
- D : le chant N se termine avant la fin de la voix N+1 ;
- E : aucun chevauchement ni crossfade entre chants, ordre conservé ;
- F : ordre des voix conservé, voix N+1 au moins 30 s après la fin de la voix N ;
- G : le chant est atténué sous la voix (intervalles de ducking).
"""

import unittest
from dataclasses import replace

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.planning import (
    BED_MAX_MARGIN_MS,
    MIN_SONG_SOLO_MS,
    MIN_VOICE_GAP_MS,
    PlanningInputs,
    check_timeline_constraints,
    plan_alternance_timeline,
)
from autopodcast.domain.timeline import CheckState, SegmentKind, TimelineSegment


def full_inputs(
    voices=(60_000, 90_000, 45_000, 70_000),
    songs=(240_000, 180_000, 200_000),
    jingle_in=30_000, jingle_out=45_000, bed=600_000,
) -> PlanningInputs:
    return PlanningInputs(
        voice_durations_ms=tuple(voices),
        song_durations_ms=tuple(songs),
        jingle_in_ms=jingle_in, jingle_out_ms=jingle_out, bed_ms=bed,
    )


class PlannerHappyPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = plan_alternance_timeline(full_inputs(), MontageSettings())
        self.voices = [s for s in self.plan.segments if s.kind is SegmentKind.VOICE]
        self.songs = [s for s in self.plan.segments if s.kind is SegmentKind.SONG]
        self.beds = [s for s in self.plan.segments if s.kind is SegmentKind.BED]
        self.jingle_in = [s for s in self.plan.segments if s.kind is SegmentKind.JINGLE_IN]
        self.jingle_out = [s for s in self.plan.segments if s.kind is SegmentKind.JINGLE_OUT]

    def test_all_profile_rules_pass(self) -> None:
        self.assertFalse(self.plan.has_blocking_conflicts)
        states = {check.check_id: check.state for check in self.plan.checks}
        for check_id in ("voice_order", "voice_gap_30s", "song_starts_after_voice_start",
                         "voice_ends_before_song_end", "song_solo_30s",
                         "song_ends_before_next_voice_end", "no_song_overlap", "bed_margins", "song_source_integrity",
                         "boundary_voice_bed"):
            self.assertEqual(states[check_id], CheckState.PASS, check_id)

    def test_editorial_structure_is_complete(self) -> None:
        self.assertEqual(len(self.voices), 4)
        self.assertEqual(len(self.songs), 3)
        self.assertEqual(len(self.jingle_in), 1)
        self.assertEqual(len(self.jingle_out), 1)
        # La timeline démarre par le générique d'ouverture et se termine par celui de fin.
        self.assertEqual(self.jingle_in[0].start_ms, 0)
        self.assertEqual(self.jingle_out[0].end_ms, self.plan.total_duration_ms)

    def test_rule_a_song_starts_strictly_after_voice_start(self) -> None:
        for number, song in enumerate(self.songs, start=1):
            self.assertGreater(song.start_ms, self.voices[number - 1].start_ms)

    def test_rule_b_voice_ends_before_song_end(self) -> None:
        for number, song in enumerate(self.songs, start=1):
            self.assertLess(self.voices[number - 1].end_ms, song.end_ms)

    def test_rule_c_song_has_thirty_continuous_seconds_without_voice(self) -> None:
        for number, song in enumerate(self.songs, start=1):
            covered = sorted(
                (max(song.start_ms, v.start_ms), min(song.end_ms, v.end_ms))
                for v in self.voices
                if v.start_ms < song.end_ms and v.end_ms > song.start_ms
            )
            cursor = song.start_ms
            best = 0
            for start, end in covered:
                best = max(best, start - cursor)
                cursor = max(cursor, end)
            best = max(best, song.end_ms - cursor)
            self.assertGreaterEqual(best, MIN_SONG_SOLO_MS, f"chant {number}")

    def test_rule_d_song_ends_before_next_voice_end(self) -> None:
        for number, song in enumerate(self.songs, start=1):
            self.assertLess(song.end_ms, self.voices[number].end_ms, f"chant {number}")

    def test_rule_e_songs_never_overlap_and_keep_order(self) -> None:
        for previous, current in zip(self.songs, self.songs[1:]):
            self.assertLessEqual(previous.end_ms, current.start_ms)

    def test_rule_f_voice_order_and_thirty_second_gap(self) -> None:
        for previous, current in zip(self.voices, self.voices[1:]):
            self.assertGreaterEqual(current.start_ms - previous.end_ms, MIN_VOICE_GAP_MS)
            self.assertGreaterEqual(previous.end_ms, previous.start_ms)

    def test_bed_margins_respect_five_seconds(self) -> None:
        for bed in self.beds:
            companion = max(
                self.voices,
                key=lambda voice: min(bed.end_ms, voice.end_ms) - max(bed.start_ms, voice.start_ms),
            )
            self.assertGreaterEqual(bed.start_ms, companion.start_ms - BED_MAX_MARGIN_MS)
            self.assertLessEqual(bed.end_ms, companion.end_ms + BED_MAX_MARGIN_MS)

    def test_bed_explicitly_accompanies_first_and_last_voice(self) -> None:
        first, last = self.voices[0], self.voices[-1]
        # La première voix démarre sur le fond dédié (couvert dès son début).
        self.assertTrue(any(b.start_ms <= first.start_ms and b.end_ms > first.start_ms for b in self.beds))
        # La dernière voix se termine sur le fond dédié (couvert jusqu'à sa fin + marge).
        self.assertTrue(any(b.start_ms < last.end_ms and b.end_ms >= last.end_ms for b in self.beds))

    def test_adaptive_ducking_uses_each_overlapping_voice_level(self) -> None:
        inputs = full_inputs(voices=(30_000, 120_000, 60_000), songs=(100_000, 80_000))
        inputs = replace(inputs, voice_rms_dbfs=(-18.0, -27.0, -16.0), song_rms_dbfs=(-12.0, -20.0))
        plan = plan_alternance_timeline(
            inputs, MontageSettings(
                song_entry_delay_s=1.0, voice_background_margin_db=10.0,
                target_duration_min_s=0.0, target_duration_max_s=0.0, target_duration_ideal_s=0.0,
            )
        )
        self.assertFalse(plan.has_blocking_conflicts)
        song = next(s for s in plan.segments if s.kind is SegmentKind.SONG)
        gains = song.duck_gain_intervals_db
        self.assertEqual(len(gains), 2)
        self.assertAlmostEqual(gains[0][2], -16.0, places=2)
        self.assertAlmostEqual(gains[1][2], -17.0, places=2)
        self.assertAlmostEqual(song.duck_gain_db, -17.0, places=2)

    def test_extremely_loud_song_is_lowered_but_not_muted(self) -> None:
        inputs = full_inputs(voices=(30_000, 120_000, 60_000), songs=(100_000, 80_000))
        inputs = replace(
            inputs,
            voice_rms_dbfs=(-40.0, -40.0, -40.0),
            song_rms_dbfs=(-3.0, -3.0),
        )
        plan = plan_alternance_timeline(
            inputs, MontageSettings(
                voice_background_margin_db=20.0,
                target_duration_min_s=0.0, target_duration_max_s=0.0,
                target_duration_ideal_s=0.0,
            )
        )
        song = next(s for s in plan.segments if s.kind is SegmentKind.SONG)
        # Le plafond de -30 dB évite de couper entièrement le chant.
        self.assertAlmostEqual(song.duck_gain_intervals_db[0][2], -30.0, places=2)
        self.assertGreater(10 ** (song.duck_gain_intervals_db[0][2] / 20.0), 0.0)

    def test_duck_intervals_match_voice_overlaps(self) -> None:
        for number, song in enumerate(self.songs, start=1):
            expected = []
            for voice in (self.voices[number - 1], self.voices[number] if number < len(self.voices) else None):
                if voice is None:
                    continue
                start = max(song.start_ms, voice.start_ms)
                end = min(song.end_ms, voice.end_ms)
                if start < end:
                    expected.append((start, end))
            self.assertEqual(list(song.duck_intervals_ms), expected)

    def test_voice_source_positions_are_compacted_in_order(self) -> None:
        cursor = 0
        for voice in self.voices:
            self.assertEqual(voice.source_start_ms, cursor)
            self.assertEqual(voice.source_end_ms, cursor + voice.duration_ms)
            cursor += voice.duration_ms

    def test_total_duration_excludes_removed_markers(self) -> None:
        # La durée totale n'inclut aucun marqueur de 20 s : les interventions
        # sont repositionnées par le planificateur, jamais additionnées brutes.
        spoken = sum(v.duration_ms for v in self.voices)
        self.assertGreaterEqual(self.plan.total_duration_ms, spoken)

    def test_duration_warning_outside_target_range(self) -> None:
        duration_check = next(c for c in self.plan.checks if c.check_id == "duration_target")
        self.assertEqual(duration_check.state, CheckState.WARNING)  # 12 min < 1 h 25
        self.assertIn("Il manque", duration_check.detail)
        self.assertIn("chants", duration_check.detail)
        self.assertIn("intégralement", duration_check.detail)


class PlannerPlacementVariants(unittest.TestCase):
    def test_short_song_starts_after_voice_end(self) -> None:
        # Chant de 32 s : l'entrée différée (15 s) dépasserait la règle C ;
        # le chant démarre alors après la fin de la voix (option 2 de la règle A).
        inputs = full_inputs(voices=(30_000, 30_000), songs=(32_000,),
                             jingle_in=10_000, jingle_out=10_000, bed=90_000)
        plan = plan_alternance_timeline(inputs, MontageSettings())
        self.assertFalse(plan.has_blocking_conflicts)
        song = next(s for s in plan.segments if s.kind is SegmentKind.SONG)
        voice = next(s for s in plan.segments if s.kind is SegmentKind.VOICE)
        self.assertGreater(song.start_ms, voice.start_ms)
        self.assertLess(song.start_ms, song.end_ms)
        solo = song.end_ms - max(song.start_ms, voice.end_ms)
        self.assertGreaterEqual(solo, MIN_SONG_SOLO_MS)

    def test_long_song_pushes_next_voice_while_staying_valid(self) -> None:
        # Un chant de 8 minutes oblige à retarder la voix suivante (règle D),
        # sans jamais violer les règles C, D, E ou F.
        inputs = full_inputs(voices=(30_000, 30_000), songs=(480_000,),
                             jingle_in=10_000, jingle_out=10_000, bed=90_000)
        plan = plan_alternance_timeline(inputs, MontageSettings())
        self.assertFalse(plan.has_blocking_conflicts)
        voices = [s for s in plan.segments if s.kind is SegmentKind.VOICE]
        song = next(s for s in plan.segments if s.kind is SegmentKind.SONG)
        self.assertLess(song.end_ms, voices[1].end_ms)
        self.assertGreaterEqual(voices[1].start_ms - voices[0].end_ms, MIN_VOICE_GAP_MS)

    def test_two_voices_without_song_only_warns(self) -> None:
        inputs = full_inputs(voices=(30_000, 30_000), songs=(), jingle_in=10_000,
                             jingle_out=10_000, bed=90_000)
        plan = plan_alternance_timeline(inputs, MontageSettings())
        song_count = next(c for c in plan.checks if c.check_id == "song_count")
        self.assertEqual(song_count.state, CheckState.WARNING)
        self.assertFalse(plan.has_blocking_conflicts)

    def test_song_is_kept_whole_and_plays_solo_before_next_voice(self) -> None:
        inputs = full_inputs(voices=(120_000, 60_000), songs=(240_000,),
                             jingle_in=10_000, jingle_out=10_000, bed=200_000)
        plan = plan_alternance_timeline(inputs, MontageSettings(song_entry_delay_s=2.0))
        voices = [s for s in plan.segments if s.kind is SegmentKind.VOICE]
        song = next(s for s in plan.segments if s.kind is SegmentKind.SONG)
        self.assertGreater(song.start_ms, voices[0].end_ms)
        self.assertEqual(song.start_ms, voices[0].end_ms + 1)
        self.assertEqual(song.duration_ms, 240_000)
        self.assertEqual(voices[1].start_ms, song.end_ms)


class PlannerConflictTests(unittest.TestCase):
    def assert_blocked(self, plan: object, check_id: str) -> None:
        states = {c.check_id: c.state for c in plan.checks}
        self.assertEqual(states.get(check_id), CheckState.BLOCKED, check_id)
        self.assertTrue(plan.has_blocking_conflicts)
        self.assertEqual(plan.segments, ())

    def test_song_shorter_than_thirty_seconds_is_blocked(self) -> None:
        # Règle C impossible : un chant de 20 s ne peut pas compter 30 s de chant seul.
        plan = plan_alternance_timeline(
            full_inputs(voices=(30_000, 30_000), songs=(20_000,)),
            MontageSettings(),
        )
        self.assert_blocked(plan, "song_min_duration")

    def test_extra_song_without_following_voice_is_blocked(self) -> None:
        plan = plan_alternance_timeline(
            full_inputs(voices=(30_000,), songs=(45_000,)),
            MontageSettings(),
        )
        self.assert_blocked(plan, "song_count")

    def test_missing_jingles_block(self) -> None:
        plan = plan_alternance_timeline(full_inputs(jingle_in=None), MontageSettings())
        self.assert_blocked(plan, "jingle_in_present")
        plan = plan_alternance_timeline(full_inputs(jingle_out=None), MontageSettings())
        self.assert_blocked(plan, "jingle_out_present")

    def test_missing_bed_blocks(self) -> None:
        plan = plan_alternance_timeline(full_inputs(bed=None), MontageSettings())
        self.assert_blocked(plan, "bed_present")

    def test_missing_voice_blocks(self) -> None:
        plan = plan_alternance_timeline(full_inputs(voices=()), MontageSettings())
        self.assert_blocked(plan, "voice_source_present")


class ValidatorFaultInjectionTests(unittest.TestCase):
    """Le validateur doit attraper des géométries invalides (indépendamment du planificateur)."""

    def _base_segments(self) -> list[TimelineSegment]:
        plan = plan_alternance_timeline(
            full_inputs(voices=(30_000, 30_000), songs=(45_000,), jingle_in=5_000,
                        jingle_out=5_000, bed=90_000),
            MontageSettings(song_entry_delay_s=2.0),
        )
        return list(plan.segments)

    def test_valid_geometry_passes(self) -> None:
        checks = check_timeline_constraints(self._base_segments())
        for check in checks:
            self.assertEqual(check.state, CheckState.PASS, check.check_id)

    def test_detects_song_started_before_voice(self) -> None:
        segments = self._base_segments()
        song = next(s for s in segments if s.kind is SegmentKind.SONG)
        voice = next(s for s in segments if s.kind is SegmentKind.VOICE)
        segments[segments.index(song)] = replace(song, start_ms=voice.start_ms)
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["song_starts_after_voice_start"], CheckState.BLOCKED)

    def test_detects_song_overlap(self) -> None:
        segments = self._base_segments()
        song = next(s for s in segments if s.kind is SegmentKind.SONG)
        # Deux chants simultanés : violation de la règle E.
        clone = replace(song, label="Chant 2", start_ms=song.start_ms + 1_000,
                        end_ms=song.end_ms + 1_000)
        segments.append(clone)
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["no_song_overlap"], CheckState.BLOCKED)

    def test_detects_voice_gap_below_thirty_seconds(self) -> None:
        segments = self._base_segments()
        voices = [s for s in segments if s.kind is SegmentKind.VOICE]
        second = voices[1]
        segments[segments.index(second)] = replace(second, start_ms=voices[0].end_ms + 5_000,
                                                   end_ms=voices[0].end_ms + 5_000 + second.duration_ms)
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["voice_gap_30s"], CheckState.BLOCKED)

    def test_detects_bed_margin_violation(self) -> None:
        segments = self._base_segments()
        bed = next(s for s in segments if s.kind is SegmentKind.BED)
        voice = next(s for s in segments if s.kind is SegmentKind.VOICE)
        segments[segments.index(bed)] = replace(bed, start_ms=voice.start_ms - BED_MAX_MARGIN_MS - 1_000)
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["bed_margins"], CheckState.BLOCKED)

    def test_detects_song_without_next_voice(self) -> None:
        # Géométrie injectée : un chant qui déborde sans voix suivante (règle D).
        segments = [
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=0, end_ms=30_000, label="Voix 1"),
            TimelineSegment(kind=SegmentKind.SONG, start_ms=2_000, end_ms=50_000, label="Chant 1"),
        ]
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["song_ends_before_next_voice_end"], CheckState.BLOCKED)

    def test_detects_song_solo_below_thirty_seconds(self) -> None:
        # Géométrie injectée : chant recouvert par les deux voix, jamais 30 s seul.
        segments = [
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=0, end_ms=40_000, label="Voix 1"),
            TimelineSegment(kind=SegmentKind.SONG, start_ms=1_000, end_ms=80_000, label="Chant 1"),
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=60_000, end_ms=90_000, label="Voix 2"),
        ]
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["song_solo_30s"], CheckState.BLOCKED)

    def test_validator_detects_missing_boundary_dedicated_bed(self) -> None:
        segments = [
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=10_000, end_ms=20_000, label="Voix 1"),
            TimelineSegment(kind=SegmentKind.SONG, start_ms=20_001, end_ms=80_001, label="Chant 1"),
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=80_001, end_ms=100_001, label="Voix 2"),
        ]
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["boundary_voice_bed"], CheckState.BLOCKED)

    def test_boundary_bed_must_cover_entire_first_and_last_voice(self) -> None:
        segments = [
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=10_000, end_ms=20_000, label="Voix 1"),
            TimelineSegment(kind=SegmentKind.BED, start_ms=10_000, end_ms=15_000, label="Fond dédié"),
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=80_000, end_ms=100_000, label="Voix 2"),
            TimelineSegment(kind=SegmentKind.BED, start_ms=95_000, end_ms=100_000, label="Fond dédié"),
        ]
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["boundary_voice_bed"], CheckState.BLOCKED)

    def test_detects_voice_overlap(self) -> None:
        segments = self._base_segments()
        voices = [s for s in segments if s.kind is SegmentKind.VOICE]
        second = voices[1]
        segments[segments.index(second)] = replace(second, start_ms=voices[0].end_ms - 1_000,
                                                   end_ms=voices[0].end_ms - 1_000 + second.duration_ms)
        checks = {c.check_id: c.state for c in check_timeline_constraints(segments)}
        self.assertEqual(checks["voice_order"], CheckState.BLOCKED)


class TimelinePlanSerializationTests(unittest.TestCase):
    def test_plan_roundtrip(self) -> None:
        plan = plan_alternance_timeline(full_inputs(), MontageSettings())
        restored = type(plan).from_dict(plan.to_dict())
        self.assertEqual(restored, plan)

    def test_segment_rejects_zero_duration(self) -> None:
        with self.assertRaises(ValueError):
            TimelineSegment(kind=SegmentKind.VOICE, start_ms=0, end_ms=0, label="x")


if __name__ == "__main__":
    unittest.main()
