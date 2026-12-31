# -*- coding: utf-8 -*-
"""The painter of the preset walls: it draws a dialog as Kodi does, and what it showed to be wrong stays right."""
import os
import sys
import unittest
import xml.etree.ElementTree as ET

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(1, os.path.join(ROOT, "tools"))

import next_canvas as nc  # noqa: E402
import preset_picture as pp  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_canvas_looks as looks  # noqa: E402

SKIN = os.path.join(ROOT, "resources", "skins", "default", "1080i", "SkipCanvas.xml")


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


if __name__ == "__main__":
    unittest.main()
