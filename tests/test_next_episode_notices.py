# -*- coding: utf-8 -*-
"""Missing episodes, the date of the next episode and movies to choose from: what is found, its words, and that none
of it ever starts by itself."""

import datetime
import types
import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import next_canvas as nc
import next_canvas_dialog as ncd
import next_canvas_extras as nce
import next_episode_airdate as airdate
import next_episode_dialog as dialog
import next_episode_extras as extras
import next_episode_lookup as lookup
import next_episode_missing as missing
import next_episode_notice as notice
import next_episode_show_end as end
import next_episode_skin as skin
import next_episode_toast as toast
import next_episode_view as view
import next_movie_ideas as ideas
import service_loop_next_episode as step
import skin_properties
import skip_canvas as cv
from next_episode_state import LOOKUP_FOUND, LOOKUP_NONE, TIMED_OUT, NextEpisodeState
from tests.test_next_episode_show_end import ALONE, OFFER, StepTests as _StepTests, words


def rows(*found):
    return [{"season": season, "episode": number, "file": "/tv/%d-%d.mkv" % (season, number)} for season, number in found]


def at(season, number):
    return {"tvshowid": 1, "id": 7, "season": season, "episode": number, "file": "/tv/%d-%d.mkv" % (season, number)}


class BetweenTests(unittest.TestCase):
    def between(self, have, current, following):
        return missing.between(rows(*have), at(*current), at(*following))

    def test_one_and_several(self):
        self.assertEqual(self.between([(1, 1), (1, 3), (1, 5)], (1, 3), (1, 5)), {"season": 1, "episodes": (4,), "code": False})
        self.assertEqual(self.between([(1, 3), (1, 7)], (1, 3), (1, 7))["episodes"], (4, 5, 6))

    def test_nothing_missing(self):
        self.assertIsNone(self.between([(1, 3), (1, 4)], (1, 3), (1, 4)))
        # passed over because it was watched, or because it is in the same file: it is there
        self.assertIsNone(self.between([(1, 3), (1, 4), (1, 5)], (1, 3), (1, 5)))
        self.assertIsNone(self.between([(1, 8), (2, 1)], (1, 8), (2, 1)))

    def test_the_start_of_a_new_season(self):
        self.assertEqual(self.between([(1, 8), (2, 3)], (1, 8), (2, 3)), {"season": 2, "episodes": (1, 2), "code": True})

    def test_a_show_that_numbers_on_through_its_seasons(self):
        self.assertIsNone(self.between([(1, 10), (2, 11)], (1, 10), (2, 11)))
        self.assertIsNone(self.between([(1, 9), (1, 10), (2, 12)], (1, 10), (2, 12)))

    def test_whole_seasons(self):
        self.assertEqual(self.between([(1, 8), (3, 1)], (1, 8), (3, 1)), {"seasons": (2,)})
        self.assertEqual(self.between([(1, 8), (4, 1)], (1, 8), (4, 1)), {"seasons": (2, 3)})

    def test_not_for_specials_or_seasons_named_after_a_year(self):
        self.assertIsNone(self.between([(0, 1), (0, 4)], (0, 1), (0, 4)))
        self.assertIsNone(self.between([(2025, 101), (2025, 108)], (2025, 101), (2025, 108)))

    def test_numbers_that_are_not_known(self):
        self.assertIsNone(missing.between(None, None, None))
        self.assertIsNone(missing.between(rows((1, 3)), at(1, 3), {"season": None, "episode": None}))
        self.assertIsNone(missing.between(rows((1, 3)), at(1, 3), at(1, 2)))


class MarkTests(unittest.TestCase):
    def mark(self, item, have, current=None):
        answer = {"result": {"episodes": rows(*have)}}
        with patch.object(missing, "jsonrpc", return_value=answer) as asked:
            missing.mark(item, current or at(1, 3))
        return asked

    def test_library_and_playlist(self):
        for source in ("library", "playlist"):
            item = dict(at(1, 5), source=source)
            self.mark(item, [(1, 3), (1, 5)])
            self.assertTrue(missing.is_missing(item), source)

    def test_another_show_in_the_playlist(self):
        item = dict(at(1, 5), source="playlist", file="/tv/other/5.mkv")
        self.mark(item, [(1, 3), (1, 5)])
        self.assertFalse(missing.is_missing(item))

    def test_not_what_an_add_on_announced(self):
        item = dict(at(1, 5), source="provider")
        self.mark(item, [(1, 3), (1, 5)]).assert_not_called()
        self.assertNotIn("missing", item)

    def test_words(self):
        def line(**found):
            return missing.line(None, {"missing": found})

        self.assertEqual(line(season=1, episodes=(4,)), "Episode 4 is missing from your library")
        self.assertEqual(line(season=1, episodes=(4, 5, 7)), "Episodes 4\u20135, 7 are missing from your library")
        self.assertEqual(line(season=2, episodes=(1, 2), code=True), "Episodes S2 E1\u20132 are missing from your library")
        self.assertEqual(line(seasons=(2,)), "Season 2 is missing from your library")
        self.assertEqual(line(seasons=(2, 3)), "Seasons 2\u20133 are missing from your library")


GAP = {"source": "library", "episodeid": 15, "tvshowid": 1, "title": "Specters", "showtitle": "Last Samurai Standing", "season": 1,
       "episode": 5, "file": "/tv/15.mkv", "thumb": "t.jpg", "poster": "p.jpg", "fanart": "f.jpg", "logo": "l.png", "plot": "A plot.",
       "runtime": 2880, "missing": {"season": 1, "episodes": (4,), "code": False}}


def film(number, title, year=1962, **more):
    return dict({"source": "movie", "movieid": number, "title": title, "showtitle": "", "season": None, "episode": None, "year": year,
                 "file": "/m/%d.mkv" % number, "thumb": "%d.jpg" % number, "poster": "p.jpg", "fanart": "f.jpg", "logo": "",
                 "plot": "A plot.", "runtime": 13620}, **more)


FILMS = film(1, "Lawrence of Arabia", ideas=[film(2, "Zulu", 1964), film(3, "Ran", 1985)])
FILM = film(1, "Lawrence of Arabia", ideas=[])


def drawn(design, size, item, wanted=(), look="fgd"):
    """The drawing of the popup, made the way ``NextCanvasDialog._build`` makes it."""
    options, special = cv.Options(design=design, size=size, look=look), notice.of(item)
    design, options = special.design_for(design, options, item)
    count = ncd.queue_length(design, options)
    queue = (ideas.queue_of(item) if ideas.is_ideas(item) else [item] * 3)[:count] if count else None
    texts = ncd.texts_for(None, item, "0:45", 45, 60.0, queue=queue)
    special.word(None, texts, item, design)
    with patch.object(nce, "_episodes", lambda _id: []), patch.object(nce, "_details", lambda _id: {}):
        nce.fill(None, texts, design, item, queue)
    facts = {"wanted": set(wanted), "size": options.size, "runtime": 2880,
             "current": {"remaining": 30, "type": "episode", "id": 13, "code": "S1 E3", "title": "Fate", "userrating": 4}}
    extras.apply(None, texts, design, facts, item)
    return nc.draw(options, texts), options, texts


class DesignTests(unittest.TestCase):
    DESIGNS = sorted({design for _s, design, _n, _l in nc.DESIGNS})

    def check(self, found, *where):
        self.assertTrue(found.left >= -1 and found.left + found.width <= cv.SCREEN_W + 1, where)
        self.assertTrue(found.top >= -1 and found.top + found.height <= cv.SCREEN_H + 1, where)

    def test_every_design_says_what_is_missing(self):
        for design in self.DESIGNS:
            for size in nc.SIZES:
                found, options, _texts = drawn(design, size, dict(GAP), wanted=("bedtime", "rate"))
                said = " | ".join(words(found)).lower()
                self.assertIn("episode 4 is missing from your library", said, (design, size))
                for wrong in ("starts", "starting", "next in", "watch credits"):
                    self.assertNotIn(wrong, said, (design, size))  # it never starts by itself
                self.assertEqual(options.size, "Full")
                self.assertTrue(any(op["t"] == "button" and op["which"] == "skip" for op in found.ops), (design, size))
                self.check(found, design, size)

    def test_movies_come_on_the_queue(self):
        for design in self.DESIGNS:
            for size in nc.SIZES:
                found, options, _texts = drawn(design, size, dict(FILMS), wanted=extras.NAMES)
                self.assertEqual((options.design, options.size), ("NQueue", "Full" if size == "Full" else "Compact"))
                said = " | ".join(words(found))
                for part in ("Lawrence of Arabia", "Zulu", "Ran", "Play now"):
                    self.assertIn(part, said, (design, size))
                self.assertEqual([op["src"] for op in found.ops if op["t"] == "pic"], ["1.jpg", "2.jpg", "3.jpg"])
                self.assertNotIn("starts", said.lower())
                self.check(found, design, size)

    def test_the_words_of_the_queue(self):
        said = words(drawn("NCard", "Full", dict(FILMS))[0])
        for part in ("MOVIES YOU HAVEN'T SEEN YET", "1962 \u00b7 227 MIN", "Choose another", "Close", "Movie ends in [B]0:45[/B]"):
            self.assertIn(part, said)
        self.assertNotIn("Stop after next", words(drawn("NCard", "Full", dict(FILMS), wanted=extras.NAMES)[0]))

    def test_a_single_movie_comes_on_the_card(self):
        found, options, _texts = drawn("NBoard", "Minimal", dict(FILM))
        self.assertEqual((options.design, options.size), ("NCard", "Full"))
        said = " | ".join(words(found))
        self.assertIn("WATCH ANOTHER MOVIE?", said)
        self.assertIn("1962 \u00b7 227 MIN", said)

    def test_the_season_map_knows_what_plays_when_the_next_one_is_missing(self):
        have = [{"season": 1, "episode": n, "playcount": 0} for n in (1, 2, 3, 5, 6)]
        blocks, left = nce.season_row(have, 1, 5)
        self.assertEqual(dict(blocks)[3], "current")
        self.assertEqual((dict(blocks)[2], dict(blocks)[5], left), ("todo", "next", 2))

    def test_a_plain_next_episode_is_no_notice(self):
        self.assertIsNone(notice.of({"source": "library", "title": "Fate"}))
        self.assertIsNone(notice.of(None))
        self.assertTrue(notice.about_the_next({"source": "library"}))
        self.assertEqual((notice.nothing_follows(GAP), notice.nothing_follows(FILMS), notice.nothing_follows(OFFER)), (False, True, True))
        self.assertEqual((notice.about_the_next(GAP), notice.about_the_next(FILMS), notice.about_the_next(ALONE)), (True, False, False))


class OtherPopupTests(unittest.TestCase):
    """The toast, and a skin that draws the popup itself."""

    def test_missing(self):
        self.assertEqual(toast.build_toast_texts(None, GAP),
                         ("Episode 4 is missing from your library", "S01E05 \u00b7 Specters \u00b7 Press OK to play"))
        prompt = skin.build_prompt(None, GAP, 0, 45, False, "Close", False)
        self.assertEqual((prompt.heading, prompt.label, prompt.note),
                         ("Episode 4 is missing from your library", "S01E05 \u00b7 Specters", "Episode 4 is missing from your library"))

    def test_the_still_watching_question_stays_that_question(self):
        self.assertEqual(toast.build_toast_texts(None, GAP, True)[0], "Still watching?")
        self.assertEqual(view.popup_texts(None, False, GAP, still_watching=True)["heading"], "Still watching?")

    def test_movies(self):
        self.assertEqual(toast.build_toast_texts(None, FILMS),
                         ("Watch another movie?", "Lawrence of Arabia (1962) \u00b7 Press OK to play"))

    def test_the_skin_hears_of_movies_when_the_prompt_is_up(self):
        state = types.SimpleNamespace(next_item=FILMS, skin_prompt=None)
        monitor = types.SimpleNamespace(next_episode_state=state)
        self.assertEqual(skin_properties._next_episode_values(monitor), {})  # an idea is not what comes next
        state.skin_prompt = skin.build_prompt(None, FILMS, 0, 45, False, "Close", False)
        found = skin_properties._next_episode_values(monitor)
        self.assertEqual((found["NextEpisode.Heading"], found["NextEpisode.Label"]), ("Watch another movie?", "Lawrence of Arabia (1962)"))
        state.next_item, state.skin_prompt = GAP, None
        self.assertEqual(skin_properties._next_episode_values(monitor)["NextEpisode.Title"], "Specters")

    def test_an_old_popup_design_is_lent_a_drawn_one(self):
        """The Card of earlier versions has no room for the line; movies always come on the Queue."""
        made = []

        class Fake:
            result, _stop = None, types.SimpleNamespace(set=lambda: None)

            def __init__(self, *_args, **kwargs):
                made.append(kwargs)

            def doModal(self):
                pass

            def _stop_progress_driver(self):
                pass

        addon = types.SimpleNamespace(getAddonInfo=lambda _k: "")
        with patch.object(ncd, "NextCanvasDialog", Fake), patch.object(dialog, "NextEpisodeDialog", Fake):
            for item, layout in ((GAP, "Card"), (GAP, "Band"), (FILMS, "Card"), (FILMS, "TakeVideo")):
                dialog.show_next_episode_dialog(addon, None, item, 0, 45, draft={"next_episode_popup_layout": layout}, preview=True)
        self.assertEqual([one["design"] for one in made], ["NCard", "NBand", "NQueue", "NQueue"])
        self.assertEqual(made[3]["draft"]["next_episode_popup_layout"], "Queue")  # so no small video is opened under it


class ChooseTests(unittest.TestCase):
    CURRENT = {"id": 9, "file": "/m/9.mkv"}

    def choose(self, films, genres=("War", "Drama"), chance=lambda: 0.0):
        return [row["movieid"] for row in ideas.choose(films, self.CURRENT, genres, chance)]

    def test_the_same_kind_first(self):
        films = [{"movieid": 1, "genre": ["Comedy"], "rating": 9}, {"movieid": 2, "genre": ["War", "Drama"], "rating": 5},
                 {"movieid": 3, "genre": ["Drama"], "rating": 8}, {"movieid": 4, "genre": ["Horror"], "rating": 2}]
        self.assertEqual(self.choose(films), [2, 3, 1])

    def test_not_what_plays_nor_what_was_watched(self):
        films = [{"movieid": 9, "genre": ["War"]}, {"movieid": 8, "genre": ["War"], "file": "/m/9.mkv"},
                 {"movieid": 7, "genre": ["War"], "playcount": 2}, {"movieid": None}, {"movieid": 6}]
        self.assertEqual(self.choose(films), [6])

    def test_a_collection_starts_at_its_first_unwatched_movie(self):
        films = [{"movieid": 3, "setid": 5, "year": 2003, "genre": ["War"]}, {"movieid": 2, "setid": 5, "year": 2002, "genre": ["War"]},
                 {"movieid": 4, "setid": 0, "year": 2001}, {"movieid": 5, "setid": 0, "year": 2001}]
        self.assertEqual(sorted(self.choose(films)), [2, 4, 5])

    def test_after_a_family_movie_only_family_movies(self):
        films = [{"movieid": 1, "genre": ["Animation", "Horror"]}, {"movieid": 2, "genre": ["Family"]}, {"movieid": 3, "genre": ["Animation"]}]
        self.assertEqual(self.choose(films, ("Animation", "Family")), [2])
        self.assertEqual(self.choose(films[:1], ("Animation", "Family")), [])
        for name in ("Familie", "Famiglia", "Fam\u00edlia", "Familj", "\u039f\u03b9\u03ba\u03bf\u03b3\u03b5\u03bd\u03b5\u03b9\u03b1\u03ba\u03ae", "Children"):
            self.assertTrue(ideas._for_family({name.casefold()}), name)
        self.assertFalse(ideas._for_family({"drama", "war"}))

    def test_strange_rows(self):
        self.assertEqual(self.choose([{"movieid": 1, "rating": "?", "genre": "War"}, {"movieid": 2, "genre": None}]), [1, 2])
        self.assertEqual(self.choose(None), [])


class Films:
    """The JSON-RPC calls of ``next_movie_ideas``, over a small library."""

    def __init__(self, *numbers):
        self.numbers, self.sent = numbers, []

    def __call__(self, method, params=None, **_kwargs):
        self.sent.append((method, params))
        if method == "VideoLibrary.GetMovies":
            if "limits" in params:
                return {"result": {"movies": [{"movieid": 9}]}}
            return {"result": {"movies": [{"movieid": n, "genre": ["War"], "title": "Movie %d" % n, "playcount": 0} for n in self.numbers]}}
        if method == "VideoLibrary.GetMovieDetails":
            n = params["movieid"]
            return {"result": {"moviedetails": {"movieid": n, "title": "Movie %d" % n, "year": 1960 + n, "file": "/m/%d.mkv" % n, "genre": ["War"],
                                                "runtime": 7200, "art": {"fanart": "f%d.jpg" % n, "poster": "p.jpg", "thumb": "poster.jpg"}}}}
        return {"result": {}}


class FindIdeasTests(unittest.TestCase):
    def test_three_at_most(self):
        with patch.object(ideas, "jsonrpc", Films(1, 2, 3, 4)):
            found = ideas.find({"id": 9})
        self.assertTrue(ideas.is_ideas(found))
        self.assertEqual(len(ideas.queue_of(found)), 3)
        self.assertEqual((found["source"], found["fanart"], found["thumb"]), ("movie", found["thumb"], "f%d.jpg" % found["movieid"]))
        self.assertTrue(lookup.is_movie_item(found))

    def test_nothing_to_offer(self):
        with patch.object(ideas, "jsonrpc", Films()):
            self.assertIsNone(ideas.find({"id": 9}))
        library = Films(1)
        with patch.object(ideas, "jsonrpc", library):
            self.assertIsNone(ideas.find({"id": None}))  # not a movie of the library
            self.assertIsNone(ideas.find(None))
            self.assertEqual(library.sent, [])
            self.assertEqual(ideas.sample()["movieid"], 1)

    def test_the_lookup(self):
        for asked, expected in ((True, LOOKUP_FOUND), (False, LOOKUP_NONE)):
            state = NextEpisodeState(video="v")
            with patch.object(ideas, "jsonrpc", Films(1, 2)), patch.object(step, "describe_current_movie", return_value={"id": 9, "kind": "movie"}), \
                    patch.object(step, "find_next_episode", return_value=None), patch.object(step, "log"):
                step.run_lookup(state, {"type": "movie", "id": 9}, False, show_end=True, movie_ideas=asked)
            self.assertEqual((state.lookup, ideas.is_ideas(state.next_item)), (expected, asked))

    def test_the_others_are_the_queue_and_can_be_chosen(self):
        item = dict(FILMS)
        self.assertEqual([one["movieid"] for one in ncd.coming(item, 3)], [1, 2, 3])
        window = ncd.NextCanvasDialog.__new__(ncd.NextCanvasDialog)
        window.next_episode, window._nc_queue, window._finish = item, ncd.coming(item, 3), lambda _answer: None
        window._play_card(2)
        self.assertEqual((item["movieid"], item["title"], "ideas" in item), (3, "Ran", False))


class AirDateTests(unittest.TestCase):
    TODAY = datetime.date(2026, 12, 30)

    def setUp(self):
        airdate._KNOWN.clear()
        self.addCleanup(airdate._KNOWN.clear)
        self.asked = []
        self.show = {"next_episode_to_air": {"air_date": "2027-01-08"}, "last_episode_to_air": {"air_date": "2026-12-25"}}
        self.ids = {"tmdb": "1396"}
        self.key = "k"
        for p in (patch.object(airdate, "jsonrpc", self._library), patch.object(airdate, "_tmdb_api3_json", self._tmdb),
                  patch.object(airdate, "_get_tmdb_api_key", lambda: self.key), patch.object(airdate, "log")):
            p.start()
            self.addCleanup(p.stop)

    def _library(self, method, _params, **_kwargs):
        if method == "VideoLibrary.GetTVShowDetails":
            return {"result": {"tvshowdetails": {"title": "Silo", "year": 2023, "uniqueid": self.ids}}}
        return {"result": {"episodedetails": {"firstaired": "2026-12-25"}}}

    def _tmdb(self, path, key, extra=None):
        self.asked.append((path, extra))
        self.assertEqual(key, "k")
        if path.startswith("/find/"):
            return {"tv_results": [{"id": 77}]} if extra["external_source"] == "tvdb_id" else {"tv_results": []}
        return self.show

    def item(self, state="uptodate", **more):
        return dict(ALONE, show_end=dict({"show": "Silo", "state": state, "tvshowid": 5, "ended": False, "userrating": 0}, **more))

    def add(self, item):
        airdate.add(item, {"id": 13}, self.TODAY)
        return item["show_end"].get("airs")

    def test_the_next_one(self):
        item = self.item()
        self.assertEqual(self.add(item), {"date": datetime.date(2027, 1, 8), "out": False})
        self.assertEqual(airdate.line(None, item), "Next episode: Friday 8 January")
        self.assertEqual(self.add(self.item()), {"date": datetime.date(2027, 1, 8), "out": False})
        self.assertEqual([path for path, _more in self.asked], ["/tv/1396"])  # asked once

    def test_one_that_is_out_already(self):
        self.show["last_episode_to_air"]["air_date"] = "2026-12-28"
        item = self.item()
        self.assertTrue(self.add(item)["out"])
        self.assertEqual(airdate.line(None, item), "A newer episode aired on Monday 28 December")

    def test_the_same_evening_on_the_other_side_of_the_world(self):
        self.show["last_episode_to_air"]["air_date"] = "2026-12-26"
        self.assertFalse(self.add(self.item())["out"])

    def test_no_date(self):
        for show in ({"next_episode_to_air": None}, {"next_episode_to_air": {"air_date": ""}}, {"next_episode_to_air": {"air_date": "2026-12-01"}}, {}):
            airdate._KNOWN.clear()
            self.show = show
            self.assertIsNone(self.add(self.item()))

    def test_only_for_a_show_that_goes_on(self):
        for state in ("finished", "last"):
            self.assertIsNone(self.add(self.item(state)))
        airdate.add(None, None)
        airdate.add(dict(GAP), {"id": 13})
        self.assertEqual(self.asked, [])

    def test_no_key_no_answer_no_show(self):
        self.key = None
        self.assertIsNone(self.add(self.item()))
        self.assertEqual(self.asked, [])
        self.key, self.show = "k", None
        self.assertIsNone(self.add(self.item()))
        self.assertEqual(airdate._KNOWN, {})  # asked again next time
        with patch.object(airdate, "_tmdb_api3_json", side_effect=ValueError("x")):
            self.assertIsNone(self.add(self.item()))

    def test_other_numbers_and_the_name(self):
        self.ids = {"imdb": "tt0903747", "tvdb": "81189"}
        self.add(self.item())
        self.assertEqual([path for path, _more in self.asked], ["/find/tt0903747", "/find/81189", "/tv/77"])
        self.ids, self.asked[:] = {}, []
        airdate._KNOWN.clear()
        with patch.object(airdate, "_tmdb_search_tv_show_id", return_value=55) as search:
            self.add(self.item())
        search.assert_called_once_with("Silo", "k", 2023)
        self.assertEqual(self.asked[-1][0], "/tv/55")

    def test_dates_the_way_kodi_writes_them(self):
        date, names = datetime.date(2027, 1, 8), {15: "vendredi", 21: "janvier"}
        for shape, expected in (("%A, %d %B %Y", "vendredi, 8 janvier"), ("%A, %B %d, %Y", "vendredi, janvier 8"), ("%A, %d. %B %Y", "vendredi, 8. janvier"),
                                ("%A, %d de %B de %Y", "vendredi, 8 de janvier"), ("%Y\u5e74%B%d\u65e5", "janvier8\u65e5"), ("", "vendredi 8 janvier"),
                                ("%d/%m/%Y", "vendredi 8 janvier"), ("%A, %d%d %B %Y", "vendredi, 8 janvier"),
                                ("%d%d%d, %d %B %Y", "vendredi 8 janvier"), ("%d. %B %Y", "8. janvier")):
            with patch("xbmc.getRegion", lambda _what, shape=shape: shape, create=True), \
                    patch("xbmc.getLocalizedString", lambda number: names.get(number, ""), create=True):
                self.assertEqual(airdate.long_date(date), expected, shape)

    def test_where_it_stands(self):
        airs = {"date": datetime.date(2027, 1, 8), "out": False}
        offer = dict(OFFER, show_end=dict(OFFER["show_end"], state="uptodate", ended=False, airs=airs))
        alone = dict(ALONE, show_end=dict(ALONE["show_end"], state="uptodate", ended=False, airs=airs))
        self.assertEqual(end.told(None, offer), ((("text", "[B]You're up to date with Last Samurai Standing[/B]"),
                                                  ("text", "Next episode: Friday 8 January")), ()))
        self.assertEqual(end.told(None, alone), ((), (("text", "Next episode: Friday 8 January"),)))
        for design in DesignTests.DESIGNS:
            for item in (offer, alone):
                self.assertIn("Next episode: Friday 8 January", " | ".join(words(drawn(design, "Full", dict(item))[0])), design)
        self.assertEqual(toast.build_toast_texts(None, alone)[1], "Next episode: Friday 8 January")
        self.assertTrue(toast.build_toast_texts(None, offer)[1].startswith("Next episode: Friday 8 January \u00b7 Continue watching: Ripley"))
        self.assertEqual(skin.build_prompt(None, offer, 0, 45, False, "Close", False).note, "Next episode: Friday 8 January")


class StepTests(_StepTests):
    """The service step, with the set-up of the end-of-show tests."""

    def test_the_settings_reach_the_lookup(self):
        self.tick(None)
        self.assertEqual({name: self.lookups[0][name] for name in ("air_date", "missing", "movie_ideas")},
                         {"air_date": False, "missing": False, "movie_ideas": False})  # off until switched on
        self.monitor.next_episode_state = None
        self.settings.update(next_episode_air_date=True, next_episode_missing=True, next_episode_movie_ideas=True)
        self.tick(None)
        self.assertEqual({self.lookups[1][name] for name in ("air_date", "missing", "movie_ideas")}, {True})

    def test_none_of_them_starts_by_itself(self):
        self.settings["next_episode_autoplay"] = True
        self.countdown = (20, "Play")
        self.answer = TIMED_OUT
        for item in (GAP, FILMS, FILM):
            self.monitor.next_episode_state, self.prompts = None, []
            self.assertFalse(self.tick(item).switched)
            self.assertEqual([(still, action) for _i, still, action in self.prompts], [(False, "Close")])
        self.assertEqual(self.plays, [])

    def test_play_now_starts_what_was_chosen(self):
        self.answer = True
        for item in (GAP, FILMS):
            self.monitor.next_episode_state = None
            self.assertTrue(self.tick(item).switched)
            self.assertIsNone(getattr(self.monitor, "next_episode_remember", None))
        self.assertEqual([played["title"] for played in self.plays], ["Specters", "Lawrence of Arabia"])

    def test_after_the_answer(self):
        self.answer = False
        for item, hidden in ((GAP, True), (FILMS, False)):  # nothing follows a movie: the skip dialogs have its credits
            self.monitor.next_episode_state = None
            self.assertTrue(self.tick(item).hide_skip_dialogs)
            self.assertEqual(self.tick(item, 1492.0).hide_skip_dialogs, hidden)

    def test_a_playlist_goes_on_whatever_the_popup_says(self):
        self.answer = False
        self.tick(dict(GAP, source="playlist"))  # so there the question whether you are still watching is asked
        self.assertTrue(self.prompts[0][1])

    def test_a_skin_with_its_own_popup_offers_movies(self):
        self.skin, self.countdown = True, (0, "Play")
        self.tick(FILMS)
        prompt = self.monitor.next_episode_state.skin_prompt
        self.assertEqual((prompt.heading, prompt.end_action), ("Watch another movie?", "Close"))


if __name__ == "__main__":
    unittest.main()
