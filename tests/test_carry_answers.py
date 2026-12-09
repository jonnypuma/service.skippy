# -*- coding: utf-8 -*-
"""8.36.4: a dismissed segment stays dismissed when the online lookup replaces the file's own chapters."""

import types
import unittest

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

from segment_editor_parser import SegmentItem  # noqa: E402
from segment_relations import carry_decisions, same_segment, segment_id  # noqa: E402


class CarryTests(unittest.TestCase):
    def test_the_same_recap_from_another_source(self):
        embedded = SegmentItem(1.0, 67.0, "recap", source="embedded")
        online = SegmentItem(1.0, 71.356, "Recap", source="remote")
        self.assertTrue(same_segment(embedded, online))
        self.assertFalse(same_segment(embedded, SegmentItem(1.0, 71.0, "intro")))  # another type
        self.assertFalse(same_segment(embedded, SegmentItem(200.0, 260.0, "recap")))  # elsewhere

    def test_a_dismissal_carries_over_and_nothing_else(self):
        old = [SegmentItem(1.0, 67.0, "recap"), SegmentItem(469.0, 554.0, "intro")]
        new = [SegmentItem(1.0, 71.356, "recap"), SegmentItem(470.0, 553.0, "intro"), SegmentItem(2987.0, 3286.0, "credits")]
        monitor = types.SimpleNamespace(recently_dismissed={segment_id(old[0])}, prompted={segment_id(old[0])})
        self.assertEqual(carry_decisions(monitor, old, new), 2)
        self.assertIn(segment_id(new[0]), monitor.recently_dismissed)
        self.assertNotIn(segment_id(new[1]), monitor.recently_dismissed)  # the intro was never answered
        self.assertIn(segment_id(new[0]), monitor.prompted)


if __name__ == "__main__":
    unittest.main()


class LocalFirstChapterTests(unittest.TestCase):
    def test_chapters_with_a_known_type_count_as_local(self):
        from service_segment_sources import has_known_type

        self.assertTrue(has_known_type([SegmentItem(1.0, 67.0, "Recap"), SegmentItem(67.0, 469.0, "Scene 1")]))
        self.assertFalse(has_known_type([SegmentItem(0.0, 600.0, "Chapter 1"), SegmentItem(600.0, 900.0, "Chapter 2")]))
        self.assertFalse(has_known_type([]))


class UpNextRewindTests(unittest.TestCase):
    def test_a_rewind_past_the_threshold_asks_again(self):
        from next_episode_state import NextEpisodeState, rearm_after_rewind

        state = NextEpisodeState(video="x")
        rearm_after_rewind(state, 3000.0, 8)
        state.dismissed = True
        self.assertFalse(rearm_after_rewind(state, 3001.0, 8))  # playing on
        self.assertFalse(rearm_after_rewind(state, 2995.0, 8))  # 6 s back: under the threshold
        self.assertTrue(state.dismissed)
        self.assertTrue(rearm_after_rewind(state, 2985.0, 8))  # 10 s back
        self.assertFalse(state.dismissed)

    def test_paused_seek_counts_when_play_resumes_and_started_stays(self):
        from next_episode_state import NextEpisodeState, rearm_after_rewind

        state = NextEpisodeState(video="x")
        rearm_after_rewind(state, 3000.0, 8)
        state.dismissed = True
        state.started = True
        self.assertFalse(rearm_after_rewind(state, 2980.0, 8, playing=False))
        self.assertTrue(rearm_after_rewind(state, 2980.0, 8))
        self.assertTrue(state.started)
