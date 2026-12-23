# -*- coding: utf-8 -*-
"""The designs of 8.42.0: Island, Film leader, Ticket and Frame (skip dialog and Up Next), Title card, Departure board
and Page corner (Up Next), and the Undo of the Island."""

import copy
import os
import types
import unittest
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import canvas_extras  # noqa: E402
import next_canvas as nc  # noqa: E402
import next_canvas_dialog as ncd  # noqa: E402
import next_canvas_extras as nce  # noqa: E402
import next_layouts as nl  # noqa: E402
import next_studio as ns  # noqa: E402
import service_loop_skip as loop  # noqa: E402
import skip_canvas as cv  # noqa: E402
import skip_canvas_dialog as scd  # noqa: E402
import skip_canvas_round7 as r7  # noqa: E402
import skip_layouts as sl  # noqa: E402
import skip_undo  # noqa: E402
import skippy_stats as stats  # noqa: E402
from segment_item import SegmentItem  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOTH = ("Island", "Leader", "Ticket", "Frame")
NEXT = {"Island": "NIsland", "Leader": "NLeader", "Ticket": "NTicket", "Frame": "NFrame", "TitleCard": "NTitle", "Board": "NBoard",
        "Page": "NPage"}
LONG = "The One Where Everybody Finds Out About the Mastermind and Nobody Says a Word"
EXTRAS = canvas_extras.Extras(rows=(("season", ("watched", "current", "next", "todo"), "2 episodes left"), ("stars", "How was it?", "Up to rate")),
                              stop="Stop after next", suffix="ends 22:41", stars=3, small_stars=True)


def skip(design, size="Full", texts=None, **more):
    return cv.draw(cv.Options(design=design, size=size, **more), texts or cv.Texts())


def up_next(design, size="Full", texts=None, **more):
    return nc.draw(cv.Options(design=design, size=size, falling=True, **more), texts or nc.Texts())


def inside(found) -> bool:
    return (found.left >= -1 and found.top >= -1 and found.left + found.width <= cv.SCREEN_W + 1
            and found.top + found.height <= cv.SCREEN_H + 1)


class RegisteredTests(unittest.TestCase):
    def test_the_skip_dialog_has_the_four(self):
        for name in BOTH:
            self.assertTrue(sl.is_canvas(name), name)
            self.assertIn(name, dict(sl.LAYOUT_NAMES))
            for size in cv.SIZES:
                self.assertIn((name, size), cv._BUILDERS)

    def test_up_next_has_all_seven(self):
        for stored, design in NEXT.items():
            self.assertIn(stored, nl.DRAWN_LAYOUTS)
            self.assertIn(stored, dict(nl.LAYOUT_NAMES))
            self.assertEqual(nc.design_for(stored), design)

    def test_auto_is_the_first_way_to_come(self):
        self.assertEqual(sl.APPEARS[0], "Auto")
        self.assertEqual(cv.appear_of(cv.Options(design="Island")), "Grow")
        self.assertEqual(cv.appear_of(cv.Options(design="Stack")), "Fade")
        self.assertEqual(cv.appear_of(cv.Options(design="Island", appear="Rise")), "Rise")


class DrawingTests(unittest.TestCase):
    def test_long_words_stay_on_the_screen(self):
        for look in ("fgd", "paper", "aeo", "brutal"):
            for size in cv.SIZES:
                for name in BOTH:
                    texts = cv.Texts(kicker=LONG, skip="Skip " + LONG[:30], title=LONG, countdown="1:12:45")
                    self.assertTrue(inside(skip(name, size, texts, look=look)), (name, size, look))
                for design in NEXT.values():
                    texts = nc.Texts(title=LONG, show=LONG, countdown="1:12:45", seconds="4365")
                    self.assertTrue(inside(up_next(design, size, texts, look=look)), (design, size, look))

    def test_the_extras_stay_on_the_screen(self):
        for size in cv.SIZES:
            for design in NEXT.values():
                found = up_next(design, size, nc.Texts(extras=EXTRAS))
                self.assertTrue(inside(found), (design, size))
                if size == "Full":
                    self.assertTrue(any(op["t"] == "button" and op["which"] == "last" for op in found.ops), design)
                    self.assertTrue(any(op["t"] == "hot" and op["name"] == "rate" for op in found.ops), design)

    def test_the_board_keeps_the_colours_of_its_rows(self):
        # seen on the box: the frame went to the chosen row and the colours stayed behind, they were lost with the placing
        found = up_next("NBoard", texts=nc.Texts(queue=(("S1 E3", "Fate", "", ""), ("S1 E4", "The Mastermind", "", ""))))
        self.assertEqual(len(found.colours), 2)
        self.assertNotEqual(*found.colours)
        by_row = {op["row"]: op["color"] for op in found.ops if op.get("row") is not None}
        self.assertEqual((by_row[0], by_row[1]), found.colours)

    def test_the_time_saved_has_a_line_of_its_own_in_the_skip_dialogs(self):
        # seen in the Studio on the box: it was squeezed over the button, in two lines with the second cut off
        words = canvas_extras.Extras(rows=(("text", "[B]4 min[/B] skipped this season"),))
        for design in BOTH:
            found = skip(design, texts=cv.Texts(extras=words))
            line = found.find("extra_line")
            self.assertIsNotNone(line, design)
            self.assertLess(cv.estimate("4 min skipped this season", line["size"]), line["rect"][2], design)
            x, y, w, h = line["rect"]
            for op in found.ops:
                if op is not line and op["t"] == "text":
                    ox, oy, ow, oh = op["rect"]
                    self.assertFalse(x < ox + ow and ox < x + w and y + 4 < oy + oh and oy + 4 < y + h, (design, op.get("key"), op["text"]))

    def test_a_preview_keeps_the_page_inside_its_small_screen(self):
        import skip_canvas_draw as draw

        for size in cv.SIZES:
            found = up_next("NPage", size, texts=nc.Texts(thumb="x.jpg"))
            picture = next(op for op in found.ops if op["t"] == "pic")
            x, y, w, h = draw.Canvas._to_the_corner(picture)
            self.assertAlmostEqual(x + w, cv.SCREEN_W)
            self.assertAlmostEqual(y + h, cv.SCREEN_H)
            self.assertGreater(picture["rect"][0] + picture["rect"][2], cv.SCREEN_W + 1)  # the dialog itself shows it past the edge
            for op in found.ops:
                if op.get("fly"):  # as large as it gets when it turns there
                    self.assertLessEqual((op["pivot"][1] - op["rect"][1]) * op["inside"] / 100.0, cv.SCREEN_H + 1, size)
        for name in ("SkipStudio.xml", "SkipCanvas.xml"):
            with open(os.path.join(ROOT, "resources", "skins", "default", "1080i", name), encoding="utf-8") as handle:
                text = handle.read()
            self.assertEqual("cv_mask_fe.png" in text, name == "SkipStudio.xml", name)

    def test_a_see_through_button_on_the_picture_has_dark_under_it(self):
        for draws, design in ((skip, "Frame"), (up_next, "NFrame")):
            for look, wanted in (("oled", 1), ("agl", 1), ("fgs", 1), ("fgd", 0), ("aeo", 0)):
                found = draws(design, "Compact", look=look)
                under = [op for op in found.ops if str(op.get("tex", "")).startswith("cv_bd_panel")]
                self.assertEqual(len(under), wanted, (design, look))

    def test_what_stands_on_the_page_goes_when_it_turns(self):
        for size in cv.SIZES:
            found = up_next("NPage", size, texts=nc.Texts(extras=EXTRAS))
            left = [op.get("key") or op["t"] for op in found.ops if not op.get("pivot") and not op.get("quick")]
            self.assertEqual(left, [], size)
        self.assertFalse([op for op in up_next("NIsland", texts=nc.Texts(extras=EXTRAS)).ops if op.get("quick")])

    def test_beside_the_finale_mark_the_time_keeps_its_room(self):
        marked = canvas_extras.Extras(mark="Season finale")
        found = up_next("NFrame", texts=nc.Texts(title="Fate", extras=marked))
        line = found.find("countdown_line")
        self.assertLessEqual(cv.estimate(line["text"], line["size"], line.get("bold", False)), line["rect"][2] + 1)
        self.assertIn("{cd}", line["fmt"])
        # at the right edge the mark stands where the line it replaces ended
        found = up_next("NLeader", texts=nc.Texts(title="Fate", extras=marked))
        chip = next(op for op in found.ops if op["t"] == "text" and op["text"] == "SEASON FINALE")
        title = found.find("title")
        self.assertAlmostEqual(chip["rect"][0] + chip["rect"][2], title["rect"][0] + title["rect"][2], delta=2)

    def test_a_file_without_art_gets_a_ticket_without_a_picture(self):
        import skip_canvas_extras as sce

        for icon in ("DefaultVideo.png", "image://DefaultVideo.png/", ""):
            with patch("skip_layout_dialog.playing_poster", return_value=icon), patch.object(sce, "logo_and_title", return_value=("", "Clip")):
                texts = cv.Texts()
                sce.fill(MagicMock(), texts, "Ticket", MagicMock(), None, 0)
                self.assertEqual(texts.poster, "", icon)
        with patch("skip_layout_dialog.playing_poster", return_value="image://poster.jpg/"), patch.object(sce, "logo_and_title", return_value=("", "Clip")):
            texts = cv.Texts()
            sce.fill(MagicMock(), texts, "Ticket", MagicMock(), None, 0)
            self.assertEqual(texts.poster, "image://poster.jpg/")

    def test_stop_after_next_stands_under_the_board_and_the_ticket(self):
        for design in ("NBoard", "NTicket"):
            found = up_next(design, texts=nc.Texts(extras=canvas_extras.Extras(stop="Stop after next")))
            last = next(op for op in found.ops if op["t"] == "button" and op["which"] == "last")
            for op in found.ops:
                if op["t"] in ("button", "hot") and op is not last:
                    self.assertLessEqual(op["rect"][1] + op["rect"][3], last["rect"][1], design)

    def test_the_lines_stand_on_the_page_over_its_button(self):
        found = up_next("NPage", texts=nc.Texts(extras=EXTRAS))
        play = next(op for op in found.ops if op["t"] == "button" and op["which"] == "skip")
        stars = next(op for op in found.ops if op.get("key") == "star0")
        meta = found.find("meta")
        self.assertGreater(stars["rect"][1], meta["rect"][1])
        self.assertLess(stars["rect"][1], play["rect"][1])
        self.assertAlmostEqual(found.left + found.width, cv.SCREEN_W, delta=1)  # it stays in its corner

    def test_the_letters_of_the_title_keep_their_size(self):
        plain, more = up_next("NTitle", "Compact"), up_next("NTitle", "Compact", nc.Texts(extras=EXTRAS))
        widths = [[round(op["rect"][2]) for op in found.ops if str(op.get("key", "")).startswith("letter")] for found in (plain, more)]
        self.assertEqual(widths[0], widths[1])

    def test_a_design_with_a_place_of_its_own(self):
        for place in ("BottomLeft", "Center", "TopRight"):
            for found in (skip("Island", place=place), up_next("NIsland", place=place)):
                self.assertAlmostEqual(found.top, 36, delta=1)
                self.assertAlmostEqual(found.left + found.width / 2.0, cv.SCREEN_W / 2.0, delta=1)
            self.assertAlmostEqual(up_next("NPage", place=place, room=214.0).top + up_next("NPage", place=place).height, cv.SCREEN_H, delta=1)

    def test_the_studio_says_so(self):
        reason = ns.WHY["design"] if hasattr(ns, "WHY") else "design"
        for stored, size, rows in (("Island", "Full", ("place", "distance")), ("Page", "Full", ("place", "distance", "subtitles")),
                                   ("TitleCard", "Full", ("place", "distance", "zoom", "subtitles")), ("Ticket", "Full", ())):
            draft = dict(ns.default_draft(), **{nl.KEY_LAYOUT: stored, "next_canvas_form": size})
            dimmed = [name for name in ("place", "distance", "zoom", "subtitles")
                      if ns.why(draft, ns.find("next_canvas_" + name)) in (reason, "design")]
            self.assertEqual(tuple(dimmed), rows, stored)

    def test_the_time_on_the_stub_can_be_switched_off(self):
        for found, has in ((skip("Ticket"), True), (skip("Ticket", time=False), False), (up_next("NTicket", time=False), False)):
            self.assertEqual(found.find("stub_time") is not None, has)


class WordTests(unittest.TestCase):
    EPISODE = {"season": 2, "episode": 5, "title": "Fate", "runtime": 3000}

    def texts(self, design, episode, queue=None):
        texts = nc.Texts(seconds="60", episode="S2 E5")
        nce.fill(None, texts, design, episode, queue)
        return texts

    def test_numbers_and_times(self):
        import datetime

        queue = [self.EPISODE, dict(self.EPISODE, episode=6), dict(self.EPISODE, episode=7, runtime=None), dict(self.EPISODE, episode=8)]
        with patch("next_episode_extras._twelve_hours", return_value=False):
            texts = self.texts("NBoard", self.EPISODE, queue)
        self.assertEqual((texts.season_number, texts.episode_number, texts.long_episode), ("2", "5", "Season 2, episode 5"))
        self.assertEqual(len(texts.board_times), 4)
        self.assertEqual(texts.board_times[3], "")  # not known: the one before it has no length
        first, second = [datetime.datetime.strptime(value, "%H:%M") for value in texts.board_times[:2]]
        self.assertEqual((second - first).seconds % 86400, 3000)
        self.assertEqual(texts.starts_at, texts.board_times[0])

    def test_a_film_has_no_episode(self):
        texts = nc.Texts(seconds="60", episode="")
        nce.fill(None, texts, "NTicket", {"title": "Dune"})
        self.assertEqual((texts.season_number, texts.episode_number, texts.long_episode), ("", "", ""))

    def test_nothing_starts_at_the_end_of_a_show(self):
        texts = self.texts("NTicket", dict(self.EPISODE, show_end={"show": "Dark"}))
        self.assertEqual((texts.starts_at, texts.board_times), ("", ()))

    def test_how_many_episodes(self):
        for design, size, count in (("NQueue", "Compact", 3), ("NBoard", "Full", 4), ("NBoard", "Compact", 0), ("NLeader", "Full", 2),
                                    ("NCard", "Full", 0)):
            self.assertEqual(ncd.queue_length(design, cv.Options(design=design, size=size)), count, (design, size))


class _Canvas:
    leave_ms = 0

    def __init__(self):
        self.focused, self.cleared = "skip", 0

    def clear(self):
        self.cleared += 1

    def set_focus(self, which):
        self.focused = which


class _Window(scd.Shrinks):
    def __init__(self):
        self._canvas, self.drawn, self.properties = _Canvas(), [], {}

    def setProperty(self, name, value):
        self.properties[name] = value

    def setFocusId(self, _cid):
        pass

    def _draw_form(self, small):
        self.drawn.append(small)


class IslandTests(unittest.TestCase):
    def test_it_goes_small_and_a_key_opens_it(self):
        window = _Window()
        with patch.object(scd.time, "monotonic") as now:
            now.return_value = 100.0
            window._form_start(cv.Options(design="Island"))
            now.return_value = 100.0 + r7.OPEN_SECONDS - 0.5
            window._form_tick()
            self.assertEqual(window.drawn, [])
            now.return_value = 100.0 + r7.OPEN_SECONDS + 0.1
            window._form_tick()
            self.assertEqual(window.drawn, [True])
            self.assertFalse(window._form_key(7))  # OK skips, small or not
            self.assertTrue(window._form_key(1))  # a direction only opens it
            self.assertEqual(window.drawn, [True, False])
            self.assertFalse(window._form_key(1))  # and moves the focus once it is open
        self.assertEqual(window.properties["skippy_dialog_ready"], "true")
        self.assertEqual(window.properties["skippy_dialog_out"], "")

    def test_other_designs_stay_as_they_are(self):
        for options in (cv.Options(design="Ticket"), cv.Options(design="Island", size="Minimal")):
            window = _Window()
            window._form_start(options)
            window._form_until = 0.0
            window._form_tick()
            self.assertEqual(window.drawn, [])

    def test_after_a_skip(self):
        found = skip("Island", "After", cv.Texts(kicker="Intro skipped", skip="Undo", skip_word=""))
        said = [op["text"] for op in found.ops if op["t"] == "text"]
        self.assertEqual(said, ["Intro skipped", "Undo"])
        self.assertEqual([op["which"] for op in found.ops if op["t"] == "button"], ["skip"])
        self.assertTrue(inside(skip("Island", "After", cv.Texts(kicker=LONG, skip="Undo", skip_word=""))))


class UndoTests(unittest.TestCase):
    def setUp(self):
        self.kept = (copy.deepcopy(stats._cache), stats._flush)
        stats._flush = lambda *a, **k: None

    def tearDown(self):
        stats._cache, stats._flush = self.kept

    def test_the_skip_is_taken_out_of_the_statistics(self):
        stats.load_statistics()
        before = copy.deepcopy(stats._cache["skips"])
        stats.record_skip("intro", 88.0, title=("tv:1", "Dark"), season="1")
        stats.record_skip("intro", 60.0, title=("tv:1", "Dark"), season="1")
        stats.take_back_skip("intro", 60.0, title=("tv:1", "Dark"), season="1")
        self.assertEqual(stats._cache["skips"]["total"], before["total"] + 1)
        self.assertEqual(stats._cache["skips"]["by_title"]["tv:1"]["seconds_saved"], 88.0)
        stats.take_back_skip("intro", 88.0, title=("tv:1", "Dark"), season="1")
        self.assertEqual(stats._cache["skips"]["total"], before["total"])
        self.assertNotIn("tv:1", stats._cache["skips"]["by_title"])
        self.assertEqual(stats._cache["skips"]["by_type"], before["by_type"])

    def test_it_goes_back_and_does_not_ask_again(self):
        player = MagicMock()
        monitor = types.SimpleNamespace(prompted=set(), recently_dismissed=set(), skipped_to_nested_segment={"a": 1}, last_time=200.0,
                                        last_skipped_seg_id="a", last_skipped_seg_bounds=(1, 2), skippy_skipping_since=None)
        ctx = types.SimpleNamespace(monitor=monitor, player=player)
        with patch("skippy_stats.take_back_skip") as back:
            loop._undo_skip(ctx, None, "a", 46.5, ("intro", 88.0, None, None))
        player.seekTime.assert_called_once_with(46.5)
        back.assert_called_once_with("intro", 88.0, title=None, season=None)
        self.assertIn("a", monitor.recently_dismissed)
        self.assertIn("a", monitor.prompted)
        self.assertEqual(monitor.last_time, 46.5)
        self.assertEqual(monitor.skipped_to_nested_segment, {})

    def test_only_the_island_with_messages_on_offers_it(self):
        for layout, toast, offered in (("Island", True, True), ("Island", False, False), ("Stack", True, False)):
            with patch.object(skip_undo, "addon_get_setting_text", return_value=layout), \
                    patch.object(skip_undo, "addon_get_bool", return_value=toast), \
                    patch.object(skip_undo.threading, "Thread") as thread:
                self.assertEqual(skip_undo.show(None, None, "Intro", "Top", None, None), offered)
                self.assertEqual(thread.called, offered)


class BoardTests(unittest.TestCase):
    def test_up_and_down_go_along_the_rows(self):
        controls = {}

        def control(cid):
            return controls.setdefault(cid, MagicMock(name=str(cid)))

        found = up_next("NBoard", texts=nc.Texts(queue=(("S1 E3", "Fate", "49 min", ""),) * 4, extras=canvas_extras.Extras(stop="Stop after next")))
        window = types.SimpleNamespace(_canvas=types.SimpleNamespace(drawing=found, set_card=lambda _i: None), _nc_card=0,
                                       _nc_hiding=lambda: False, getControl=control)
        ncd.NextCanvasDialog._wire_board(window, None)
        order = [cv.ID_SKIP, cv.HOT_IDS["q2"], cv.HOT_IDS["q3"], cv.HOT_IDS["q4"], cv.BUTTON_IDS["last"]]
        for index, cid in enumerate(order):
            up, down, left, right = controls[cid].setNavigation.call_args[0]
            self.assertIs(up, controls[order[max(0, index - 1)]])
            self.assertIs(down, controls[order[min(4, index + 1)]])
            self.assertIs(left, controls[cid])
            self.assertIs(right, controls[cid])


class UndoAfterASkipTests(unittest.TestCase):
    """From the pressed Skip to the Island that offers Undo (or the message, for every other design)."""

    def skipped(self, has_undo, shown=True):
        segment = SegmentItem(0.0, 65.0, "intro", source="xml")
        monitor = MagicMock(playback_ready=True, prompted=set(), recently_dismissed=set(), skipped_to_nested_segment={},
                            cleared_parent_dismissals=set(), skip_dialog_modal_active=False, skippy_skipping_since=1.0,
                            last_skipped_seg_id=None, last_skipped_seg_bounds=None, last_ask_seg_id=None, last_ask_mono=None,
                            current_segments=[segment], _last_log_state={}, pending_undo=None, pending_per_show_override=None)
        player = MagicMock()
        player.isPlayingVideo.return_value = player.isPlaying.return_value = True
        player.getTime.return_value = 3.0
        ctx = MagicMock(monitor=monitor, player=player, icon_path="")
        ctx.should_suppress_segment_dialog.return_value = ctx.is_nested_segment.return_value = False
        ctx.skip_dialog_layout_suffix.return_value = "BottomRight"
        addon = MagicMock()
        addon.getAddonInfo.return_value = "/addon"
        with patch.multiple(
            loop, get_addon=MagicMock(return_value=addon), get_user_skip_mode=MagicMock(return_value="ask"),
            is_skip_enabled=MagicMock(return_value=True), addon_get_int=MagicMock(return_value=0),
            compute_skip_seek_destination_seconds=MagicMock(return_value=66.0), addon_get_setting_text=MagicMock(return_value="Full"),
            addon_get_bool=MagicMock(return_value=False), get_home_window=MagicMock(), mark_skippy_skipping=MagicMock(),
            maybe_prompt_per_show_override=MagicMock(), _record_skip_stats=MagicMock(return_value="counted"),
            SkipDialog=MagicMock(return_value=MagicMock(_skippy_dialog_result=66.0)), _has_undo=MagicMock(return_value=has_undo),
            _offer_undo=MagicMock(return_value=shown), _maybe_show_skip_toast=MagicMock(),
        ), patch("service_loop_skip.xbmc.getCondVisibility", return_value=False):
            loop.process_segment_skips(ctx, video="/v.mkv", playback_type="episode", show_dialogs=True, current_time=3.0,
                                       major_rewind_detected=False)
            return segment, monitor, loop._offer_undo.call_args_list, loop._maybe_show_skip_toast.call_count

    def test_the_island_offers_undo_in_place_of_the_message(self):
        segment, monitor, offered, messages = self.skipped(True)
        self.assertEqual((len(offered), messages), (1, 0))
        self.assertIs(offered[0].args[2], segment)
        self.assertEqual(offered[0].args[4:], (3.0, "counted"))  # back to where the skip was pressed
        self.assertIsNone(monitor.pending_undo)

    def test_the_message_comes_when_the_island_cannot(self):
        self.assertEqual([len(x) if isinstance(x, list) else x for x in self.skipped(True, shown=False)[2:]], [1, 1])

    def test_every_other_design_keeps_the_message(self):
        self.assertEqual([len(x) if isinstance(x, list) else x for x in self.skipped(False)[2:]], [0, 1])


if __name__ == "__main__":
    unittest.main()
