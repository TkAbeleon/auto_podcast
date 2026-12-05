"""Tests du modèle métier de la voix off."""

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
    def test_accepts_segments_separated_by_exactly_twenty_seconds(self) -> None:
        track = VoiceOffTrack(
            source_path="media/voice-over.wav",
            segments=(
                VoiceSegment(start_ms=0, end_ms=12_000),
                VoiceSegment(start_ms=32_000, end_ms=45_000),
            ),
        )

        self.assertEqual(len(track.segments), 2)
        self.assertEqual(
            track.segments[1].start_ms - track.segments[0].end_ms,
            MINIMUM_VOICE_GAP_MS,
        )

    def test_accepts_a_longer_silence(self) -> None:
        track = VoiceOffTrack(
            source_path="media/voice-over.wav",
            segments=(
                VoiceSegment(start_ms=1_000, end_ms=8_000),
                VoiceSegment(start_ms=35_000, end_ms=44_000),
            ),
        )

        self.assertEqual(len(track.segments), 2)

    def test_rejects_silence_shorter_than_twenty_seconds(self) -> None:
        with self.assertRaisesRegex(ValueError, "au moins 20 secondes"):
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


if __name__ == "__main__":
    unittest.main()
