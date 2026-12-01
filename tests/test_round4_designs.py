# -*- coding: utf-8 -*-
"""The round 4 designs: they build with and without their data, and Up Next knows where an episode starts."""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from tests import kodi_stubs

kodi_stubs.install_kodi_stubs()

import next_canvas as nc
import next_canvas_extras as extras
import skip_canvas as cv
import skip_canvas_ideas as ideas


def seg(start, end, label):
    return SimpleNamespace(start_seconds=start, end_seconds=end, segment_type_label=label)


class LeadInTests(unittest.TestCase):
    def test_recap_then_intro_from_the_start(self):
        self.assertEqual(extras.lead_in([seg(46, 134, "intro"), seg(0, 46, "recap")]), (134.0, ("recap", "intro")))

    def test_an_intro_after_a_first_scene_is_left_alone(self):
        self.assertEqual(extras.lead_in([seg(0, 46, "recap"), seg(200, 260, "intro")]), (46.0, ("recap",)))
        self.assertEqual(extras.lead_in([seg(180, 260, "intro")]), (0.0, ()))

    def test_other_segments_do_not_count(self):
        self.assertEqual(extras.lead_in([seg(0, 40, "commercial"), seg(1300, 1400, "credits")]), (0.0, ()))
        self.assertEqual(extras.lead_in([]), (0.0, ()))


class SeasonRowTests(unittest.TestCase):
    def test_states_and_what_is_left(self):
        rows = [{"season": 1, "episode": n, "playcount": 1 if n == 1 else 0} for n in range(1, 9)]
        rows.append({"season": 2, "episode": 1, "playcount": 0})
        blocks, left = extras.season_row(rows, 1, 3)
        self.assertEqual(blocks[:4], ((1, "watched"), (2, "current"), (3, "next"), (4, "todo")))
        self.assertEqual((len(blocks), left), (8, 6))


class PlayFromTests(unittest.TestCase):
    def test_a_library_episode_is_opened_at_the_time(self):
        import next_episode_play as play

        sent = []
        with mock.patch.object(play, "jsonrpc", lambda method, params: sent.append(params) or {"result": "OK"}):
            play.play_next({"source": play.SOURCE_LIBRARY, "episodeid": 5, "start_at": 134.0})
            play.play_next({"source": play.SOURCE_LIBRARY, "episodeid": 5})
        self.assertEqual(sent[0]["options"]["resume"], {"hours": 0, "minutes": 2, "seconds": 14, "milliseconds": 0})
        self.assertIs(sent[1]["options"]["resume"], True)


class FrameTimeTests(unittest.TestCase):
    def test_what_is_cut_ahead_is_what_the_dialog_asks_for(self):
        import skip_canvas_extras as sextras

        item = seg(46, 134, "intro")
        self.assertEqual(sextras.frame_times("Landing", item, 135.0), [135.0])
        strip = sextras.frame_times("Filmstrip", item, None)
        self.assertEqual((len(strip), strip[0], strip[-1]), (8, 46.0, 134.0))
        self.assertEqual(sextras.frame_times("Caption", item, 135.0), [])


class DrawingTests(unittest.TestCase):
    def test_every_design_builds_with_and_without_its_data(self):
        full = nc.Texts(strip=("a.jpg",) * 8, start_thumb="a.jpg", logo="l.png", season=((1, "next"),))
        bare = nc.Texts(start_thumb="", play_from="", start_note="", skip_note="", season_text="", left_text="")
        for design in extras.DESIGNS:
            for size in nc.SIZES:
                for over in ({}, {"picture": "Off", "close": False}, {"progress": "Off"}):
                    for texts in (full, bare):
                        drawing = nc.draw(cv.Options(design=design, size=size, **over), texts)
                        self.assertGreater(drawing.width * drawing.height, 0, (design, size))
        for design in ideas.BUILDERS:
            for size in nc.SIZES:
                for over in ({}, {"close": False, "progress": "Off"}):
                    drawing = cv.draw(cv.Options(design=design, size=size, **over), cv.Texts())
                    self.assertGreater(drawing.width * drawing.height, 0, (design, size))


if __name__ == "__main__":
    unittest.main()
