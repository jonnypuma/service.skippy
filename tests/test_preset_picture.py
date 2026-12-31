# -*- coding: utf-8 -*-
"""The painter of the preset walls: it draws a dialog as Kodi does, and what it showed to be wrong stays right."""
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_canvas as nc  # noqa: E402
import next_layouts as nl  # noqa: E402
import preset_picture as pp  # noqa: E402
import preset_pictures as saved  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_canvas_looks as looks  # noqa: E402
import skip_layouts as sl  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIN = os.path.join(ROOT, "resources", "skins", "default", "1080i", "SkipCanvas.xml")
BLUE = {  # a preset of the classic card, as a user saved it
    "button_focus_style": "button_focus_flat_blue.png", "hide_close_button": True, "progress_bar_style": "progress_mid_flat_blue.png",
    "show_progress_bar": True, "skip_button_format": "Skip + Type", "skip_card_enabled": True, "skip_card_style": "Flat",
    "skip_dialog_mode": "Full",
}


def every_design():
    """``(options, texts, draw)`` of every design in every size and look."""
    for draw, names, falling, words in ((cv.draw, [d[0] for d in cv.DESIGNS], False, pp.skip_texts()),
                                        (nc.draw, [d[1] for d in nc.DESIGNS], True, pp.next_texts())):
        for name in dict.fromkeys(names):
            for size in cv.SIZES:
                for code in looks.LOOKS:
                    yield cv.Options(design=name, look=code, size=size, falling=falling), words, draw


def shared(one, other) -> float:
    """How much of ``one`` lies under ``other``."""
    wide = min(one[0] + one[2], other[0] + other[2]) - max(one[0], other[0])
    high = min(one[1] + one[3], other[1] + other[3]) - max(one[1], other[1])
    return max(0, wide) * max(0, high) / float(one[2] * one[3])


class OrderTests(unittest.TestCase):
    def test_the_painter_follows_the_order_of_the_skin_file(self):
        """Kodi draws the places of the file one after the other, whatever order a design names them in."""
        ids = [int(control.get("id")) for control in ET.parse(SKIN).getroot().iter("control") if control.get("id")]
        places = [(ids.index(cv.SLOT_IDS[name]), name) for name in pp.ORDER if cv.SLOT_IDS.get(name) in ids]
        self.assertGreater(len(places), 50)
        self.assertEqual([name for _at, name in sorted(places)], [name for _at, name in places])

    def test_every_place_a_design_uses_has_its_rank(self):
        for options, words, draw in every_design():
            for op in draw(options, words).ops:
                if op["t"] in ("slot", "fillslot"):
                    self.assertIn(op["slot"], pp._RANK, options)

    def test_no_picture_lies_under_a_button_or_a_board(self):
        """8.50.0: the poster under Skip in the edge-to-edge looks, the clapperboard's episode picture under its board."""
        scene = pp._open(pp.art("now.jpg"))
        covered = set()
        for options, words, draw in every_design():
            ops = pp._Painter(draw(options, words), options, words, scene, "skip")._ops()
            for index, op in enumerate(ops):
                if op["t"] not in ("pic", "frame") or op.get("shape") == "back":
                    continue
                for over in ops[index + 1:]:
                    solid = (over["t"] == "button" and not over.get("bare") and not over.get("ghost")
                             or over["t"] == "rect" and (over.get("color") or (0, 0, 0, 255))[3] > 100
                             or over["t"] == "slot" and str(over.get("slot")).startswith(("plate", "cut", "box")))
                    if solid and shared(op["rect"], over["rect"]) > 0.12:
                        covered.add((options.design, options.size, options.look))
        self.assertEqual(sorted(covered), [])


class PaintTests(unittest.TestCase):
    def test_every_design_paints(self):
        """In one look each; tools/gen_preset_thumbs.py paints them all."""
        codes = list(looks.LOOKS)
        for index, name in enumerate(dict.fromkeys([d[0] for d in cv.DESIGNS])):
            picture = pp.skip_picture(cv.Options(design=name, look=codes[index % len(codes)]))
            self.assertEqual(picture.size, pp.TILE, name)
            self.assertGreater(len(picture.getcolors(200000) or ()), 500, name)
        for index, name in enumerate(dict.fromkeys([d[1] for d in nc.DESIGNS])):
            picture = pp.next_picture(cv.Options(design=name, look=codes[index % len(codes)], falling=True))
            self.assertEqual(picture.size, pp.TILE, name)

    def test_the_options_show(self):
        plain = pp.skip_picture(cv.Options())
        for changed in ({"corners": "Hard"}, {"zoom": 70}, {"close": False}, {"size": "Compact"}, {"kicker": False}):
            self.assertNotEqual(pp.skip_picture(cv.Options(**changed)).tobytes(), plain.tobytes(), changed)

    def test_brutal_does_not_write_black_on_black(self):
        look = looks.look("brutal", "Skin")
        for which in ("close", "skip"):
            _which, _focused, resting = cv.ghost_inks(look, which)
            self.assertFalse(cv._dark(resting))
        self.assertFalse(cv._dark(cv.bare_look(look, "Skin")["acc"]))


class SavedTests(unittest.TestCase):
    """The pictures of the presets a user saved."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        patch = mock.patch.object(saved, "_folder", lambda: self.folder.name)
        patch.start()
        self.addCleanup(patch.stop)
        self.addon = mock.Mock()
        self.addon.getAddonInfo.side_effect = lambda key: ROOT if key == "path" else "1.0.0"
        self.addon.getSetting.return_value = ""
        self.addon.getLocalizedString.return_value = ""

    def test_a_preset_of_the_classic_card_shows_the_card_it_gives(self):
        draft = saved.skip_draft({}, BLUE)
        self.assertEqual(draft[sl.KEY_LAYOUT], sl.DEFAULT_LAYOUT)
        tile = saved.tile("skip", self.addon, draft)
        self.assertEqual(list(tile), ["thumb", "paint"])  # the design's own picture until its own is painted

    def test_a_picture_is_painted_once(self):
        draft = saved.skip_draft({}, BLUE)
        path = saved.paint("skip", self.addon, draft)
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(saved.tile("skip", self.addon, draft), {"thumb": path})
        with mock.patch.object(saved, "_skip_parts", side_effect=AssertionError):
            self.assertEqual(saved.paint("skip", self.addon, draft), path)
        self.assertEqual(saved.kept("skip", self.addon, dict(draft, skip_canvas_zoom="70")), "")

    def test_an_up_next_look_is_painted_too(self):
        path = saved.paint("next", self.addon, {nl.KEY_LAYOUT: "CardA", nl.KEY_LAYOUT_LOOK: "fgd"})
        self.assertTrue(os.path.isfile(path))

    def test_the_popup_of_earlier_versions_has_no_picture(self):
        self.assertEqual(saved.tile("next", self.addon, {nl.KEY_LAYOUT: "Card"}), {})

    def test_without_pillow_the_design_s_picture_stays(self):
        with mock.patch.object(pp, "skip_picture", side_effect=ImportError("PIL")):
            self.assertEqual(saved.paint("skip", self.addon, saved.skip_draft({}, BLUE)), "")

    def test_the_painter_starts_with_the_page_on_screen_and_stops(self):
        tiles = [{"thumb": "a", "paint": ("skip", {"n": n})} if n != 1 else {"thumb": "b"} for n in range(4)]
        order = []
        with mock.patch.object(saved, "paint", side_effect=lambda _k, _a, draft: order.append(draft["n"]) or "p%d" % draft["n"]):
            shown = []
            painter = saved.Painter(self.addon, tiles, lambda index, path: shown.append((index, path)), first=2).start()
            painter.thread.join(5)
            self.assertEqual(order, [2, 3, 0])
            self.assertEqual(shown, [(2, "p2"), (3, "p3"), (0, "p0")])
            self.assertEqual(tiles[2], {"thumb": "p2"})
            late = saved.Painter(self.addon, [{"thumb": "a", "paint": ("skip", {"n": 9})}], None, wait=30).start()
            late.stop()
            late.thread.join(5)
            self.assertFalse(late.thread.is_alive())
            self.assertNotIn(9, order)

    def test_old_pictures_are_thrown_away(self):
        for index in range(saved.KEEP + 5):
            path = os.path.join(self.folder.name, "skip_%03d.jpg" % index)
            open(path, "wb").close()
            os.utime(path, (index, index))
        saved._prune(self.folder.name)
        self.assertEqual(len(os.listdir(self.folder.name)), saved.KEEP)
        self.assertNotIn("skip_000.jpg", os.listdir(self.folder.name))


if __name__ == "__main__":
    unittest.main()
