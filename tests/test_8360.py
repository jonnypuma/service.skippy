# -*- coding: utf-8 -*-
"""8.36.0: the marker's seek bar and auto-skip offered after hand skips in N episodes."""

import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import marker_overlay as mo  # noqa: E402
import per_show_overrides as pso  # noqa: E402


class OverlayPlanTests(unittest.TestCase):
    BASE = dict(start=100.0, path="/v.mkv", stamp=1000.0, playing="/v.mkv", position=130.0, total=2000.0)

    def test_a_marked_start_shows_for_a_while_then_goes(self):
        shown = mo.plan(1003.0, **self.BASE)
        self.assertEqual(shown, {"start": 100.0, "end": 130.0, "label": "", "saved": False})
        self.assertIsNone(mo.plan(1020.0, **self.BASE))  # not for ever

    def test_a_seek_brings_it_back(self):
        self.assertIsNotNone(mo.plan(1500.0, seeking_until=1495.0, **self.BASE))

    def test_never_while_a_marker_dialog_is_open(self):
        self.assertIsNone(mo.plan(1003.0, dialogs_open=True, **self.BASE))

    def test_another_file_or_nothing_playing(self):
        self.assertIsNone(mo.plan(1003.0, **dict(self.BASE, playing="/other.mkv")))
        self.assertIsNone(mo.plan(1003.0, **dict(self.BASE, playing="")))

    def test_a_save_shows_the_saved_segment(self):
        shown = mo.plan(1003.0, saved=(100.0, 190.0, "Recap", 1001.0), playing="/v.mkv", total=2000.0)
        self.assertEqual(shown, {"start": 100.0, "end": 190.0, "label": "Recap", "saved": True})
        self.assertIsNone(mo.plan(1020.0, saved=(100.0, 190.0, "Recap", 1001.0), playing="/v.mkv", total=2000.0))

    def test_parse_saved(self):
        self.assertEqual(mo.parse_saved("1.5|9|Intro|77"), (1.5, 9.0, "Intro", 77.0))
        self.assertIsNone(mo.parse_saved(""))

    def test_layout_stays_on_the_track(self):
        boxes = mo.layout({"start": 0.0, "end": 2000.0, "label": "", "saved": False}, 2000.0)
        x, _y, w, _h = boxes["span"]
        self.assertAlmostEqual(x, mo.LEFT)
        self.assertAlmostEqual(x + w, mo.RIGHT)
        self.assertEqual(boxes["left_label"][4], "Start 0:00")
        self.assertEqual(boxes["right_label"][4], "33:20")
        near = mo.layout({"start": 60.0, "end": 61.0, "label": "", "saved": False}, 3000.0)
        self.assertGreater(near["right_label"][0], near["left_label"][0] + 13 * len("Start 1:00"))  # no overlap
        saved = mo.layout({"start": 60.0, "end": 150.0, "label": "Intro", "saved": True}, 3000.0)
        self.assertEqual(saved["left_label"][4], "Intro  1:00 – 2:30  saved")
        self.assertGreaterEqual(saved["left_label"][0], mo.LEFT)


class HandSkipTests(unittest.TestCase):
    def setUp(self):
        self.files = {}
        patch.object(pso, "_store_path", lambda key: "mem/%s.json" % key).start()
        patch.object(pso, "read_json", lambda path, default=None: self.files.get(path, default)).start()
        patch.object(pso, "write_json", lambda path, data: self.files.__setitem__(path, data) or True).start()
        patch.object(pso, "log").start()
        self.addCleanup(patch.stopall)

    def test_counted_once_per_episode(self):
        self.assertEqual(pso.note_skip_by_hand("tv_tmdb_1", "Intro", "episode:1"), 1)
        self.assertEqual(pso.note_skip_by_hand("tv_tmdb_1", "Intro", "episode:1"), 1)  # the same episode again
        self.assertEqual(pso.note_skip_by_hand("tv_tmdb_1", "Intro", "episode:2"), 2)
        self.assertEqual(pso.note_skip_by_hand("tv_tmdb_1", "Recap", "episode:2"), 1)  # per type
        self.assertIsNone(pso.lookup_override("tv_tmdb_1", "Intro"))  # counting is no decision

    def test_offer_after_is_one_to_ten(self):
        class Addon:
            def __init__(self, value):
                self.value = value

            def getSetting(self, _key):
                return self.value

        self.assertEqual(pso.offer_after(Addon("")), 3)
        self.assertEqual(pso.offer_after(Addon("1")), 1)
        self.assertEqual(pso.offer_after(Addon("40")), 10)
        self.assertEqual(pso.offer_after(Addon("x")), 3)


if __name__ == "__main__":
    unittest.main()


class UpNextLookTests(unittest.TestCase):
    """8.36.2: a saved Up Next look keeps what was changed in the Studio."""

    def test_the_studio_options_are_part_of_a_saved_look(self):
        import next_episode_saved_looks as sl
        import next_studio as ns

        draft = ns.default_draft()
        draft["next_canvas_corners"] = "Square"
        draft["next_canvas_overlay"] = "Band"
        draft["next_canvas_place"] = "TopLeft"  # where it sits is not part of a look
        values = sl.snapshot(draft)
        self.assertEqual(values["next_canvas_corners"], "Square")
        self.assertEqual(values["next_canvas_overlay"], "Band")
        self.assertNotIn("next_canvas_place", values)
        self.assertNotIn("next_canvas_extra_bedtime", values)
        self.assertIsNone(sl.builtin_look_name(values))  # changed: not the plain built-in look
        other = ns.default_draft()
        self.assertTrue(sl.apply_look(other, values))
        self.assertEqual(other["next_canvas_corners"], "Square")

    def test_an_old_look_does_not_claim_a_changed_draft(self):
        import next_episode_saved_looks as sl
        import next_studio as ns

        draft = ns.default_draft()
        old = {k: v for k, v in sl.snapshot(draft).items() if not k.startswith("next_canvas_") or k in sl.DESIGN_KEYS}
        self.assertEqual(sl.find_saved_look(sl.snapshot(draft), {"custom": old}), "custom")
        draft["next_canvas_corners"] = "Square"
        self.assertIsNone(sl.find_saved_look(sl.snapshot(draft), {"custom": old}))
