"""Tests du planificateur global : chevauchements, 30 s, fond dupliqué, durée cible.

Les assertions portent sur les positions temporelles réelles de la timeline,
calculées ici indépendamment du validateur du domaine.
"""

from dataclasses import replace
import random
import unittest

from autopodcast.domain.montage import MontageSettings
from autopodcast.domain.planning import PlanningInputs, plan_alternance_timeline
from autopodcast.domain.timeline import CheckState, SegmentKind

S = 1000
# Force le calendrier légal minimal (chevauchements maximaux).
MIN_SETTINGS = MontageSettings(
    target_duration_min_s=0.0, target_duration_max_s=36_000.0, target_duration_ideal_s=0.0,
)


def make_inputs(voices, songs, jin=10 * S, jout=10 * S, bed=600 * S) -> PlanningInputs:
    return PlanningInputs(tuple(voices), tuple(songs), jin, jout, bed)


def parts(plan):
    pick = lambda kind: sorted((s for s in plan.segments if s.kind is kind), key=lambda s: s.start_ms)
    return pick(SegmentKind.VOICE), pick(SegmentKind.SONG), pick(SegmentKind.BED)


def solo_run(song, voices) -> int:
    """Plus longue période continue du chant sans aucune voix (calcul indépendant)."""
    cursor, best = song.start_ms, 0
    for v in sorted(voices, key=lambda x: x.start_ms):
        if v.end_ms <= song.start_ms or v.start_ms >= song.end_ms:
            continue
        best = max(best, v.start_ms - cursor)
        cursor = max(cursor, v.end_ms)
    return max(best, song.end_ms - cursor)


def realistic_inputs() -> PlanningInputs:
    """16 voix (57 min 21 s), 15 chants (1 h 03 min 33 s), génériques 1 min 16 s."""
    rng = random.Random(7)  # jeu de données figé pour le test, pas de hasard dans le moteur

    def split(total_ms, count, spread):
        weights = [1 + rng.random() * spread for _ in range(count)]
        factor = total_ms / sum(weights)
        values = [int(w * factor) for w in weights]
        values[-1] += total_ms - sum(values)
        return values

    return make_inputs(split((57 * 60 + 21) * S, 16, 1.2), split((63 * 60 + 33) * S, 15, 0.8),
                       jin=40 * S, jout=36 * S, bed=150 * S)


class OverlapTests(unittest.TestCase):
    def test_song_starts_during_its_voice(self) -> None:
        plan = plan_alternance_timeline(make_inputs([300 * S, 120 * S], [200 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        # Au plus tôt : le chant doit encore jouer 30 s seul après la fin de la voix.
        self.assertGreaterEqual(songs[0].start_ms,
                                voices[0].start_ms + (voices[0].duration_ms + 1) // 2)
        self.assertEqual(songs[0].duration_ms, 200 * S)
        self.assertGreaterEqual(songs[0].end_ms, voices[0].end_ms + 30 * S)
        self.assertLess(songs[0].start_ms, voices[0].end_ms)

    def test_song_starts_after_its_voice_ends(self) -> None:
        plan = plan_alternance_timeline(make_inputs([10 * S, 60 * S], [40 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        self.assertEqual(songs[0].start_ms, voices[0].start_ms + 15 * S)
        self.assertGreater(songs[0].start_ms, voices[0].end_ms)

    def test_thirty_seconds_alone_counted_once_with_next_voice_during_song(self) -> None:
        plan = plan_alternance_timeline(
            make_inputs([30 * S, 120 * S, 60 * S], [75 * S, 40 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        # La voix intermédiaire entre pendant le chant ; les 30 s sont comptées une seule fois.
        self.assertEqual(voices[1].start_ms - voices[0].end_ms, 30 * S)
        self.assertLess(voices[1].start_ms, songs[0].end_ms)
        self.assertEqual(solo_run(songs[0], voices), 30 * S)

    def test_song_ends_before_end_of_next_voice(self) -> None:
        plan = plan_alternance_timeline(
            make_inputs([30 * S, 40 * S, 60 * S], [200 * S, 40 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        self.assertLess(songs[0].end_ms, voices[1].end_ms)
        self.assertEqual(voices[1].end_ms, songs[0].end_ms + 1)  # règle D saturée au plus juste

    def test_next_song_starts_only_after_previous_song_ends(self) -> None:
        plan = plan_alternance_timeline(
            make_inputs([60 * S, 40 * S, 40 * S], [200 * S, 200 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        self.assertGreaterEqual(songs[1].start_ms, songs[0].end_ms + 1000)
        self.assertGreater(songs[1].start_ms, voices[1].start_ms)

    def test_song_under_next_voice_is_ducked(self) -> None:
        plan = plan_alternance_timeline(
            make_inputs([30 * S, 120 * S, 60 * S], [75 * S, 40 * S]), MIN_SETTINGS)
        voices, songs, _ = parts(plan)
        expected = (voices[1].start_ms, songs[0].end_ms)
        self.assertIn(expected, songs[0].duck_intervals_ms)
        self.assertIsNotNone(songs[0].duck_gain_db)


class RulesOnRealisticAndRandomScenarios(unittest.TestCase):
    def assert_legal(self, plan, entry_ms=15 * S) -> None:
        self.assertFalse(plan.has_blocking_conflicts,
                         [c for c in plan.checks if c.state is CheckState.BLOCKED])
        voices, songs, beds = parts(plan)
        for a, b in zip(voices, voices[1:]):
            self.assertGreaterEqual(b.start_ms - a.end_ms, 30 * S)
        for n, song in enumerate(songs):
            self.assertGreaterEqual(song.start_ms, voices[n].start_ms + entry_ms)
            self.assertGreater(song.end_ms, voices[n].end_ms)
            self.assertLess(song.end_ms, voices[n + 1].end_ms)
            self.assertGreaterEqual(solo_run(song, voices), 30 * S)
        for a, b in zip(songs, songs[1:]):
            self.assertGreaterEqual(b.start_ms, a.end_ms)

    def test_realistic_episode_is_legal_and_in_target_range(self) -> None:
        inputs = realistic_inputs()
        plan = plan_alternance_timeline(inputs, MontageSettings())
        self.assert_legal(plan)
        self.assertGreaterEqual(plan.total_duration_ms, 85 * 60 * S)
        self.assertLessEqual(plan.total_duration_ms, 95 * 60 * S)
        self.assertAlmostEqual(plan.total_duration_ms, 90 * 60 * S, delta=2 * S)
        duration = next(c for c in plan.checks if c.check_id == "duration_target")
        self.assertEqual(duration.state, CheckState.PASS)

    def test_realistic_episode_minimum_is_far_below_sequential_layout(self) -> None:
        inputs = realistic_inputs()
        minimal = plan_alternance_timeline(inputs, MIN_SETTINGS)
        sequential_floor = sum(inputs.voice_durations_ms) + sum(inputs.song_durations_ms)
        self.assertLess(minimal.total_duration_ms, 75 * 60 * S)
        self.assertLess(minimal.total_duration_ms, sequential_floor)
        self.assert_legal(minimal)

    def test_random_scenarios_always_legal(self) -> None:
        for seed in range(40):
            rng = random.Random(seed)
            n = rng.randint(2, 14)
            inputs = make_inputs(
                [rng.randint(20, 400) * S for _ in range(n)],
                [rng.randint(31, 420) * S for _ in range(rng.randint(0, n - 1))],
                bed=rng.randint(2, 300) * S)
            for settings in (MIN_SETTINGS, MontageSettings()):
                plan = plan_alternance_timeline(inputs, settings)
                voices, songs, _ = parts(plan)
                self.assertFalse(plan.has_blocking_conflicts, f"seed {seed}")
                for n_song, song in enumerate(songs):
                    self.assertGreaterEqual(solo_run(song, voices), 30 * S, f"seed {seed}")
                    self.assertLess(song.end_ms, voices[n_song + 1].end_ms, f"seed {seed}")

    def test_songs_and_voices_are_kept_whole(self) -> None:
        inputs = realistic_inputs()
        voices, songs, _ = parts(plan_alternance_timeline(inputs, MontageSettings()))
        self.assertEqual([s.duration_ms for s in songs], list(inputs.song_durations_ms))
        self.assertTrue(all(s.source_start_ms == 0 and s.source_end_ms == s.duration_ms for s in songs))
        self.assertEqual([v.duration_ms for v in voices], list(inputs.voice_durations_ms))
        cursor = 0
        for voice in voices:
            self.assertEqual(voice.source_start_ms, cursor)
            cursor = voice.source_end_ms

    def test_jingles_are_protected_and_untouched(self) -> None:
        inputs = realistic_inputs()
        plan = plan_alternance_timeline(inputs, MontageSettings())
        jin = next(s for s in plan.segments if s.kind is SegmentKind.JINGLE_IN)
        jout = next(s for s in plan.segments if s.kind is SegmentKind.JINGLE_OUT)
        self.assertEqual((jin.start_ms, jin.duration_ms, jin.protected), (0, inputs.jingle_in_ms, True))
        self.assertEqual((jout.duration_ms, jout.protected, jout.end_ms),
                         (inputs.jingle_out_ms, True, plan.total_duration_ms))


class DedicatedBedTests(unittest.TestCase):
    def covered(self, beds, start, end) -> bool:
        cursor = start
        for bed in sorted(beds, key=lambda b: b.start_ms):
            if bed.end_ms <= cursor:
                continue
            if bed.start_ms > cursor:
                return False
            cursor = max(cursor, bed.end_ms)
            if cursor >= end:
                return True
        return cursor >= end

    def test_short_bed_is_duplicated_to_cover_first_and_last_voice(self) -> None:
        inputs = make_inputs([200 * S, 60 * S, 150 * S], [90 * S, 90 * S], bed=30 * S)
        plan = plan_alternance_timeline(inputs, MIN_SETTINGS)
        voices, _, beds = parts(plan)
        self.assertFalse(plan.has_blocking_conflicts)
        first_half_end = voices[0].start_ms + (voices[0].duration_ms + 1) // 2
        self.assertTrue(self.covered(beds, voices[0].start_ms, first_half_end))
        self.assertTrue(self.covered(beds, voices[-1].start_ms, voices[-1].end_ms))
        self.assertTrue(any("répétition" in b.label for b in beds))
        for bed in beds:
            self.assertEqual(bed.source_start_ms, 0)          # lu à vitesse normale, depuis le début
            self.assertEqual(bed.source_end_ms, bed.duration_ms)
            self.assertLessEqual(bed.duration_ms, 30 * S)     # jamais étiré
            self.assertEqual(bed.gain_db, MIN_SETTINGS.bed_attenuation_db)

    def test_duplicated_bed_never_overlaps_itself(self) -> None:
        plan = plan_alternance_timeline(
            make_inputs([200 * S, 60 * S, 150 * S], [90 * S, 90 * S], bed=7 * S), MIN_SETTINGS)
        _, _, beds = parts(plan)
        for a, b in zip(beds, beds[1:]):
            self.assertGreaterEqual(b.start_ms, a.end_ms)

    def test_bed_gain_is_adaptive_but_never_ducked_by_more_than_30_db(self) -> None:
        inputs = replace(
            make_inputs([200 * S, 60 * S, 150 * S], []),
            voice_rms_dbfs=(-35.0, -12.0, -28.0),
            bed_rms_dbfs=-20.0,
        )
        settings = replace(
            MIN_SETTINGS, bed_attenuation_db=-24.0, voice_background_margin_db=20.0,
        )
        plan = plan_alternance_timeline(inputs, settings)
        _, _, beds = parts(plan)
        self.assertTrue(beds)
        gains = [bed.gain_db for bed in beds]
        self.assertTrue(all(-30.0 <= gain <= -1.0 for gain in gains))
        self.assertIn(-30.0, gains)
        self.assertIn(-12.0, gains)

    def test_bed_does_not_double_a_song_under_intermediate_voices(self) -> None:
        plan = plan_alternance_timeline(realistic_inputs(), MontageSettings())
        voices, songs, beds = parts(plan)
        for bed in beds:
            for song in songs:
                lo, hi = max(bed.start_ms, song.start_ms), min(bed.end_ms, song.end_ms)
                if lo < hi:
                    self.assertTrue(any(v.start_ms <= lo and hi <= v.end_ms for v in (voices[0], voices[-1])))

    def test_no_silence_is_invented_for_missing_bed_content(self) -> None:
        plan = plan_alternance_timeline(make_inputs([60 * S, 60 * S], [60 * S], bed=20 * S), MIN_SETTINGS)
        _, _, beds = parts(plan)
        self.assertEqual(sum(b.duration_ms for b in beds if b.label == "Fond dédié") % 1, 0)
        self.assertTrue(all(b.duration_ms <= 20 * S for b in beds))


class TargetDurationTests(unittest.TestCase):
    def test_impossible_when_minimum_exceeds_maximum_target(self) -> None:
        inputs = make_inputs([1200 * S] * 6, [100 * S] * 5)  # > 2 h de voix
        plan = plan_alternance_timeline(inputs, MontageSettings())
        duration = next(c for c in plan.checks if c.check_id == "duration_target")
        self.assertFalse(plan.has_blocking_conflicts)          # aucune règle n'est violée
        self.assertEqual(duration.state, CheckState.WARNING)
        self.assertIn("impossible", duration.detail)
        self.assertIn("Voix cumulées", duration.detail)
        self.assertIn("espacement", duration.detail)
        self.assertGreater(plan.total_duration_ms, 95 * 60 * S)

    def test_insufficient_sources_never_add_content(self) -> None:
        inputs = make_inputs([60 * S, 60 * S], [60 * S])
        plan = plan_alternance_timeline(inputs, MontageSettings())
        duration = next(c for c in plan.checks if c.check_id == "duration_target")
        self.assertEqual(duration.state, CheckState.WARNING)
        self.assertIn("même la durée maximale exploitable", duration.detail)
        voices, songs, _ = parts(plan)
        self.assertEqual(len(songs), 1)
        self.assertEqual(sum(v.duration_ms for v in voices), 120 * S)

    def test_ideal_is_clamped_inside_legal_range(self) -> None:
        inputs = realistic_inputs()
        low = plan_alternance_timeline(inputs, MontageSettings(target_duration_ideal_s=5100.0))
        high = plan_alternance_timeline(inputs, MontageSettings(target_duration_ideal_s=5700.0))
        self.assertAlmostEqual(low.total_duration_ms, 85 * 60 * S, delta=2 * S)
        self.assertAlmostEqual(high.total_duration_ms, 95 * 60 * S, delta=2 * S)

    def test_planning_is_reproducible(self) -> None:
        inputs = realistic_inputs()
        first = plan_alternance_timeline(inputs, MontageSettings()).to_dict()
        second = plan_alternance_timeline(replace(inputs), MontageSettings()).to_dict()
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
