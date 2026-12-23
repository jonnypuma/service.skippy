# -*- coding: utf-8 -*-
"""After a show's last episode: what the popup is about, its words in every design, and the service step."""

import types
import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_canvas as nc
import next_canvas_dialog as ncd
import next_episode_extras as extras
import next_episode_lookup as lookup
import next_episode_show_end as end
import next_episode_skin as skin
import next_episode_toast as toast
import next_episode_view as view
import service_loop_next_episode as step
import skin_properties
import skip_canvas as cv
from next_episode_state import LOOKUP_FOUND, LOOKUP_NONE, TIMED_OUT, NextEpisodeState
from tests.test_next_episode_movies import SETTINGS


def ep(episode_id, season, number, playcount=1, **more):
    return dict({"episodeid": episode_id, "season": season, "episode": number, "playcount": playcount,
                 "file": "/tv/%s.mkv" % episode_id}, **more)


CURRENT = {"id": 13, "tvshowid": 1, "season": 1, "episode": 3, "file": "/tv/13.mkv", "playcount": 0}
SHOWN = [ep(11, 1, 1), ep(12, 1, 2), ep(13, 1, 3, 0), ep(10, 0, 1, 0)]


class Library:
    """The JSON-RPC calls of the module, over a small library."""

    def __init__(self):
        self.shows = {1: {"title": "Last Samurai Standing", "status": "Ended", "userrating": 6, "art": {"fanart": "lss.jpg"}},
                      2: {"title": "Ripley", "lastplayed": "2026-12-20 21:00:00"},
                      3: {"title": "Dark", "lastplayed": "2026-12-01 21:00:00"}}
        self.episodes = {1: list(SHOWN),
                         2: [ep(21, 1, 1, lastplayed="2026-12-19"), ep(22, 1, 2, lastplayed="2026-12-20"), ep(23, 1, 3, 0)],
                         3: [ep(31, 1, 1, 0)]}
        self.progress = [3, 1, 2]
        self.sent = []

    def __call__(self, method, params=None, **_kwargs):
        params = params or {}
        self.sent.append((method, params))
        if method == "VideoLibrary.GetEpisodes":
            return {"result": {"episodes": self.episodes.get(params["tvshowid"], [])}}
        if method == "VideoLibrary.GetTVShowDetails":
            return {"result": {"tvshowdetails": self.shows[params["tvshowid"]]}}
        if method == "VideoLibrary.GetInProgressTVShows":
            return {"result": {"tvshows": [dict({"lastplayed": "2026-12-22"}, **dict(self.shows[i], tvshowid=i)) for i in self.progress]}}
        if method == "VideoLibrary.GetEpisodeDetails":
            for tvshowid, rows in self.episodes.items():
                for row in rows:
                    if row["episodeid"] == params["episodeid"]:
                        return {"result": {"episodedetails": dict(
                            row, title="Title %d" % row["episodeid"], showtitle=self.shows[tvshowid]["title"], tvshowid=tvshowid,
                            runtime=2880, plot="A plot.", art={"thumb": "t.jpg", "tvshow.poster": "p.jpg"})}}
        if method.startswith("VideoLibrary.Set"):
            return {"result": "OK"}
        return {"result": {}}


class LibraryCase(unittest.TestCase):
    def setUp(self):
        self.library = Library()
        for module in (end, lookup):
            p = patch.object(module, "jsonrpc", self.library)
            p.start()
            self.addCleanup(p.stop)


class HowItEndsTests(unittest.TestCase):
    def test_the_three_ways(self):
        self.assertEqual(end.how_it_ends(SHOWN, CURRENT, "Ended"), end.FINISHED)
        self.assertEqual(end.how_it_ends(SHOWN, CURRENT, "Canceled"), end.FINISHED)
        self.assertEqual(end.how_it_ends(SHOWN, CURRENT, "Returning Series"), end.UP_TO_DATE)
        self.assertEqual(end.how_it_ends(SHOWN, CURRENT, None), end.UP_TO_DATE)
        open_one = [dict(SHOWN[0], playcount=0)] + SHOWN[1:]
        self.assertEqual(end.how_it_ends(open_one, CURRENT, "Ended"), end.LAST)

    def test_not_the_end(self):
        # later episodes, watched before: "skip watched" finds no next one, but the show does not end here
        self.assertIsNone(end.how_it_ends(SHOWN + [ep(14, 1, 4)], CURRENT, "Ended"))
        # a special is no end of a show
        self.assertIsNone(end.how_it_ends(SHOWN, dict(CURRENT, id=10, season=0, episode=1), "Ended"))
        self.assertIsNone(end.how_it_ends(SHOWN, dict(CURRENT, season=None), "Ended"))

    def test_a_file_with_two_episodes(self):
        rows = SHOWN[:2] + [ep(13, 1, 3, 0), ep(14, 1, 4, 0, file="/tv/13.mkv")]
        self.assertEqual(end.how_it_ends(rows, CURRENT, "Ended"), end.FINISHED)


class ChooseTests(unittest.TestCase):
    def test_the_one_after_the_last_watched(self):
        rows = [ep(1, 1, 1, 0), ep(2, 1, 2, lastplayed="2026-01-02"), ep(3, 1, 3, 0), ep(4, 1, 4, 0)]
        self.assertEqual(end.choose_episode(rows)["episodeid"], 3)

    def test_the_one_left_halfway(self):
        rows = [ep(1, 1, 1, lastplayed="2026-01-02"), ep(2, 1, 2, 0, lastplayed="2026-01-03", resume={"position": 600}), ep(3, 1, 3, 0)]
        self.assertEqual(end.choose_episode(rows)["episodeid"], 2)

    def test_back_to_what_was_passed_over(self):
        rows = [ep(1, 1, 1, 0), ep(2, 1, 2, lastplayed="2026-01-02")]
        self.assertEqual(end.choose_episode(rows)["episodeid"], 1)

    def test_nothing_left(self):
        self.assertIsNone(end.choose_episode([ep(1, 1, 1), ep(9, 0, 1, 0)]))  # only a special
        self.assertIsNone(end.choose_episode(None))


class FindTests(LibraryCase):
    def test_the_show_watched_last_is_offered(self):
        found = end.find(CURRENT)
        self.assertTrue(end.has_offer(found))
        self.assertEqual((found["source"], found["episodeid"], found["showtitle"]), (lookup.SOURCE_LIBRARY, 23, "Ripley"))
        self.assertEqual(found["runtime"], 2880)
        self.assertEqual(found["show_end"], {"show": "Last Samurai Standing", "state": "finished", "tvshowid": 1, "ended": True,
                                             "userrating": 6})

    def test_a_show_without_an_open_episode_is_passed_over(self):
        self.library.episodes[2] = self.library.episodes[2][:2] + [ep(29, 0, 1, 0)]
        self.assertEqual(end.find(CURRENT)["showtitle"], "Dark")

    def test_no_other_show(self):
        self.library.progress = [1]
        found = end.find(CURRENT)
        self.assertTrue(end.is_show_end(found))
        self.assertFalse(end.has_offer(found))
        self.assertEqual((found["title"], found["fanart"], found["file"]), ("Last Samurai Standing", "lss.jpg", ""))

    def test_only_library_episodes(self):
        self.assertIsNone(end.find(dict(CURRENT, tvshowid=None)))
        self.assertIsNone(end.find(dict(CURRENT, id=None)))
        self.assertIsNone(end.find(None))


class LookupTests(LibraryCase):
    def run_it(self, **kwargs):
        state = NextEpisodeState(video="v")
        with patch.object(step, "log"), patch.object(step, "log_error") as failed:
            step.run_lookup(state, {"type": "episode", "id": 13, "tvshowid": 1, "season": 1, "episode": 3, "file": "/tv/13.mkv"},
                            False, **kwargs)
        failed.assert_not_called()
        return state

    def test_asked_for(self):
        state = self.run_it(show_end=True)
        self.assertEqual(state.lookup, LOOKUP_FOUND)
        self.assertTrue(end.is_show_end(state.next_item))
        self.assertEqual(state.current_episode_id, 13)

    def test_switched_off(self):
        state = self.run_it()
        self.assertEqual((state.lookup, state.next_item), (LOOKUP_NONE, None))

    def test_a_next_episode_comes_first(self):
        self.library.episodes[1].append(ep(14, 1, 4, 0))
        state = self.run_it(show_end=True)
        self.assertEqual(state.next_item["episodeid"], 14)
        self.assertFalse(end.is_show_end(state.next_item))


OFFER = {"source": "library", "episodeid": 23, "tvshowid": 2, "title": "Sommerso", "showtitle": "Ripley", "season": 1, "episode": 3,
         "file": "/tv/23.mkv", "thumb": "t.jpg", "poster": "p.jpg", "fanart": "f.jpg", "logo": "l.png", "plot": "A plot.", "runtime": 2880,
         "show_end": {"show": "Last Samurai Standing", "state": "finished", "tvshowid": 1, "ended": True, "userrating": 6}}
ALONE = {"source": end.SOURCE_SHOW_END, "title": "Last Samurai Standing", "showtitle": "Last Samurai Standing", "season": None,
         "episode": None, "file": "", "thumb": "f.jpg", "poster": "", "fanart": "f.jpg", "logo": "l.png", "plot": "",
         "show_end": OFFER["show_end"]}


def drawn(design, size, item, wanted=(), look="fgd", **options):
    """The drawing of the popup, made the way ``NextCanvasDialog._build`` makes it."""
    options = cv.Options(design=design, size=size, look=look, **options)
    texts = ncd.texts_for(None, item, "0:45", 45, 60.0, queue=[item] * 3)
    design, options = end.design_for(design, options, item)
    end.word(None, texts, item, design)
    facts = {"wanted": set(wanted), "size": options.size, "runtime": 2880,
             "current": {"remaining": 30, "type": "episode", "id": 13, "code": "S1 E3", "title": "Fate", "userrating": 4}}
    extras.apply(None, texts, design, facts, item)
    return nc.draw(options, texts), options, facts


def words(found):
    return [str(op.get("text", op.get("reads", ""))) for op in found.ops if op["t"] in ("text", "para") or op.get("reads")]


class DesignTests(unittest.TestCase):
    DESIGNS = sorted({design for _s, design, _n, _l in nc.DESIGNS})

    def test_every_design_says_it_and_offers(self):
        for design in self.DESIGNS:
            for size in nc.SIZES:
                found, options, _facts = drawn(design, size, dict(OFFER))
                said = " | ".join(words(found)).lower()
                self.assertIn("you've finished last samurai standing", said, (design, size))
                self.assertIn("how was it?", said, (design, size))
                self.assertTrue("ripley" in said or any(op.get("src") == "l.png" for op in found.ops), (design, size))
                self.assertNotIn("starts in", said, (design, size))  # it never starts by itself
                self.assertEqual(options.size, "Full")
                self.assertTrue(any(op["t"] == "hot" and op["name"] == "rate" for op in found.ops), (design, size))
                self.assertTrue(found.left >= -1 and found.left + found.width <= cv.SCREEN_W + 1, (design, size))
                self.assertTrue(found.top >= -1 and found.top + found.height <= cv.SCREEN_H + 1, (design, size))

    def test_the_other_show_is_named_without_a_logo(self):
        for design in self.DESIGNS:
            said = " | ".join(words(drawn(design, "Full", dict(OFFER, logo=""))[0])).lower()
            self.assertIn("ripley", said, design)

    def test_without_another_show_there_is_one_button(self):
        for design in self.DESIGNS:
            for size in nc.SIZES:
                found, _options, _facts = drawn(design, size, dict(ALONE), wanted=extras.NAMES)
                buttons = [op for op in found.ops if op["t"] == "button"]
                self.assertEqual([op["which"] for op in buttons], ["skip"], (design, size))
                said = " | ".join(words(found)).lower()
                for part in ("finished", "last samurai standing", "how was it?", "close"):
                    self.assertTrue(part in said or (part.startswith("last") and any(op.get("src") == "l.png" for op in found.ops)),
                                    (design, size, part))
                self.assertNotIn("play", said, (design, size))
                self.assertNotIn("fate", said, (design, size))

    def test_a_card_with_its_picture_at_the_edge_makes_room_over_it(self):
        for design in ("NSlab", "NRail"):
            found, _options, _facts = drawn(design, "Full", dict(OFFER))
            headline = next(op for op in found.ops if "finished" in str(op.get("text", "")))
            stars = next(op for op in found.ops if op.get("key") == "star0")
            picture = next(op for op in found.ops if op["t"] == "pic")
            plate = next(op for op in found.ops if str(op.get("slot", "")).startswith("plate"))
            self.assertLess(headline["rect"][1], stars["rect"][1])
            self.assertLessEqual(stars["rect"][1] + stars["rect"][3], picture["rect"][1])
            self.assertLessEqual(plate["rect"][1], headline["rect"][1])

    def test_a_small_takeover_does_not_fill_the_screen(self):
        self.assertEqual(drawn("NTake", "Compact", dict(OFFER))[1].design, "NCard")
        self.assertEqual(drawn("NTake", "Full", dict(OFFER))[1].design, "NTake")

    def test_a_running_show_is_not_rated(self):
        item = dict(OFFER, show_end=dict(OFFER["show_end"], ended=False, state="uptodate"))
        found, _options, facts = drawn("NCard", "Full", item)
        self.assertFalse(any(op["t"] == "hot" for op in found.ops))
        self.assertNotIn("rated", facts)
        # with Rate what you watched on, the episode gets its stars as always
        found, _options, facts = drawn("NCard", "Full", item, wanted=("rate",))
        self.assertIn("How was S1 E3 \u00b7 Fate?", words(found))
        self.assertNotIn("rated", facts)

    def test_the_stars_are_the_show_s(self):
        _found, _options, facts = drawn("NCard", "Full", dict(OFFER), wanted=("rate",))
        library = Library()
        with patch("remote_http.jsonrpc", library):
            self.assertTrue(extras.save_rating(facts, 5))
        self.assertEqual(library.sent, [("VideoLibrary.SetTVShowDetails", {"tvshowid": 1, "userrating": 10})])
        # the preview's show has no number: nothing is saved
        self.assertFalse(extras.save_rating({"rated": {"type": "tvshow", "id": 0}}, 5))

    def test_timed(self):
        texts = ncd.texts_for(None, dict(OFFER), "0:10", 10, 50.0)
        end.word(None, texts, OFFER, "NCard", timed=True)
        self.assertEqual({texts.starts, texts.starts_short, texts.up_in}, {"Closing in"})


class OtherPopupTests(unittest.TestCase):
    def test_words(self):
        found = view.popup_texts(None, False, OFFER)
        self.assertEqual(found, {"heading": "You've finished Last Samurai Standing",
                                 "label": "Continue watching: Ripley \u00b7 S01E03 \u00b7 Sommerso", "play": "Play now", "close": "Close"})
        alone = view.popup_texts(None, False, ALONE)
        self.assertEqual((alone["label"], alone["play"]), ("", "Close"))

    def test_toast(self):
        self.assertEqual(toast.build_toast_texts(None, OFFER),
                         ("You've finished Last Samurai Standing",
                          "Continue watching: Ripley \u00b7 S01E03 \u00b7 Sommerso \u00b7 Press OK to play"))

    def test_toast_without_an_offer_catches_no_keys(self):
        addon = types.SimpleNamespace(getAddonInfo=lambda _k: "", getLocalizedString=lambda _i: "")
        with patch.object(toast, "SkipToastKeys") as keys, patch.object(toast.xbmcgui, "Dialog") as dialog:
            self.assertIs(toast.show_next_episode_toast(addon, None, ALONE, 0, 45), False)
        keys.assert_not_called()
        dialog.return_value.notification.assert_called_once()

    def test_the_skin_hears_of_it_when_the_prompt_is_up(self):
        state = types.SimpleNamespace(next_item=OFFER, skin_prompt=None)
        monitor = types.SimpleNamespace(next_episode_state=state)
        self.assertEqual(skin_properties._next_episode_values(monitor), {})  # another show is not what comes next
        state.skin_prompt = skin.build_prompt(None, OFFER, 0, 45, False, "Close", False)
        found = skin_properties._next_episode_values(monitor)
        self.assertEqual(found["NextEpisode.Heading"], "You've finished Last Samurai Standing")
        self.assertEqual(found["NextEpisode.Label"], "Continue watching: Ripley \u00b7 S01E03 \u00b7 Sommerso")
        self.assertEqual((found["NextEpisode.ShowTitle"], found["NextEpisode.Visible"]), ("Ripley", "true"))


class _Player:
    def getTotalTime(self):
        return 1500.0


class StepTests(unittest.TestCase):
    """The service step: the popup is only ever an offer."""

    def setUp(self):
        self.monitor = types.SimpleNamespace(next_episode_state=None)
        self.ctx = types.SimpleNamespace(monitor=self.monitor, player=_Player(), icon_path="")
        self.settings = dict(SETTINGS)
        self.answer = None
        self.prompts, self.plays, self.marks, self.lookups = [], [], [], []
        self.now, self.countdown, self.skin = 1000.0, (0, "Close"), False
        stack = [
            patch.object(step, "get_addon", lambda: object()),
            patch.object(step, "addon_get_bool", lambda _a, key, default=False: self.settings.get(key, default)),
            patch.object(step, "addon_get_int", lambda _a, key, default=0, minimum=None, maximum=None: self.settings.get(key, default)),
            patch.object(step, "countdown_settings", lambda _a: self.countdown),
            patch.object(step, "per_show_autoplay_enabled", lambda _a: True),
            patch.object(step, "lookup_mode", lambda _key: None),
            patch.object(step, "_upnext_enabled", lambda: False),
            patch.object(step, "_still_watching_due", lambda *_a: True),
            patch.object(step, "_preload_popup", lambda *_a: None),
            patch.object(step, "get_home_window", lambda _m: None),
            patch.object(step, "skin_draws_next_episode", lambda _w: self.skin),
            patch.object(step, "show_next_episode_prompt", self._prompt),
            patch.object(step, "play_next", lambda item, resume=True: self.plays.append(item) or True),
            patch.object(step, "schedule_mark_watched", lambda *a: self.marks.append(a[1:])),
            patch.object(step, "_start_lookup", lambda *a, **k: self.lookups.append(k)),
            patch.object(step.time, "monotonic", lambda: self.now),
            patch.object(step, "log"),
        ]
        for p in stack:
            p.start()
            self.addCleanup(p.stop)

    def _prompt(self, _addon, _player, item, _start, _total, still_watching=False, timed=False, end_action="Close"):
        self.prompts.append((item, still_watching, end_action))
        return self.answer

    def tick(self, item, at=1490.0):
        if item is not None and self.monitor.next_episode_state is None:
            self.monitor.next_episode_state = NextEpisodeState(
                video="v", lookup=LOOKUP_FOUND, next_item=dict(item), current_episode_id=13, current_playcount=0,
                show_key="lss", show_title="Last Samurai Standing")
        self.now += 60
        return step.handle_next_episode(self.ctx, video="v", playback_type="episode", current_time=at,
                                        player_item={"type": "episode", "id": 13})

    def test_the_setting_reaches_the_lookup(self):
        self.tick(None)
        self.assertTrue(self.lookups[0]["show_end"])
        self.monitor.next_episode_state = None
        self.settings["next_episode_show_end"] = False
        self.tick(None)
        self.assertFalse(self.lookups[1]["show_end"])

    def test_autoplay_and_play_at_the_end_only_offer(self):
        self.settings["next_episode_autoplay"] = True
        self.countdown = (20, "Play")
        self.answer = TIMED_OUT
        found = self.tick(OFFER)
        self.assertEqual((found.switched, self.plays), (False, []))
        # no "still watching?" either, and the countdown closes
        self.assertEqual([(still, action) for _i, still, action in self.prompts], [(False, "Close")])

    def test_play_now(self):
        self.answer = True
        self.assertTrue(self.tick(OFFER).switched)
        self.assertEqual(self.plays[0]["episodeid"], 23)
        self.assertEqual(self.marks, [(13, 0, "episode")])
        # "always play this show automatically?" is a question about the next episode of the same show
        self.assertIsNone(getattr(self.monitor, "next_episode_remember", None))

    def test_the_one_button_closes(self):
        self.answer = True
        found = self.tick(ALONE)
        self.assertEqual((found.switched, self.plays, self.marks), (False, [], []))
        self.assertTrue(self.monitor.next_episode_state.dismissed)

    def test_afterwards_the_skip_dialogs_have_the_credits(self):
        self.answer = False
        self.assertTrue(self.tick(OFFER).hide_skip_dialogs)
        self.assertFalse(self.tick(OFFER, 1492.0).hide_skip_dialogs)
        self.assertEqual(len(self.prompts), 1)

    def test_a_skin_with_its_own_popup(self):
        self.skin = True
        self.tick(ALONE)
        self.assertIsNone(self.monitor.next_episode_state.skin_prompt)  # nothing to ask there
        self.monitor.next_episode_state = None
        self.countdown = (0, "Play")
        self.tick(OFFER)
        prompt = self.monitor.next_episode_state.skin_prompt
        self.assertEqual((prompt.heading, prompt.end_action, prompt.still_watching),
                         ("You've finished Last Samurai Standing", "Close", False))
        self.assertEqual(self.prompts, [])


if __name__ == "__main__":
    unittest.main()
