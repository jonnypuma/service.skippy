# -*- coding: utf-8 -*-
"""AniSkip: which MyAnimeList episode is meant, and what becomes of its answer."""

import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import remote_aniskip as ani  # noqa: E402
import remote_http  # noqa: E402
import remote_lookup  # noqa: E402
from segment_item import SegmentItem  # noqa: E402


def _row(mal, tvdb, tmdb, media="TV"):
    return {"myanimelist": mal, "thetvdb-season": tvdb, "themoviedb-season": tmdb, "media": media}


def _episodes(season, first, count, absolute):
    out = {str(n + 1): {"seasonNumber": season, "episodeNumber": first + n, "absoluteEpisodeNumber": absolute + n}
           for n in range(count)}
    out["S1"] = {"seasonNumber": 0, "episodeNumber": 1}
    return {"episodes": out}


# Jujutsu Kaisen: three TVDB seasons (the third in two parts) that TMDB keeps partly in one
JJK = [_row(40748, 1, 1), _row(48561, 0, None, "MOVIE"), _row(51009, 2, 2), _row(57658, 3, 1), _row(63824, 3, 1)]
SPLIT = [_row(35760, 3, 3), _row(38524, 3, 3), _row(18397, 0, 0, "OVA")]
MAPS = {
    40748: _episodes(1, 1, 24, 1), 57658: _episodes(3, 1, 12, 48), 63824: {"episodes": {}},
    35760: _episodes(3, 1, 12, 38), 38524: _episodes(3, 13, 10, 50),
    21: {"episodes": {"1100": {"seasonNumber": 21, "episodeNumber": 209, "absoluteEpisodeNumber": 1100}}},
}
FOUND = {"found": True, "results": [
    {"interval": {"startTime": 0, "endTime": 90}, "skipType": "op"},
    {"interval": {"startTime": 1284, "endTime": 1390}, "skipType": "ed"},
    {"interval": {"startTime": 100, "endTime": 120}, "skipType": "recap"},
    {"interval": {"startTime": 100, "endTime": 120}, "skipType": "mixed-op"},
    {"interval": {"startTime": None, "endTime": 120}, "skipType": "op"},
    {"interval": None, "skipType": "op"}, "junk",
]}


class AniSkipTests(unittest.TestCase):
    def setUp(self):
        ani.clear_cache()
        self.addCleanup(ani.clear_cache)
        self.rows = JJK
        self.answer = FOUND
        self.urls = []
        p = patch.object(ani, "fetch_remote_json", self._fetch)
        p.start()
        self.addCleanup(p.stop)

    def _fetch(self, url, _name):
        self.urls.append(url)
        if url.startswith(ani.SHOW_IDS_URL):
            return self.rows
        if url.startswith(ani.EPISODE_IDS_URL):
            return MAPS[int(url.split("mal_id=")[1])]
        return self.answer

    def at(self, season, episode, **ids):
        return ani.resolve_episode(dict(ids or {"tvdb_id": 377543}, season=season, episode=episode))

    def test_a_season_that_is_one_entry_needs_one_request(self):
        self.assertEqual(self.at(2, 5), (51009, 5))
        self.assertEqual(len(self.urls), 1)
        self.assertEqual(self.at(2, 6), (51009, 6))
        self.assertEqual(len(self.urls), 1)

    def test_a_split_season_counts_from_1_in_its_second_part(self):
        self.rows = SPLIT
        self.assertEqual(self.at(3, 12), (35760, 12))
        self.assertEqual(self.at(3, 13), (38524, 1))

    def test_both_numberings_of_the_same_episode(self):
        self.assertEqual(self.at(3, 1), (57658, 1))  # TVDB
        self.assertEqual(self.at(1, 48, tmdb_id=95479), (57658, 1))  # TMDB
        self.assertEqual(self.at(1, 24), (40748, 24))

    def test_a_long_show_without_season_numbers(self):
        self.rows = [_row(21, None, None), _row(459, 0, None, "MOVIE")]
        self.assertEqual(self.at(21, 209), (21, 1100))

    def test_no_sure_match_is_no_match(self):
        self.assertEqual(self.at(3, 40), ())
        self.assertEqual(self.at(9, 1), ())
        self.assertEqual(self.at(0, 1), ())
        self.assertEqual(ani.resolve_episode({"season": 1, "episode": 1}), ())

    def test_a_show_that_is_not_anime_is_asked_about_once(self):
        self.rows = []
        for episode in (1, 2, 3):
            self.assertEqual(ani.fetch_aniskip_segments({"tvdb_id": 71663, "season": 1, "episode": episode}, 1300.0), [])
        self.assertEqual(len(self.urls), 1)

    def test_a_failed_request_is_not_an_answer(self):
        self.rows = None
        self.assertIsNone(ani.fetch_aniskip_segments({"tvdb_id": 1, "season": 1, "episode": 1}, 1300.0))
        self.rows = JJK
        self.assertEqual(self.at(2, 1, tvdb_id=1), (51009, 1))
        self.answer = None
        self.assertIsNone(ani.fetch_aniskip_segments({"tvdb_id": 1, "season": 2, "episode": 1}, 1300.0))

    def test_the_answer_becomes_segments_of_known_types(self):
        segments = ani.fetch_aniskip_segments({"tvdb_id": 1, "season": 2, "episode": 1}, 1377.0)
        self.assertEqual(
            [(s.segment_type_label, s.start_seconds, s.end_seconds, s.source) for s in segments],
            [("intro", 0.0, 90.0, "aniskip"), ("credits", 1284.0, 1377.0, "aniskip"), ("recap", 100.0, 120.0, "aniskip")],
        )
        self.assertIn("/51009/1?types=op&types=ed&types=recap&episodeLength=1377.000", self.urls[-1])


class MergeTests(unittest.TestCase):
    CONTEXT = {"type": "tv", "tvdb_id": 1, "tmdb_id": 2, "season": 1, "episode": 1}

    def lookup(self, ani_segs, order=remote_http.TV_SOURCES, cache=None):
        intro = [SegmentItem(60.0, 150.0, "intro", source="theintrodb")]
        with patch.object(remote_lookup, "build_tv_episode_context", return_value=self.CONTEXT), patch.object(
            remote_lookup, "fetch_theintrodb_segments", return_value=intro
        ), patch.object(remote_lookup, "fetch_introdb_segments", return_value=[]), patch.object(
            remote_lookup, "tv_source_order", return_value=order
        ), patch.object(remote_lookup, "record_online_segments_downloaded"), patch.object(remote_lookup, "fetch_aniskip_segments", return_value=ani_segs) as fetch:
            out = remote_lookup.fetch_remote_tv_segments_core({"type": "episode"}, 1400.0, {} if cache is None else cache)
        return [(s.segment_type_label, s.source) for s in out], fetch

    def test_it_only_fills_what_the_others_do_not_have(self):
        found = [SegmentItem(58.0, 148.0, "intro", source="aniskip"), SegmentItem(1300.0, 1390.0, "credits", source="aniskip")]
        out, _ = self.lookup(found)
        self.assertEqual(out, [("intro", "theintrodb"), ("credits", "aniskip")])

    def test_first_it_goes_before_the_others(self):
        found = [SegmentItem(58.0, 148.0, "intro", source="aniskip")]
        self.assertEqual(self.lookup(found, ("AniSkip", "TheIntroDB"))[0], [("intro", "aniskip")])

    def test_left_out_it_is_not_asked(self):
        out, fetch = self.lookup([], ("TheIntroDB", "IntroDB.app"))
        fetch.assert_not_called()
        self.assertEqual(out, [("intro", "theintrodb")])

    def test_a_failure_keeps_the_rest_but_is_not_cached(self):
        cache = {}
        out, _ = self.lookup(None, cache=cache)
        self.assertEqual(out, [("intro", "theintrodb")])
        self.assertEqual(cache, {})


if __name__ == "__main__":
    unittest.main()
