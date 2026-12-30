# -*- coding: utf-8 -*-
"""IntroHater: which of its entries are used, and that everything else that knows the episode beats it."""

import copy
import io
import socket
import time
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import remote_http  # noqa: E402
import remote_introhater as hater  # noqa: E402
import remote_lookup  # noqa: E402
import service_local_to_online_sync as sync  # noqa: E402
import service_online_sidecar_save as save  # noqa: E402
import service_segment_sources as sources  # noqa: E402
from segment_item import SegmentItem  # noqa: E402

LENGTH = 1400.0
ORDER = remote_http.TV_SOURCES


def _row(start, end, label="Intro", **more):
    return dict({"start": start, "end": end, "label": label, "votes": 1, "verified": True, "reportCount": 0,
                 "seriesSkip": False}, **more)


def _seg(start, end, label, source):
    return SegmentItem(float(start), float(end), label, source=source)


def _plain(segments):
    return [(s.segment_type_label, s.start_seconds, s.end_seconds) for s in segments]


class LookupTests(unittest.TestCase):
    def setUp(self):
        self.answers = {}
        self.urls = []
        p = patch.object(hater, "fetch_remote_json", self._fetch)
        p.start()
        self.addCleanup(p.stop)

    def _fetch(self, url, name, slow_tries):
        self.assertEqual((name, slow_tries), ("IntroHater", 2))
        self.urls.append(url)
        return self.answers.get(url.rsplit("/", 1)[1], [])

    def found(self, *rows, season=1, episode=2, length=LENGTH, first=(), **more):
        self.answers["tt0903747:1:%d" % episode] = list(first)
        self.answers["tt0903747:%d:%d" % (season, episode)] = list(rows)
        context = dict({"show_imdb_id": "tt0903747", "season": season, "episode": episode}, **more)
        out = hater.fetch_introhater_segments(context, length)
        return out if out is None else _plain(out)

    def test_the_labels_become_known_types(self):
        out = self.found(
            _row(1300, 1390, "Outro"), _row(10, 40, "Recap"), _row(60, 145, "OP"), _row(1395, 1450, "Preview"),
            _row(200, 230, "Something"), _row(300, 330, None),
        )
        self.assertEqual(out, [("recap", 10.0, 40.0), ("intro", 60.0, 145.0), ("credits", 1300.0, 1390.0),
                               ("preview", 1395.0, 1400.0)])
        self.assertEqual(self.urls, ["https://introhater.com/api/v1/segments/tt0903747:1:2"])

    def test_what_cannot_be_right_is_left_out(self):
        for row in (
            _row(0, 1335),  # nearly the whole episode
            _row(2, 3),
            _row(87, 87),
            _row(90, 60),
            _row(-5, 60),
            _row(0, 310),
            _row(900, 960),  # an intro in the second half
            _row(0, 120, "Outro"),  # credits at the start
            _row(1500, 1590, "Outro"),  # after the end: another cut
            _row(60, 145, seriesSkip=True),
            _row(60, 145, votes=-1),
            _row(60, 145, reportCount=2),
            _row(None, 150), {"label": "Intro"}, "junk", None,
        ):
            self.assertEqual(self.found(row), [], row)

    def test_a_short_episode_has_a_short_limit(self):
        self.assertEqual(self.found(_row(0, 110), length=420.0), [])
        self.assertEqual(self.found(_row(0, 25), length=420.0), [("intro", 0.0, 25.0)])

    def test_an_intro_of_exactly_90_seconds_is_a_guess(self):
        self.assertEqual(self.found(_row(38, 128), length=2900), [])
        self.assertEqual(self.found(_row(38, 128)), [])
        self.assertEqual(len(self.found(_row(38, 127), length=2900)), 1)
        self.assertEqual(len(self.found(_row(2700, 2790, "Outro"), length=2900)), 1)

    def test_an_anime_opening_may_be_90_seconds(self):
        self.assertEqual(self.found(_row(38, 128), is_anime=True), [("intro", 38.0, 128.0)])
        self.assertEqual(self.found(_row(900, 990), _row(0, 1335), is_anime=True), [])

    def test_rows_without_votes_or_marks_are_fine(self):
        self.assertEqual(self.found({"start": 0, "end": 80, "label": "Intro"}), [("intro", 0.0, 80.0)])

    def test_a_verified_entry_beats_an_overlapping_one(self):
        self.assertEqual(self.found(_row(50, 135, verified=False), _row(60, 145)), [("intro", 60.0, 145.0)])

    def test_later_seasons_do_not_get_the_times_of_season_1(self):
        intro, credits = _row(137, 222), _row(1300, 1390, "ED")
        self.assertEqual(self.found(intro, credits, season=2, first=[_row(137, 222, "OP")]), [("credits", 1300.0, 1390.0)])
        self.assertEqual(self.found(intro, season=2, first=[_row(98, 183)]), [("intro", 137.0, 222.0)])

    def test_season_1_is_only_asked_about_when_it_matters(self):
        self.found(_row(60, 145))
        self.assertEqual(len(self.urls), 1)
        self.found(_row(0, 1335), season=3)
        self.assertEqual(len(self.urls), 2)
        self.found(_row(60, 145), season=3)
        self.assertEqual(len(self.urls), 4)

    def test_a_failed_request_is_not_an_answer(self):
        self.answers["tt1:1:1"] = None
        context = {"show_imdb_id": "tt1", "season": 1, "episode": 1}
        self.assertIsNone(hater.fetch_introhater_segments(context, LENGTH))
        self.answers["tt1:2:1"] = [_row(60, 145)]
        self.assertIsNone(hater.fetch_introhater_segments(dict(context, season=2), LENGTH))

    def test_no_match_is_an_answer(self):
        self.answers["tt1:1:1"] = {}  # HTTP 404
        self.assertEqual(hater.fetch_introhater_segments({"show_imdb_id": "tt1", "season": 1, "episode": 1}, LENGTH), [])

    def test_it_never_asks_for_a_whole_show(self):
        for context in ({"show_imdb_id": "tt1", "season": 1}, {"show_imdb_id": "tt1", "season": 0, "episode": 1},
                        {"show_imdb_id": None, "season": 1, "episode": 1}, {}):
            self.assertEqual(hater.fetch_introhater_segments(context, LENGTH), [])
        self.assertEqual(self.urls, [])


FOUND = [_seg(1300, 1390, "credits", "introhater")]


class LastResortTests(unittest.TestCase):
    CONTEXT = {"type": "tv", "tvdb_id": 1, "show_imdb_id": "tt1", "season": 1, "episode": 1}

    def lookup(self, found=FOUND, the=(), app=(), ani=(), cache=None, anime=False, order=ORDER, **kwargs):
        fetch = found if callable(found) else (lambda *_args: copy.deepcopy(found))
        as_list = lambda x: x if x is None else list(x)  # noqa: E731
        with patch.object(remote_lookup, "build_tv_episode_context", return_value=self.CONTEXT), patch.object(
            remote_lookup, "fetch_theintrodb_segments", return_value=as_list(the)
        ), patch.object(remote_lookup, "fetch_introdb_segments", return_value=as_list(app)), patch.object(
            remote_lookup, "tv_source_order", return_value=order
        ), patch.object(remote_lookup, "record_online_segments_downloaded"), patch.object(
            remote_lookup, "fetch_aniskip_segments", return_value=None if ani == "failed" else ani
        ), patch.object(
            remote_lookup, "is_anime_show", return_value=anime
        ), patch.object(
            remote_lookup, "fetch_introhater_segments", side_effect=fetch
        ) as asked:
            out = remote_lookup.fetch_remote_tv_segments_core(
                {"type": "episode"}, LENGTH, {} if cache is None else cache, **kwargs
            )
        return [(s.segment_type_label, s.source) for s in out], asked.call_count

    def test_it_is_used_when_nobody_else_knows_the_episode(self):
        self.assertEqual(self.lookup(), ([("credits", "introhater")], 1))
        self.assertEqual(self.lookup(ani=[]), ([("credits", "introhater")], 1))

    def test_whoever_else_knows_something_shuts_it_out(self):
        aniskip_before = ("TheIntroDB", "IntroDB.app", "AniSkip", "IntroHater")
        for name, source in (("the", "theintrodb"), ("app", "introdb"), ("ani", "aniskip")):
            with self.subTest(source):
                known = [_seg(314, 331, "intro", source)]
                self.assertEqual(self.lookup(order=aniskip_before, **{name: known}), ([("intro", source)], 0))

    def test_a_source_that_failed_may_still_know_better(self):
        aniskip_before = ("TheIntroDB", "IntroDB.app", "AniSkip", "IntroHater")
        for failed in ({"the": None}, {"app": None}, {"ani": "failed"}):
            with self.subTest(failed):
                cache = {}
                self.assertEqual(self.lookup(cache=cache, order=aniskip_before, **failed), ([], 0))
                self.assertEqual(cache, {})

    def test_not_asked_when_off_or_when_the_video_has_its_own(self):
        self.assertEqual(self.lookup(order=("TheIntroDB", "IntroDB.app", "AniSkip")), ([], 0))
        self.assertEqual(self.lookup(last_resort=False), ([], 0))

    def test_anime_is_asked_before_aniskip_when_the_user_has_it_there(self):
        ani = [_seg(20, 110, "intro", "aniskip"), _seg(1310, 1400, "credits", "aniskip")]
        self.assertEqual(self.lookup(ani=ani, anime=True), ([("intro", "aniskip"), ("credits", "introhater")], 1))
        cache = {}
        self.assertEqual(self.lookup(ani="failed", anime=True, cache=cache), ([("credits", "introhater")], 1))
        self.assertEqual(cache, {})  # AniSkip may still have an opening

    def test_it_is_told_whether_the_show_is_anime(self):
        for anime in (True, False):
            told = []
            self.lookup(lambda context, _length: told.append(context["is_anime"]) or [], anime=anime)
            self.assertEqual(told, [anime])
        self.assertNotIn("is_anime", self.CONTEXT)

    def test_what_counts_as_anime(self):
        import remote_library

        for genres, title, anime in (
            (["Action", "Anime"], "", True),
            (["Animation", "Comedy"], "ワンパンマン", True),
            (["Animatie"], "怪獣8号", True),
            (["Animation", "Comedy"], "The Simpsons", False),
            (["Drama"], "地面師たち", False),
            ([], "", False),
        ):
            row = {"result": {"tvshowdetails": {"genre": genres, "originaltitle": title}}}
            with self.subTest(title=title, genres=genres), patch.object(remote_library, "jsonrpc", return_value=row):
                self.assertIs(remote_library.is_anime_show({"type": "episode", "tvshowid": 5}), anime)
        with patch.object(remote_library, "jsonrpc", return_value={}), patch.object(
            remote_library, "_resolve_tvshow_id", return_value=None
        ):
            self.assertFalse(remote_library.is_anime_show({"type": "episode"}))  # not in the library

    def test_only_a_complete_answer_is_cached(self):
        def broken(*_args):
            raise ValueError("no answer")

        for answer, kept in ((None, 0), (broken, 0), ([], 1), (FOUND, 1)):
            cache = {}
            self.lookup(answer, cache=cache)
            self.assertEqual(len(cache), kept)

    def test_a_slow_answer_only_gets_time_in_the_background(self):
        def slow(*_args):
            time.sleep(0.4)
            return FOUND

        with patch.object(remote_lookup, "LAST_RESORT_WAIT", 0.05), patch.object(
            remote_lookup, "LAST_RESORT_LONG_WAIT", 5.0
        ):
            cache = {}
            self.assertEqual(self.lookup(slow, cache=cache), ([], 1))
            self.assertEqual(len(cache), 1)  # not asked again for this video
            self.assertEqual(self.lookup(slow, in_background=True), ([("credits", "introhater")], 1))


    def test_placed_higher_it_is_asked_like_the_others(self):
        first, second = ("IntroHater", "TheIntroDB", "IntroDB.app"), ("TheIntroDB", "IntroHater", "IntroDB.app")
        the, app = [_seg(1310, 1390, "credits", "theintrodb")], [_seg(1280, 1390, "credits", "introdb")]
        self.assertEqual(self.lookup(the=the, app=app, order=first), ([("credits", "introhater")], 1))
        self.assertEqual(self.lookup(the=the, app=app, order=second), ([("credits", "theintrodb")], 1))
        self.assertEqual(self.lookup(app=app, order=second), ([("credits", "introhater")], 1))
        self.assertEqual(self.lookup([], app=app, order=first), ([("credits", "introdb")], 1))
        self.assertEqual(self.lookup(the=the, order=first, last_resort=False), ([("credits", "theintrodb")], 0))
        self.assertEqual(self.lookup(the=the, order=("TheIntroDB",)), ([("credits", "theintrodb")], 0))

    def test_what_it_stood_in_for_comes_back_where_it_may_not_count(self):
        merge, one = remote_lookup.merge_remote_segments, _seg(1300, 1390, "credits", "introhater")
        others = [_seg(1200, 1250, "credits", "theintrodb"), _seg(5, 40, "recap", "theintrodb")]
        merged = merge(merge([one], others), [_seg(1201, 1251, "credits", "introdb")])
        self.assertEqual([s.source for s in merged], ["theintrodb", "introhater"])
        self.assertEqual([(s.source, s.start_seconds) for s in hater.without_introhater(merged)], [("theintrodb", 5.0), ("theintrodb", 1200.0)])


class LocalSegmentsTests(unittest.TestCase):
    """What the video has of its own always beats IntroHater, also with Online first."""

    SIDECAR = [_seg(10, 60, "intro", "xml")]
    TRUSTED = [_seg(314, 331, "intro", "theintrodb")]

    def parse(self, remote, sidecar=(), chapters=(), chapters_on=True, priority="OnlineFirst"):
        flags = {"tv_use_online_segment_lookup": True, "use_embedded_chapters_fallback": chapters_on}
        asked, saved = [], []

        def fetch(_player, _monitor, has_local=False):
            asked.append(has_local)
            return list(remote)

        with patch.object(sources, "get_addon", return_value=MagicMock()), patch.object(
            sources, "addon_get_bool", lambda _a, name, default=False: flags.get(name, default)
        ), patch.object(sources, "addon_get_setting_text", lambda _a, _n, _d=None: priority), patch.object(
            sources, "parse_chapters", return_value=list(sidecar)
        ), patch.object(sources, "parse_edl", return_value=[]), patch.object(
            sources, "local_chapter_or_edl_file_exists", return_value=bool(sidecar)
        ), patch.object(sources, "parse_embedded_chapters", return_value=list(chapters)), patch.object(
            sources, "_embedded_player_id", return_value=1
        ), patch.object(sources, "_fetch_tv_remote_segments", fetch), patch.object(
            sources, "_apply_source_choices", lambda _p, parsed, _l, _r: parsed
        ), patch("service_embedded_sidecar_save.maybe_save"):
            out, origin = sources._parse_source_segments_uncached(
                "/tv/a.mkv", "episode", MagicMock(), MagicMock(), lambda _p, s: saved.append(s), None
            )
        return [s.source for s in out], origin, asked, len(saved)

    def test_a_sidecar_beats_it(self):
        self.assertEqual(self.parse(FOUND, self.SIDECAR), (["xml"], "local", [True], 0))

    def test_the_files_own_chapters_beat_it(self):
        chapters = [_seg(20, 80, "Intro", "embedded")]
        self.assertEqual(self.parse(FOUND, chapters=chapters), (["embedded"], "embedded", [False], 0))
        self.assertEqual(self.parse(FOUND, chapters=chapters, chapters_on=False)[:2], (["introhater"], "remote"))
        nameless = [_seg(0, 600, "Chapter 1", "embedded")]
        self.assertEqual(self.parse(FOUND, chapters=nameless)[:2], (["introhater"], "remote"))

    def test_the_other_sources_still_go_first_with_online_first(self):
        self.assertEqual(self.parse(self.TRUSTED, self.SIDECAR), (["theintrodb"], "remote", [True], 1))

    def test_the_background_lookup_does_not_ask_it_beside_a_sidecar(self):
        import service_deferred_remote_probe as probe

        for local in (False, True):
            with patch.object(probe, "fetch_remote_tv_segments", return_value=[]) as fetch, patch.object(
                probe, "get_player_snapshot"
            ):
                probe._fetch_remote_for_playback("episode", MagicMock(), MagicMock(), local)
            self.assertIs(fetch.call_args.kwargs["last_resort"], not local)


class NeverPassedOnTests(unittest.TestCase):
    """A wrong time in a sidecar would count as the user's own, and could be uploaded from there."""

    def saved(self, segments):
        with patch.object(save, "get_addon", return_value=MagicMock()), patch.object(
            save, "_online_sidecar_save_allowed", return_value=False
        ) as allowed:
            save.maybe_save_online_segments_to_sidecars("/tv/a.mkv", segments, None)
        return allowed.call_args.args[2]

    def test_it_is_never_written_to_a_sidecar(self):
        self.assertEqual(self.saved(FOUND), [])
        trusted = [_seg(314, 331, "intro", "theintrodb"), _seg(1, 9, "recap", "aniskip")]
        self.assertEqual(self.saved(trusted + FOUND), trusted)

    def test_sync_does_not_see_it(self):
        for found in (FOUND, None):
            with patch.object(sync, "fetch_remote_tv_segments", return_value=found) as fetch:
                self.assertEqual(sync.probe_remote_segments_for_sync("episode", MagicMock(), MagicMock()), [])
            self.assertIs(fetch.call_args.kwargs["last_resort"], False)


class SlowAnswerTests(unittest.TestCase):
    """The shared request code: a service that is still searching has not failed."""

    def ask(self, answers, **kwargs):
        import remote_http

        asked = []

        def urlopen(request, timeout):
            asked.append(request.full_url)
            answer = answers[len(asked) - 1]
            if isinstance(answer, Exception):
                raise answer
            return io.BytesIO(answer)

        with patch.object(remote_http, "urlopen", urlopen), patch.object(
            remote_http, "_remote_failure_cooldown_seconds", return_value=60
        ), patch.dict(remote_http._REMOTE_FETCH_COOL_UNTIL, {}, clear=True), patch.dict(
            remote_http._REMOTE_FETCH_FAILURE_STREAK, {}, clear=True
        ):
            out = remote_http.fetch_remote_json("https://example.test/a", "IntroHater", **kwargs)
            return out, len(asked), "introhater" in remote_http._REMOTE_FETCH_COOL_UNTIL

    def test_the_second_answer_counts(self):
        self.assertEqual(self.ask([socket.timeout(), b"[1]"], slow_tries=2), ([1], 2, False))

    def test_twice_too_slow_is_no_match_and_no_failure(self):
        self.assertEqual(self.ask([socket.timeout()] * 3, slow_tries=2), ({}, 2, False))

    def test_the_other_sources_are_asked_once(self):
        self.assertEqual(self.ask([socket.timeout()] * 3), (None, 1, True))

    def test_a_dead_connection_is_not_tried_again(self):
        self.assertEqual(self.ask([URLError(socket.timeout())] * 3, slow_tries=2), (None, 1, True))


class NamesTests(unittest.TestCase):
    def test_every_list_of_sources_knows_it(self):
        from segment_editor_layout import SOURCE_NAMES
        from service_online_sidecar_merge import _source_display_name
        from skip_source_picker_ui import online_names
        from skippy_diagnostics_ui import source_name

        self.assertEqual(
            {SOURCE_NAMES["introhater"], _source_display_name("introhater"), online_names(["introhater"]),
             source_name("introhater")},
            {"IntroHater"},
        )

    def test_uploads_still_offer_what_only_it_has(self):
        found = [_seg(60, 150, "intro", "introhater"), _seg(10, 40, "recap", "aniskip"),
                 _seg(1300, 1390, "credits", "introdb")]
        self.assertEqual(sync._remote_buckets(found), sync._remote_buckets(found[2:]))
        self.assertEqual(len(sync._remote_buckets(found)), 1)


if __name__ == "__main__":
    unittest.main()
