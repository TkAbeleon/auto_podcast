"""Tests du modèle métier de la voix off et du retrait des marqueurs."""

import unittest

from autopodcast.domain.voice_off import (
    MINIMUM_VOICE_GAP_MS,
    VoiceOffTrack,
    VoiceSegment,
)


class VoiceSegmentTests(unittest.TestCase):
    def test_rejects_negative_start(self) -> None:
        with self.assertRaises(ValueError):
            VoiceSegment(start_ms=-1, end_ms=1000)

    def test_rejects_end_before_or_equal_to_start(self) -> None:
        with self.assertRaises(ValueError):
            VoiceSegment(start_ms=1000, end_ms=1000)


class VoiceOffTrackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.track = VoiceOffTrack(
            source_path="media/voice-over.wav",
            segments=(
                VoiceSegment(start_ms=0, end_ms=12_000),
                VoiceSegment(start_ms=32_000, end_ms=45_000),
                VoiceSegment(start_ms=70_000, end_ms=80_000),
            ),
        )

    def test_accepts_segments_separated_by_exactly_twenty_seconds(self) -> None:
        self.assertEqual(self.track.marker_silences_ms[0], MINIMUM_VOICE_GAP_MS)

    def test_accepts_a_longer_marker_silence(self) -> None:
        self.assertEqual(self.track.marker_silences_ms[1], 25_000)

    def test_rejects_silence_shorter_than_twenty_seconds(self) -> None:
        with self.assertRaisesRegex(ValueError, "marqueur silencieux d'au moins 20 secondes"):
            VoiceOffTrack(
                source_path="media/voice-over.wav",
                segments=(
                    VoiceSegment(start_ms=0, end_ms=10_000),
                    VoiceSegment(start_ms=29_999, end_ms=40_000),
                ),
            )

    def test_rejects_out_of_order_or_overlapping_segments(self) -> None:
        with self.assertRaises(ValueError):
            VoiceOffTrack(
                source_path="media/voice-over.wav",
                segments=(
                    VoiceSegment(start_ms=30_000, end_ms=40_000),
                    VoiceSegment(start_ms=0, end_ms=10_000),
                ),
            )

    def test_rejects_empty_source_path(self) -> None:
        with self.assertRaises(ValueError):
            VoiceOffTrack(source_path="  ")

    def test_allows_track_before_segmentation(self) -> None:
        track = VoiceOffTrack(source_path="media/voice-over.wav")
        self.assertEqual(track.segments, ())
        self.assertEqual(track.compacted_segments, ())
        self.assertEqual(track.marker_silences_ms, ())

    def test_compacted_segments_remove_marker_silences(self) -> None:
        cleaned = self.track.compacted_segments

        self.assertEqual(
            cleaned,
            (
                VoiceSegment(start_ms=0, end_ms=12_000),
                VoiceSegment(start_ms=12_000, end_ms=25_000),
                VoiceSegment(start_ms=25_000, end_ms=35_000),
            ),
        )

    def test_removed_marker_duration_is_not_part_of_voice_track(self) -> None:
        self.assertEqual(self.track.removed_marker_duration_ms, 45_000)

    def test_voice_content_duration_is_preserved(self) -> None:
        source_voice_duration = sum(
            segment.end_ms - segment.start_ms for segment in self.track.segments
        )
        compacted_voice_duration = sum(
            segment.end_ms - segment.start_ms for segment in self.track.compacted_segments
        )
        self.assertEqual(compacted_voice_duration, source_voice_duration)


if __name__ == "__main__":
    unittest.main()
