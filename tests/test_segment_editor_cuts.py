# -*- coding: utf-8 -*-
"""The editor's offer of a nearby cut: when it looks, what it asks, and what OK and Back do."""

import os
import threading
import time
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

import segment_cuts
import segment_editor_cuts as offers
import segment_editor_layout as lay
from tests import fake_gui
from tests.test_segment_editor_dialog import _EditorTest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOTH = segment_cuts.Cut(44.6, "both", "/tmp/before.jpg", "")


class _Home:
    values = {}

    def __init__(self, _window):
        pass

    def getProperty(self, key):
        return _Home.values.get(key, "")

    def setProperty(self, key, value):
        _Home.values[key] = value


class _OfferTest(_EditorTest):
    """The editor window with the real CutOffer; the search itself is a function that returns ``self.found``."""

    def setUp(self):
        super().setUp()
        patch.stopall()
        self.modal = patch.object(self.m, "set_editor_modal_open")
        self.modal.start()
        self.addCleanup(patch.stopall)
        patch.object(offers, "QUIET_KEYS", 0.0).start()
        patch.object(offers, "NEED_SECONDS", 0.3).start()
        patch.object(offers, "picture_folder", return_value="/nowhere/skippy_cuts").start()
        patch.object(segment_cuts, "find_ffmpeg", return_value="ff").start()
        patch("xbmc.getInfoLabel", return_value="1080", create=True).start()
        self.setting = "true"
        self.found = [BOTH]
        self.asked = []
        self.wait = None
        self.logged = []

    def open(self, *segments, **more):
        d = self.editor(*segments, **more)
        d.getCurrentWindowDialogId = None
        for cid in (lay.CUT_MOVE_ID, lay.CUT_KEEP_ID):
            d.addControl(fake_gui.with_id(fake_gui.ControlButton(0, 0, 10, 10, ""), cid))
        d.setFocusId(5018)
        test = self

        class Addon:
            def getSetting(self, key):
                return test.setting if key == offers.SETTING else ""

        def search(path, wanted, edge, **options):
            test.asked.append((path, round(wanted, 3), edge, options))
            if test.wait is not None:
                while not test.wait.is_set() and not options["cancelled"]():
                    time.sleep(0.01)
            return test.found.pop(0) if test.found else None

        d._cuts = offers.CutOffer(d, Addon, self.logged.append, search=search)
        self.addCleanup(d._cuts.stop)
        return d

    def until(self, check, seconds=3.0):
        end = time.time() + seconds
        while time.time() < end:
            if check():
                return True
            time.sleep(0.01)
        return False

    def offered(self, d):
        return self.until(lambda: d._cuts.showing and d.getFocusId() == lay.CUT_MOVE_ID)

    def done(self, d):
        d._cuts._thread.join(3.0)
        self.assertFalse(d._cuts._thread.is_alive())


class OfferTests(_OfferTest):
    def test_start_now_and_ok_moves_the_start_to_the_cut(self):
        d = self.open(self.seg(10, 90), time=46.0, duration=3000.0)
        d.set_segment_start_to_current()
        self.assertTrue(self.offered(d))
        path, wanted, edge, options = self.asked[0]
        self.assertEqual((path, wanted, edge, options["low"], options["high"], options["duration"]), ("/videos/movie.mkv", 46.0, "start", 0.0, 89.5, 3000.0))
        self.assertFalse(options["heavy"])
        self.assertEqual(d.getProperty("ed_cut"), "offer")
        self.assertEqual(d.getProperty("ed_cut_title"), "[B]Cut 1.4 s earlier, at 0:44.6[/B]")
        self.assertEqual(d.getProperty("ed_cut_line"), "Black and quiet. The Intro now starts at 0:46.0.")
        self.assertEqual((d.getProperty("ed_cut_before"), d.getProperty("ed_cut_after")), ("/tmp/before.jpg", ""))
        self.assertEqual(d.getControl(lay.CUT_MOVE_ID).label, "Move to 0:44.6")
        self.assertEqual(d.getControl(lay.CUT_KEEP_ID).label, "Keep 0:46.0")
        d.onClick(lay.CUT_MOVE_ID)
        self.done(d)
        self.assertEqual(self.times(d), [(44.6, 90)])
        self.assertTrue(d.segments_modified)
        self.assertEqual(d.getProperty("ed_cut"), "")
        self.assertEqual(d.getFocusId(), 5018)
        d.undo_last_change()
        self.assertEqual(self.times(d), [(46.0, 90)])  # the move is a step of its own

    def test_keep_and_back_change_nothing(self):
        for leave in (lambda d: d.onClick(lay.CUT_KEEP_ID), lambda d: d.onAction(fake_gui.Action(10))):
            self.found = [BOTH]
            d = self.open(self.seg(10, 90), time=46.0)
            d.set_segment_start_to_current()
            self.assertTrue(self.offered(d))
            leave(d)
            self.done(d)
            self.assertEqual(self.times(d), [(46.0, 90)])
            self.assertFalse(getattr(d, "_closing", False))
            self.assertEqual(d.getProperty("ed_cut"), "")

    def test_a_line_says_that_it_looks(self):
        self.wait = threading.Event()
        d = self.open(self.seg(10, 90), time=80.0)
        d.set_segment_end_to_current()
        self.assertTrue(self.until(lambda: d.getProperty("ed_cut") == "look"))
        self.assertEqual(d.getProperty("ed_cut_line"), "End set at 1:20.0. Looking for a cut…")
        self.assertEqual(d.getFocusId(), 5018)  # carry on
        self.found = []
        self.wait.set()
        self.done(d)
        self.assertEqual(d.getProperty("ed_cut"), "")  # no cut: nothing

    def test_a_newer_time_replaces_the_search_and_an_open_offer(self):
        self.wait = threading.Event()
        d = self.open(self.seg(10, 90), time=46.0)
        d.set_segment_start_to_current()
        self.assertTrue(self.until(lambda: self.asked))
        first = d._cuts._thread
        d.player.getTime.return_value = 47.0
        d.set_segment_start_to_current()
        first.join(2.0)
        self.assertFalse(first.is_alive())
        self.wait.set()
        self.found = [BOTH, None]
        self.assertTrue(self.offered(d))
        d.player.getTime.return_value = 48.0
        d.set_segment_start_to_current()
        self.done(d)
        self.assertEqual([a[1] for a in self.asked], [46.0, 47.0, 48.0])
        self.assertFalse(d._cuts.showing)
        self.assertEqual(self.times(d), [(48.0, 90)])

    def test_start_and_end_of_a_new_segment_one_after_the_other(self):
        self.found = [BOTH, segment_cuts.Cut(92.0, "quiet", "a.jpg", "b.jpg")]
        d = self.open(self.seg(46.0, 90.0))
        d._look_for_cuts(d.segments[0], "start", "end")
        self.assertTrue(self.offered(d))
        d.onClick(lay.CUT_MOVE_ID)
        self.assertTrue(self.until(lambda: d.getProperty("ed_cut_title").startswith("[B]Cut 2.0 s later") and self.offered(d)))
        self.assertEqual(d.getProperty("ed_cut_line"), "Quiet, and a new picture. The Intro now ends at 1:30.0.")
        d.onClick(lay.CUT_MOVE_ID)
        self.done(d)
        self.assertEqual(self.times(d), [(44.6, 92.0)])

    def test_a_split_moves_both_halves(self):
        self.found = [segment_cuts.Cut(44.6, "black", "", "")]
        d = self.open(self.seg(10, 90), time=46.0)
        d.split_at_playhead()
        self.assertTrue(self.offered(d))
        self.assertEqual(d.getProperty("ed_cut_line"), "Black picture. The split is at 0:46.0 now.")
        d.onClick(lay.CUT_MOVE_ID)
        self.done(d)
        self.assertEqual(self.times(d), [(10, 44.6), (44.6, 90)])
        d.undo_last_change()
        self.assertEqual(self.times(d), [(10, 46.0), (46.0, 90)])

    def test_marks_move_too(self):
        d = self.open(time=46.0)
        d.set_as_start()
        self.assertTrue(self.offered(d))
        self.assertEqual(d.getProperty("ed_cut_line"), "Black and quiet. The marked start is at 0:46.0.")
        d.onClick(lay.CUT_MOVE_ID)
        self.done(d)
        self.assertEqual(d.pending_start_time, 44.6)

    def test_a_segment_deleted_meanwhile_is_not_asked_about(self):
        self.wait = threading.Event()
        d = self.open(self.seg(10, 90), time=46.0)
        d.set_segment_start_to_current()
        self.assertTrue(self.until(lambda: self.asked))
        d.segments = []
        self.wait.set()
        self.done(d)
        self.assertFalse(d._cuts.showing)
        self.assertEqual(d.getProperty("ed_cut"), "")

    def test_it_waits_while_another_window_is_open_or_keys_are_pressed(self):
        d = self.open(self.seg(10, 90), time=46.0)
        with patch.object(d, "_is_top_window", return_value=False):
            d.set_segment_start_to_current()
            self.assertTrue(self.until(lambda: self.asked))
            time.sleep(0.3)
            self.assertFalse(d._cuts.showing)
        self.assertTrue(self.offered(d))

    def test_closing_the_editor_ends_everything(self):
        self.wait = threading.Event()
        d = self.open(self.seg(10, 90), time=46.0)
        d.set_segment_start_to_current()
        self.assertTrue(self.until(lambda: self.asked))
        d.close()
        self.assertFalse(d._cuts._thread.is_alive())
        d._cuts.time_set(offers.SegmentEdge(d, d.segments[0], "start"))
        self.assertEqual(len(self.asked), 1)


class WhenNotTests(_OfferTest):
    def test_the_setting_turns_it_off(self):
        self.setting = "false"
        d = self.open(self.seg(10, 90), time=46.0)
        d.set_segment_start_to_current()
        self.assertIsNone(d._cuts._thread)

    def test_a_stream_is_not_searched(self):
        d = self.open(self.seg(10, 90), time=46.0)
        d.video_path = "https://example.org/film.mkv"
        d.set_segment_start_to_current()
        self.assertIsNone(d._cuts._thread)

    def test_without_ffmpeg_it_says_once_what_is_missing(self):
        _Home.values = {}
        with patch.object(segment_cuts, "find_ffmpeg", return_value=""), patch("xbmcgui.Window", _Home, create=True):
            d = self.open(self.seg(10, 90), time=46.0)
            d.set_segment_start_to_current()
            self.assertTrue(self.until(lambda: d.getProperty("ed_cut") == "need"))
            self.assertEqual(d.getProperty("ed_cut_title"), "[B]Cuts need the add-on FFmpeg Tools[/B]")
            self.done(d)
            self.assertEqual(d.getProperty("ed_cut"), "")
            d.setProperty("ed_cut_title", "")
            d.set_segment_start_to_current()
            self.done(d)
            self.assertEqual(d.getProperty("ed_cut_title"), "")
        self.assertEqual(self.asked, [])

    def test_only_low_resolutions_are_read_picture_by_picture(self):
        for name in ("480", "576", "720", "1080", "1080p", "1080i"):
            self.assertFalse(offers.is_heavy(name), name)
        for name in ("4K", "8K", "", None, "2160"):
            self.assertTrue(offers.is_heavy(name), name)


class WhereTests(_EditorTest):
    """Which actions ask for a search (the search itself is replaced by _EditorTest)."""

    def looked(self):
        return [t.edge for call in self.time_set.call_args_list for t in call.args]

    def test_every_way_to_set_a_time_looks_for_a_cut(self):
        d = self.editor(self.seg(10, 90), time=46.0)
        d.set_segment_start_to_current()
        d.set_segment_end_to_current()
        self.assertEqual(self.looked(), ["start"])  # an end at the start is refused
        d.player.getTime.return_value = 60.0
        d.set_segment_end_to_current()
        d.player.getTime.return_value = 50.0
        d.split_at_playhead()
        d.set_as_start()
        d.player.getTime.return_value = 70.0
        d.set_as_end()
        self.assertEqual(self.looked(), ["start", "end", "split", "start", "end"])


class LookTests(unittest.TestCase):
    """The panel in the window files of all three layouts."""

    def controls(self, res, layout):
        root = ET.parse(os.path.join(ROOT, "resources", "skins", "default", res, lay.XML_FILES[layout])).getroot()
        return root, {c.get("id"): c for c in root.iter("control") if c.get("id")}

    def test_the_two_buttons_lead_only_to_each_other(self):
        for res in ("720p", "1080i"):
            for layout in lay.LAYOUTS:
                _root, found = self.controls(res, layout)
                for cid in (lay.CUT_MOVE_ID, lay.CUT_KEEP_ID):
                    button = found[str(cid)]
                    for way in ("onup", "ondown", "onleft", "onright"):
                        self.assertIn(button.findtext(way), (str(lay.CUT_MOVE_ID), str(lay.CUT_KEEP_ID)), (res, layout, way))

    def test_the_panel_stays_on_the_screen(self):
        for layout, (left, top) in lay.CUT_PLACES.items():
            self.assertGreaterEqual(min(left, top), 16, layout)
            self.assertLessEqual(left + lay.CUT_SIZE[0], 1264, layout)
            self.assertLessEqual(top + lay.CUT_SIZE[1], 704, layout)

    def test_the_mark_of_the_cut_is_on_every_timeline(self):
        for layout in (lay.LAYOUT_SIDE, lay.LAYOUT_DRAWER):
            _root, found = self.controls("720p", layout)
            self.assertIn(str(lay.CUT_MARK_ID), found)

    def test_square_corners_in_the_aeon_look_only(self):
        for name, rounded in (("SegmentEditorDialogB.xml", 6), ("SegmentEditorDialogB_aeo.xml", 0), ("SegmentEditorDialogB_agl.xml", 6)):
            with open(os.path.join(ROOT, "resources", "skins", "default", "1080i", name), encoding="utf-8") as handle:
                self.assertEqual(handle.read().count("cv_mask_r.png"), rounded, name)

    def test_a_time_to_the_tenth(self):
        self.assertEqual(lay.clock_tenths(46), "0:46.0")
        self.assertEqual(lay.clock_tenths(44.64), "0:44.6")
        self.assertEqual(lay.clock_tenths(59.97), "1:00.0")
        self.assertEqual(lay.clock_tenths(3661.25), "1:01:01.2")
        self.assertEqual(lay.clock_tenths(None), "0:00.0")


if __name__ == "__main__":
    unittest.main()
