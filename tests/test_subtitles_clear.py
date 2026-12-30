# -*- coding: utf-8 -*-
"""Keep clear of subtitles: the skip dialogs (8.41.0) and Up Next, from the setting to the place on the screen."""

import os
import re
import types
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_canvas as nc  # noqa: E402
import next_canvas_dialog as ncd  # noqa: E402
import next_episode_appearance as app  # noqa: E402
import next_studio as ns  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_canvas_dialog as scd  # noqa: E402
import skip_dialog_customize_ui as base  # noqa: E402
import skip_dialog_presets as sp  # noqa: E402
import skip_layouts as sl  # noqa: E402
import skip_studio_ui as su  # noqa: E402
from tests.design_caps_addon import defaults_addon  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = scd.KEY_SUBTITLES
DESIGNS = sorted({layout.name for layout in sl._CANVAS})


def skip(design, size, place="BottomRight", **more):
    return cv.draw(cv.Options(design=design, size=size, place=place, **more), cv.Texts())


def foot(drawing):
    return round(cv.SCREEN_H - drawing.top - drawing.height)


class PlaceTests(unittest.TestCase):
    def test_every_skip_design_at_the_bottom_makes_room(self):
        for design in DESIGNS:
            for size in cv.SIZES:
                low, high = skip(design, size), skip(design, size, room=cv.SUBTITLE_ROOM)
                self.assertEqual(high.left, low.left)
                if cv.rule_of(design, size).get("fixed"):  # it fills the screen: Camcorder
                    self.assertEqual((high.top, cv.stands_low(design, size, "BottomRight")), (low.top, False), (design, size))
                    continue
                self.assertEqual(foot(high), max(foot(low), 214), (design, size))
                self.assertGreaterEqual(high.top, 0)
                if foot(low) >= cv.SUBTITLE_ROOM:
                    self.assertEqual(high.top, low.top, (design, size))  # clear of them already: Side rail

    def test_the_usual_card_stands_150_higher(self):
        self.assertEqual((foot(skip("Stack", "Full")), foot(skip("Stack", "Full", room=cv.SUBTITLE_ROOM))), (64, 214))
        # far from the edge already: only as much as is missing
        self.assertEqual(foot(skip("Stack", "Full", distance=160, room=cv.SUBTITLE_ROOM)), 214)
        # the size on screen makes the dialog smaller, not the subtitles
        small = skip("Stack", "Full", zoom=70, room=cv.SUBTITLE_ROOM)
        self.assertEqual(foot(small), 214)

    def test_the_top_and_the_middle_stay(self):
        for place in ("TopLeft", "Top", "TopRight", "Left", "Center", "Right"):
            self.assertEqual(skip("Stack", "Full", place, room=cv.SUBTITLE_ROOM).top, skip("Stack", "Full", place).top, place)

    def test_a_design_with_a_place_of_its_own(self):
        # Letterbox and Edge line are at the foot whatever Position says; a band is, unless it is at the top
        for design in ("Letterbox", "Edge"):
            self.assertTrue(cv.stands_low(design, "Full", "TopRight"), design)
            self.assertEqual(foot(skip(design, "Full", "TopRight", room=cv.SUBTITLE_ROOM)), 214, design)
        self.assertTrue(cv.stands_low("Band", "Full", "Right"))
        self.assertFalse(cv.stands_low("Band", "Full", "TopRight"))
        self.assertEqual(skip("Band", "Full", "Top", room=cv.SUBTITLE_ROOM).top, skip("Band", "Full", "Top").top)

    def test_the_shade_goes_with_the_dialog_and_leaves_the_subtitles_alone(self):
        for design, low_tex, high_tex in (("Band", "band", "mid"), ("Split", "glow_br", "mid_r")):
            low, high = skip(design, "Full"), skip(design, "Full", room=cv.SUBTITLE_ROOM)
            shade = [next(op for op in found.ops if op.get("slot") == "overlay") for found in (low, high)]
            self.assertEqual([op["tex"] for op in shade], [low_tex, high_tex])
            self.assertAlmostEqual(shade[0]["rect"][1] + shade[0]["rect"][3], cv.SCREEN_H)  # from the foot of the screen
            # seen on the box: the shade of the raised dialog lay over the subtitles
            end = shade[1]["rect"][1] + shade[1]["rect"][3]
            self.assertTrue(high.top + high.height <= end <= high.top + high.height + 13, design)
            self.assertLess(shade[1]["rect"][1], high.top)
            self.assertAlmostEqual(shade[0]["rect"][1] - shade[1]["rect"][1], foot(high) - foot(low), places=3)  # it reaches as far over it

    def test_a_chosen_shade_leaves_the_subtitles_alone_too(self):
        for kind in ("Square", "Round", "Band", "Glow"):
            for place in ("BottomLeft", "Bottom", "BottomRight"):
                for fade in (False, True):
                    found = skip("Stack", "Full", place, overlay=kind, overlay_gradient=fade, room=cv.SUBTITLE_ROOM)
                    for op in found.ops:
                        if str(op.get("slot", "")).startswith("overlay"):
                            self.assertLessEqual(op["rect"][1] + op["rect"][3], found.top + found.height + 31, (kind, place, fade))
                            if "mid" in op["tex"]:
                                self.assertTrue(os.path.isfile(os.path.join(ROOT, "resources", "skins", "default", "media", "cv_ov_%s.png" % op["tex"])))


class OptionTests(unittest.TestCase):
    LAYOUT = types.SimpleNamespace(name="Stack", size=sl.SIZE_FULL)

    def options(self, on, showing, **more):
        asked = []

        def condition(text):
            asked.append(text)
            return showing

        with patch.object(scd.xbmc, "getCondVisibility", condition):
            found = scd.options_from(lambda _k, default: default, lambda key, default: on if key == KEY else default,
                                     self.LAYOUT, "fgd", "BottomRight", **more)
        return found.room, asked

    def test_only_when_switched_on_and_subtitles_are_shown(self):
        self.assertEqual(self.options(False, True), (0.0, []))
        self.assertEqual(self.options(True, False)[0], 0.0)
        self.assertEqual(self.options(True, True), (214.0, ["VideoPlayer.HasSubtitles + VideoPlayer.SubtitlesEnabled"]))

    def test_the_preview_shows_it_without_a_video(self):
        self.assertEqual(self.options(True, False, preview=True), (214.0, []))
        self.assertEqual(self.options(False, True, preview=True)[0], 0.0)

    def test_up_next_has_its_own_switch(self):
        with patch.object(scd.xbmc, "getCondVisibility", lambda _t: True):
            on = ncd.options_for(None, {nc.PREFIX + "subtitles": "true"}, "NCard")
            off = ncd.options_for(None, {KEY: True}, "NCard")
        self.assertEqual((on.room, off.room), (214.0, 0.0))
        with patch.object(scd.xbmc, "getCondVisibility", lambda _t: False):
            self.assertEqual(ncd.options_for(None, {nc.PREFIX + "subtitles": "true"}, "NCard").room, 0.0)
            self.assertEqual(ncd.options_for(None, {nc.PREFIX + "subtitles": "true", "_preview": True}, "NCard").room, 214.0)


class StudioTests(unittest.TestCase):
    def draft(self, **more):
        return dict(base.load_skip_dialog_draft(None), **dict({"skip_dialog_layout": "Stack", "skip_dialog_mode": "Full"}, **more))

    def why(self, draft):
        return dict(su.tab_rows_all(draft)[1])[base.ID_CV_SUBTITLES]

    def test_the_row_is_on_the_layout_tab_and_steps(self):
        self.assertIn(base.ID_CV_SUBTITLES, su.TAB_ROWS[1])
        self.assertIn(base.ID_CV_SUBTITLES, su.TOGGLE_ROWS)
        self.assertEqual(self.why(self.draft()), "")

        class Stepper(base.SkipDialogCustomize):
            def __init__(self, draft):  # pylint: disable=super-init-not-called
                self._draft, self.addon = draft, defaults_addon()

            def refresh_mockup(self):
                pass

        step = Stepper(self.draft())
        for wanted in (True, False):
            step._nudge(base.ID_CV_SUBTITLES, 1)
            self.assertIs(step._draft[KEY], wanted)
        self.assertEqual(base.draft_setting_payload(self.draft(**{KEY: True}))[KEY], "true")

    def test_dimmed_where_it_does_nothing_and_says_why(self):
        self.assertEqual(self.why(self.draft(skip_canvas_place="TopRight")), "bottom")
        self.assertEqual(self.why(self.draft(skip_canvas_place="Center")), "bottom")
        self.assertEqual(self.why(self.draft(skip_canvas_place="TopRight", skip_dialog_layout="Letterbox")), "")
        self.assertEqual(self.why(self.draft(skip_dialog_layout="Rail")), "design")  # Full: clear of them already
        self.assertEqual(self.why(self.draft(skip_dialog_type="Native")), "other")
        self.assertIn("bottom", su.WHY)
        item = ns.find(nc.PREFIX + "subtitles")
        draft = ns.default_draft()
        draft.update({app.KEY_LAYOUT: "CardA", nc.PREFIX + "place": "BottomLeft"})
        self.assertEqual(ns.why(draft, item), "")
        draft[nc.PREFIX + "place"] = "Top"
        self.assertEqual(ns.why(draft, item), "bottom")
        self.assertIn("bottom", ns.WHY)

    def test_the_preview_is_raised(self):
        layout = base.draft_layout(self.draft())
        drawings = [cv.draw(*base.preview_parts(defaults_addon(), self.draft(**{KEY: on}), layout, False)[:2]) for on in (False, True)]
        self.assertEqual(foot(drawings[1]) - foot(drawings[0]), 150)

    def test_a_preset_leaves_it_alone(self):
        self.assertNotIn(KEY, sp.DESIGN_DEFAULTS)
        self.assertNotIn(KEY, sp.whole_defaults())  # where the dialog stands stays yours


class SettingTests(unittest.TestCase):
    def test_off_until_asked_for(self):
        root = ET.parse(os.path.join(ROOT, "resources", "settings.xml")).getroot()
        found = {s.get("id"): s for s in root.iter("setting")}[KEY]
        self.assertEqual((found.findtext("default"), found.get("label"), found.get("help")), ("false", "49209", "49359"))

    def test_the_texts_are_in_every_language(self):
        folder = os.path.join(ROOT, "resources", "language")
        seen = {}
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name, "strings.po"), encoding="utf-8") as handle:
                text = handle.read()
            for sid in (49359, 49360):
                found = re.search(r'msgctxt "#%d"\s+msgid "(.*)"\s+msgstr "(.*)"' % sid, text)
                self.assertTrue(found and found.group(2), (name, sid))
                seen.setdefault(sid, set()).add(found.group(2))
        self.assertEqual([len(seen[sid]) for sid in (49359, 49360)], [11, 11])


if __name__ == "__main__":
    unittest.main()
