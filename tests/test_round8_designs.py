# -*- coding: utf-8 -*-
"""The designs of 8.50.0: Videotape, Clapperboard, Marquee, Comic, Instant photo, Ribbon, Camcorder, Brush stroke and Slant
(skip dialog and Up Next) and Front page (Up Next)."""

import copy
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import xbmcgui  # noqa: E402

import canvas_extras  # noqa: E402
import canvas_paint as paint  # noqa: E402
import canvas_type as ct  # noqa: E402
import next_canvas as nc  # noqa: E402
import next_canvas_dialog as ncd  # noqa: E402
import next_canvas_extras as nce  # noqa: E402
import next_canvas_round8 as n8  # noqa: E402
import next_layouts as nl  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_canvas_draw as draw  # noqa: E402
import skip_canvas_extras as sce  # noqa: E402
import skip_canvas_looks as looks  # noqa: E402
import skip_canvas_round8 as r8  # noqa: E402
import skip_layouts as sl  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "resources", "skins", "default", "media")
STILL = os.path.join(ROOT, "fanart.png")
SKIP = ("Tape", "Slate", "Marquee", "Comic", "Photo", "Ribbon", "Cam", "Brush", "Slant")
NEXT = tuple("N" + name for name in SKIP) + ("NFront",)
LONG = "The One Where Everybody Finds Out About the Mastermind and Nobody Says a Word"
EXTRAS = canvas_extras.Extras(rows=(("season", ("watched", "current", "next", "todo"), "2 episodes left"), ("stars", "How was it?", "Up to rate"),
                                    ("text", "Ends at 22:41")), stop="Stop after next", mark="Season finale", suffix="ends 22:41", stars=3,
                              small_stars=True)
WHOLE_SCREEN = (("Cam", "Full"), ("NCam", "Full"), ("NSlant", "Full"))


def skip(design, size="Full", texts=None, **more):
    return cv.draw(cv.Options(design=design, size=size, **more), texts or cv.Texts(land_thumb=STILL))


def next_texts(**more):
    rows = tuple(("S1 E%d" % number, title, "49 min", STILL) for number, title in ((3, "Fate"), (4, "The Mastermind"), (5, "Specters")))
    return nc.Texts(**dict(dict(thumb=STILL, now_thumb=STILL, before_thumb=STILL, queue=rows), **more))


def up_next(design, size="Full", texts=None, **more):
    return nc.draw(cv.Options(design=design, size=size, falling=True, **more), texts or next_texts())


def every(size=None):
    for design in SKIP + NEXT:
        for each in (size,) if size else cv.SIZES:
            yield design, each, (skip if design in SKIP else up_next)


def words(found) -> str:
    """All that a drawing says, whether as text or as painted letters."""
    return " ".join(str(op.get("reads") or op.get("text") or "") for op in found.ops).lower()


def inside(found) -> bool:
    return (found.left >= -1 and found.top >= -1 and found.left + found.width <= cv.SCREEN_W + 1
            and found.top + found.height <= cv.SCREEN_H + 1)


class RegisteredTests(unittest.TestCase):
    def test_every_design_has_three_sizes_and_a_name_in_both_lists(self):
        for name in SKIP:
            self.assertTrue(sl.is_canvas(name), name)
            self.assertIn(name, dict(sl.LAYOUT_NAMES))
            self.assertIn(name, sce.ROUND8)
        for stored, design, shown, _letter in n8.DESIGNS:
            self.assertEqual(dict(nl.LAYOUT_NAMES)[stored], shown)
            self.assertTrue(nl.is_drawn(stored), stored)
            self.assertEqual(nc.design_for(stored), design)
            self.assertIn(design, nce.ROUND8)
        for design, size, _draw in every():
            self.assertIn((design, size), cv._BUILDERS)

    def test_the_two_that_were_left_out_are_not_there(self):
        for name in ("Fuse", "Curtain"):
            self.assertNotIn(name, dict(sl.LAYOUT_NAMES))
            self.assertNotIn(name, dict(nl.LAYOUT_NAMES))

    def test_the_pictures_are_those_of_the_drawings(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import gen_canvas_round8

        self.assertEqual(gen_canvas_round8.stale(), [])


class DrawnTests(unittest.TestCase):
    def test_every_look_and_size(self):
        """Each has a button for the remote, and every picture it names is there."""
        have = set(os.listdir(MEDIA))
        for design, size, make in every():
            for look in looks.LOOKS:
                found = make(design, size, look=look)
                where = (design, size, look)
                self.assertTrue([op for op in found.ops if op["t"] == "button" and op["which"] == "skip"], where)
                self.assertTrue(inside(found), where)
                for op in found.ops:
                    name = op.get("tex")
                    if not name or name in ("shadow", "glow", "frame"):
                        continue
                    names = [name + "_1080.png", name + "_720.png"] if str(op.get("slot", "")).startswith("cut") else [name]
                    for each in names:
                        self.assertTrue(os.path.exists(each) if os.path.isabs(each) else each in have, where + (each,))

    def test_kodi_takes_every_motion_whole(self):
        """Kodi takes a motion apart at its spaces: none in a condition. A motion of no time that goes back stays at its
        end, so what only the answer shows must be let go of."""
        canvas = draw.Canvas(MagicMock(), "1080", MEDIA)
        shown = 0
        for design, size, make in every():
            for op in make(design, size).ops:
                for kind, motion in canvas._own_motion(op, True):
                    parts = motion.split(" ")
                    self.assertTrue(all("=" in part for part in parts), (design, size, motion))
                    self.assertEqual(motion.count("["), motion.count("]"))
                    if op.get("answers") and "condition=!" in motion:
                        shown += 1
                        self.assertIn("reversible=false", parts, (design, size))
        self.assertGreater(shown, 5)

    def test_every_place(self):
        for design, size, make in every():
            for place in cv.PLACES:
                self.assertTrue(inside(make(design, size, place=place)), (design, size, place))

    def test_long_words_stay_on_the_screen(self):
        for design, size, make in every():
            texts = cv.Texts(kicker="Preview of the next episode", show=LONG, playing=LONG, skip="Skip the preview of the next episode",
                             land_thumb=STILL, countdown="12:34") if make is skip else next_texts(title=LONG, show=LONG, countdown="12:34")
            self.assertTrue(inside(make(design, size, texts=texts)), (design, size))

    def test_without_pictures(self):
        for design, size, make in every():
            found = make(design, size, texts=cv.Texts() if make is skip else nc.Texts())
            self.assertTrue(inside(found), (design, size))
            self.assertFalse([op for op in found.ops if op["t"] in ("pic", "frame") and not op.get("src")], (design, size))

    def test_without_pillow_the_words_are_still_there(self):
        """A box whose Python has no Pillow: plain letters of the skin."""
        with patch.object(ct, "_keep", return_value=None):
            for design, size, make in every():
                found = make(design, size)
                words = " ".join(str(op.get("text", "")) for op in found.ops if op["t"] == "text").lower()
                self.assertTrue(inside(found), (design, size))
                self.assertTrue(words.strip(), (design, size))

    def test_the_time_is_shown(self):
        """In every size, but on the smallest camcorder (its battery says it)."""
        for design, size, make in every():
            if size == "Minimal" and design in ("Cam", "NCam"):
                continue
            found = make(design, size)
            timed = [op for op in found.ops if op.get("fmt") or op["t"] == "digits" or op.get("key") in ("countdown", "skip_time")]
            self.assertTrue(timed, (design, size))

    def test_what_a_switch_leaves_out(self):
        for design, _size, make in every("Full"):
            found = make(design, close=False)
            self.assertFalse([op for op in found.ops if op.get("which") == "close" or op.get("key") == "close_icon"], design)
        for design in ("NTape", "NSlate", "NPhoto", "NFront"):
            self.assertTrue([op for op in up_next(design, credits=True).ops if op.get("which") == "more"], design)


class ExtrasTests(unittest.TestCase):
    def test_they_stay_on_the_screen(self):
        for design, size, make in every():
            for place in ("BottomRight", "BottomLeft", "TopRight", "BottomCenter"):
                texts = next_texts() if make is up_next else cv.Texts(land_thumb=STILL)
                texts.extras = copy.deepcopy(EXTRAS)
                found = make(design, size, texts=texts, place=place)
                for op in found.ops:
                    if op["t"] not in ("text", "button", "hot") or op.get("hidden"):
                        continue
                    x, y, w, h = op["rect"]
                    self.assertTrue(-8 <= x and x + w <= cv.SCREEN_W + 8 and y + h <= cv.SCREEN_H + 8 and y >= -8,
                                    (design, size, place, op.get("key") or op.get("which"), op["rect"]))

    def test_the_lines_are_there(self):
        for design in NEXT:
            for size in cv.SIZES:
                texts = next_texts()
                texts.extras = copy.deepcopy(EXTRAS)
                found = up_next(design, size, texts)
                said = " ".join(str(op.get("text", "")) for op in found.ops)
                self.assertIn("22:41", said, (design, size))
                hot = [op for op in found.ops if op["t"] == "hot" and op.get("name") == "rate"]
                self.assertEqual(len(hot), 0 if size == "Minimal" else 1, (design, size))
                if size == "Full":
                    self.assertIn("SEASON FINALE", said, design)
                    self.assertTrue([op for op in found.ops if op.get("which") == "last"], design)
                elif (design, size) not in canvas_extras.SAY_NEXT:
                    self.assertIn("Season finale", said, (design, size))

    def test_the_lines_over_a_design_move_all_of_it(self):
        """The white of a photo and a stroke of paint reach over the design's own edge: they stayed behind."""
        for design in NEXT:
            if design not in canvas_extras.ABOVE:
                continue
            plain, texts = up_next(design), next_texts()
            texts.extras = canvas_extras.Extras(rows=(("text", "Ends at 22:41"),))
            lined = up_next(design, texts=texts)
            moved = {round(new["rect"][1] - old["rect"][1] - lined.top + plain.top, 1)
                     for old, new in zip(plain.ops, lined.ops) if old["t"] == new["t"] and not old.get("abs")}
            self.assertEqual(len(moved), 1, (design, moved))

    def test_the_slanted_edge_does_not_cover_the_words(self):
        for extras in (None, copy.deepcopy(EXTRAS)):
            texts = next_texts()
            texts.extras = extras
            for op in up_next("NSlant", texts=texts).ops:
                if op["t"] in ("text", "digits") or op.get("reads"):
                    x, y, _w, h = op["rect"]
                    edge = n8.EDGE_AT + (cv.SCREEN_H - y - h / 2.0) * 0.3 + 8  # where the coloured line ends
                    self.assertGreater(x, edge, (op.get("key"), op.get("reads"), op["rect"], bool(extras)))

    def test_stop_after_next_stands_beside_the_other_buttons(self):
        for design in NEXT:
            texts = next_texts()
            texts.extras = canvas_extras.Extras(stop="Stop after next")
            found = up_next(design, texts=texts, close=True)
            places = {op["which"]: op["rect"] for op in found.ops if op["t"] == "button"}
            x, y, w, h = places["last"]
            for which in ("skip", "close"):
                if which in places:
                    ox, oy, ow, oh = places[which]
                    self.assertTrue(x >= ox + ow - 1 or ox >= x + w - 1 or y >= oy + oh - 1 or oy >= y + h - 1, (design, which, places))

    def test_the_time_saved_stands_with_the_skip_dialogs(self):
        for design in SKIP:
            texts = cv.Texts(land_thumb=STILL)
            texts.extras = canvas_extras.Extras(rows=(("text", "[B]4 min[/B] skipped this season"),), before="4 min saved")
            self.assertTrue([op for op in skip(design, texts=texts).ops if "4 min" in str(op.get("text"))], design)
            self.assertTrue([op for op in skip(design, "Compact", texts=texts).ops if "4 min saved" in str(op.get("text"))], design)


class MotionTests(unittest.TestCase):
    def test_the_ribbon_hangs_from_the_edge(self):
        for design, make in (("Ribbon", skip), ("NRibbon", up_next)):
            for size in cv.SIZES:
                found = make(design, size)
                self.assertAlmostEqual(found.top, 0.0, delta=1.0)
                self.assertLess(found.climb[1], 0)

    def test_a_preview_keeps_the_slanted_edge_inside_its_small_screen(self):
        """The Studio's small screen cannot cut off what leaves it."""
        found = up_next("NSlant")
        for op in found.ops:
            rested = cv.at_rest(op, found.rest)
            x, _y, w, _h = rested["rect"]
            self.assertGreaterEqual(x, 0, op)
            self.assertLessEqual(x + w, cv.SCREEN_W + 1, (op.get("key"), op["t"], rested["rect"]))

    def test_at_the_end_the_edge_is_where_the_words_still_fit(self):
        found = up_next("NSlant")
        left = min(op["rect"][0] for op in found.ops if op["t"] == "button")
        self.assertGreater(left + found.climb[0], 0)


class WordsTests(unittest.TestCase):
    def setUp(self):
        self.addon = MagicMock()
        self.addon.getLocalizedString.return_value = ""
        self.addon.getSetting.return_value = ""

    def test_a_language_without_letters_in_a_typeface(self):
        """Greek has no letters in some of them: the words come in the skin's own font."""
        texts = cv.Texts(kicker="\u0395\u03b9\u03c3\u03b1\u03b3\u03c9\u03b3\u03ae", skip="\u03a0\u03b1\u03c1\u03ac\u03bb\u03b5\u03b9\u03c8\u03b7", land_thumb=STILL)
        for design in SKIP:
            for size in cv.SIZES:
                self.assertTrue(inside(skip(design, size, texts=copy.copy(texts))), (design, size))

    def test_greek_is_given_its_room(self):
        word = "\u0391\u03bd\u03b1\u03ba\u03b5\u03c6\u03b1\u03bb\u03b1\u03af\u03c9\u03c3\u03b7"
        self.assertGreater(r8.plain_width(word, 40), cv.estimate(word, 40, True) * 1.15)
        self.assertAlmostEqual(r8.plain_width("Rappel", 40), cv.estimate("Rappel", 40, True) + 6, delta=20)
        ops = []
        r8.say(ops, 0, 0, 180, word, 40, r8.WHITE, bold=True)
        self.assertLessEqual(r8.plain_width(word, ops[0]["size"]), 184)

    def test_a_front_page_in_greek_has_its_plot_and_its_column(self):
        texts = next_texts(also_word="\u0395\u03c0\u03af\u03c3\u03b7\u03c2", paper_name="\u03a4\u03bf \u0392\u03c1\u03b1\u03b4\u03b9\u03bd\u03cc")
        found = up_next("NFront", texts=texts)
        self.assertEqual([op["text"] for op in found.ops if op["t"] == "para"], [texts.plot])
        self.assertIn(texts.also_word.lower(), words(found))

    @unittest.skipUnless(ct.can_write("\u00dc", "anton"), "no Pillow")
    def test_a_capital_keeps_its_dots(self):
        """The dots of a capital \u00dc stand over the line of letters: the picture is higher then, the letters stay in place."""
        from PIL import Image

        for name, size, line in (("anton", 104, 1.0), ("comic", 38, 1.0), ("oswald", 40, 1.0), ("race", 118, 1.0)):
            plain, dotted = ct.word("U", name, size, line, whole=True), ct.word("\u00dc", name, size, line, whole=True)
            with Image.open(dotted["path"]) as high, Image.open(plain["path"]) as low:
                box, low_box = high.getchannel("A").getbbox(), low.getchannel("A").getbbox()
            self.assertGreater(box[1], 0, name)  # nothing is cut off at the edge
            self.assertAlmostEqual(box[3] - dotted["rise"], low_box[3] - plain["rise"], delta=1)
        for made in (paint.loose("\u00dc", "anton", 104), paint.on_screen("\u00dc", 40, r8.WHITE, "tape")):
            with Image.open(made["path"]) as high:
                letters = high.getchannel("A").point([0] * 128 + [255] * 128)  # (the camcorder's have a glow round them)
            self.assertGreater(letters.getbbox()[1], 0)

    def test_a_long_word_gets_a_wider_button(self):
        for design in ("Tape", "Slate", "Marquee", "Slant"):
            wide = [next(op["rect"][2] for op in skip(design, "Compact", texts=cv.Texts(skip_word=word)).ops
                         if op["t"] == "button" and op["which"] == "skip") for word in ("Skip", "\u00dcberspringen")]
            self.assertGreater(wide[1], wide[0], design)

    def test_words_on_the_stroke_can_be_read_when_it_has_dried(self):
        """Brush stroke: a rim of the paint stays round the letters until they go."""
        for draw_it, designs in ((skip, ("Brush",)), (up_next, ("NBrush",))):
            for size in cv.SIZES:
                found = draw_it(designs[0], size, accent=(231, 176, 75, 255))
                texts = [op for op in found.ops if op["t"] == "text" and not str(op.get("key") or "").startswith(("skip", "close", "more"))]
                self.assertTrue(texts)
                for op in texts:
                    self.assertEqual(op.get("rim"), (231, 176, 75, 255), (designs, size, op["text"]))
                lives = [id(op["live"]) for op in found.ops if op.get("live")]
                self.assertEqual(len(lives), len(set(lives)))  # each keeps what it showed last
        self.assertLess(paint.DRY_FROM, 0)  # it is whole at the start
        self.assertGreater(r8.dries_at(220, 960), 0.35)

    def test_the_words_of_the_small_stroke_stay(self):
        found = skip("Brush", "Minimal", texts=cv.Texts(percent=99.0))
        self.assertFalse([op for op in found.ops if (op.get("live") or {}).get("kind") == "until"])

    def test_a_light_accent_is_read_on_a_light_ground(self):
        gold, cream = (231, 176, 75, 255), (247, 241, 226, 255)
        self.assertLess(r8.contrast(gold, cream), 2)
        self.assertGreaterEqual(r8.contrast(r8.legible(gold, cream), cream), 3.2)
        self.assertEqual(r8.legible((120, 20, 20, 255), cream), (120, 20, 20, 255))  # dark enough as it is
        self.assertGreaterEqual(r8.contrast(r8.legible((40, 20, 80, 255), (20, 20, 24, 255)), (20, 20, 24, 255)), 3.2)
        for look in cv.looks.LOOKS if hasattr(cv.looks, "LOOKS") else ("fgf", "fgd"):
            k = r8.marquee_of(cv.Options(design="Marquee", look=look, accent=gold))
            self.assertGreaterEqual(r8.contrast(k["red"], k["bg"]), 3.2, look)
            k = n8.news_of(cv.Options(design="NFront", look=look, accent=gold))
            self.assertGreaterEqual(r8.contrast(k["red"], k["bg"]), 3.2, look)

    @unittest.skipUnless(ct.can_write("S", "figtree"), "no Pillow")
    def test_a_word_stands_in_the_middle_of_its_button(self):
        for words in ("Skip Intro", "Skip", "MMMM", "illi"):
            ops, wide = [], r8.key_width(words, 28, cv.Options(design="Photo"), pad=30)
            k = r8.photo_of(cv.Options(design="Photo"))
            r8.key(ops, "skip", 0, 0, wide, 74, k, cv.Options(design="Photo"), words, r8.SKIP_I, 28, 37)
            icon = next(op for op in ops if op.get("key") == "skip_icon")["rect"]
            label = next(op for op in ops if op.get("key") == "skip_label")
            before, after = icon[0], wide - label["rect"][0] - ct.width(words, "figtree", label["size"])
            self.assertLess(abs(before - after), 8, words)

    def test_the_board_of_up_next_keeps_its_time(self):
        """Nothing takes its place there when the board is shut; on the skip dialog that is Cut."""
        for size in ("Full", "Compact"):
            for found, gone in ((skip("Slate", size), True), (up_next("NSlate", size), False)):
                times = [op for op in found.ops if str(op.get("key") or "").startswith("slate_time")]
                self.assertTrue(times)
                self.assertEqual([bool(op.get("yields")) for op in times], [gone] * len(times), size)
                self.assertEqual(any(op.get("answers") for op in found.ops), gone)

    def test_no_space_before_a_comma(self):
        self.assertEqual(r8.timed_width("%s, bis", "0:54", "comic", 40), r8.time_width("0:54", "comic", 40) + r8.width_of(", bis", "comic", 40))

    def test_nothing_starts_at_the_end_of_a_show(self):
        episode = {"title": "Sommerso", "showtitle": "Ripley", "season": 1, "episode": 3, "file": "x.mkv", "episodeid": 5,
                   "show_end": {"show": "Last Samurai Standing", "state": "finished", "ended": True, "tvshowid": 0, "userrating": 0}}
        for design in nce.ROUND8:
            options = cv.Options(design=design)
            special = ncd.notice.of(episode)
            drawn, options = special.design_for(design, options, episode)
            self.assertEqual(drawn, design)
            texts = ncd.texts_for(self.addon, episode, "0:20", 20, 50.0)
            special.word(self.addon, texts, episode, drawn)
            nce.fill(self.addon, texts, drawn, episode, [episode])
            for words in (texts.next_in, texts.coming_up, texts.next_issue, texts.starts_short, texts.in_word):
                self.assertTrue(words.startswith("Ends in"), (design, words))
            self.assertEqual(texts.scene_next, "Continue watching")

    def test_still_watching_is_asked(self):
        for design in nce.ROUND8:
            for size in cv.SIZES:
                texts = ncd.texts_for(self.addon, {"title": "Fate", "season": 1, "episode": 3}, "0:20", 20, 50.0, still_watching=True)
                nce.fill(self.addon, texts, design, {"title": "Fate", "season": 1, "episode": 3}, [])
                nce.ask(texts, design, size)
                self.assertEqual(texts.question, "Still watching?")
                said = words(up_next(design, size, texts))
                if (design, size) not in (("NRibbon", "Minimal"), ("NComic", "Minimal")):  # those have room for the answer only
                    self.assertEqual(said.count("still watching?"), 1, (design, size, said))

    def test_the_further_episodes_are_of_this_season(self):
        rows = (("S1 E5", "Specters", "", ""), ("S1 E6", "Mortal Combat", "", ""), ("S2 E1", "Again", "", ""))
        self.assertEqual(n8.also(nc.Texts(queue=rows)), ("6. Mortal Combat",))

    def test_what_is_playing(self):
        labels = {"VideoPlayer.Season": "1", "VideoPlayer.Episode": "2", "VideoPlayer.TVShowTitle": "Ripley", "VideoPlayer.Title": "Sette"}
        with patch.object(sce, "_info", side_effect=lambda name: labels.get(name, "")):
            texts = cv.Texts()
            sce._playing(texts)
            self.assertEqual((texts.episode, texts.show, texts.playing), ("S1 E2", "Ripley", "Sette"))
            labels.clear()
            labels["VideoPlayer.Title"] = "Lawrence of Arabia"
            sce._playing(texts)
            self.assertEqual((texts.episode, texts.show, texts.playing), ("", "Lawrence of Arabia", ""))

    def test_the_episode_before_the_one_that_plays(self):
        rows = [{"episode": number, "title": "T%d" % number, "thumbnail": "image://%d/" % number} for number in (3, 1, 2, 4)]
        module = types.SimpleNamespace(jsonrpc=lambda *_args, **_more: {"result": {"episodes": rows}})
        nce._BEFORE.clear()
        with patch.dict(sys.modules, {"remote_http": module}):
            self.assertEqual(nce.before({"tvshowid": 7, "season": 1, "episode": 4}), ("image://2/", "T2"))
            self.assertEqual(nce.before({"tvshowid": 7, "season": 1, "episode": 2}), ("", ""))
        nce._BEFORE.clear()


class PaintTests(unittest.TestCase):
    def test_every_way_of_printing(self):
        for way in paint.PRINTS:
            self.assertTrue(paint.printed(STILL, 160, 90, way), way)
        self.assertTrue(paint.printed(STILL, 160, 90, "plain", 12, (False, False, False, True)))
        self.assertTrue(paint.slanted(STILL, 290, 150, 47))
        self.assertTrue(paint.comic_panel(STILL, 300, 170, 15, "comic", (0, 0, 0, 255), (255, 255, 255, 255), (40, 160, 230, 255)))
        self.assertTrue(paint.torn(STILL, 520, 330))

    def test_a_picture_that_cannot_be_read(self):
        self.assertIsNone(paint.printed("nowhere.jpg", 160, 90, "plain"))
        found = up_next("NTape", texts=next_texts(thumb="nowhere.jpg"))
        self.assertTrue([op for op in found.ops if op["t"] == "frame" and op.get("src") == "nowhere.jpg"])

    def test_the_front_page(self):
        k = n8.printed_look(n8.news_of(cv.Options(design="NFront", look="paper")))
        page = paint.front_page("The Evening Episode", ("Ripley", "Season 1, episode 3", "49 min"), "FATE", STILL,
                                "The organizers bet on which contestant will reach the next checkpoint first.", "Also this season",
                                ("4. The Mastermind",), k)
        self.assertGreater(page["height"], page["foot"])
        self.assertTrue(os.path.exists(page["path"]))
        self.assertIsNone(paint.front_page("\u041a\u0438\u043d\u043e \u4e2d", (), "X", STILL, "", "", (), k))  # letters it does not have


class EngineTests(unittest.TestCase):
    def test_a_part_at_rest(self):
        op = {"t": "img", "tex": "a", "rect": (10, 20, 30, 40), "pivot": (15, 25), "small": {"tex": "b"}}
        self.assertEqual(cv.at_rest(op, (5, -5)), {"t": "img", "tex": "b", "rect": (15, 15, 30, 40), "pivot": (20, 20), "small": {"tex": "b"}})
        self.assertEqual(op["rect"], (10, 20, 30, 40))

    def test_every_design_goes_onto_a_window(self):
        """The real dialog and the preview copy of the Studio."""
        for name in ("ControlImage", "ControlLabel", "ControlTextBox", "ControlButton"):
            patcher = patch.object(xbmcgui, name, MagicMock(), create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        for offset in (0, cv.MOCK_OFFSET):
            for design, size, make in every():
                window = MagicMock()
                canvas = draw.Canvas(window, "1080", MEDIA, offset=offset, prefix="cv_mock" if offset else "cv")
                texts = cv.Texts(land_thumb=STILL) if make is skip else next_texts()
                canvas.draw(cv.Options(design=design, size=size), texts, build=None if make is skip else nc.draw)
                canvas.set_focus("close")
                canvas.set_left(3)
                self.assertTrue(window.addControls.called or window.addControl.called, (design, size, offset))


if __name__ == "__main__":
    unittest.main()
