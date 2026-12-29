# -*- coding: utf-8 -*-
"""Remote merge cache must not store cooldown / transport failures."""

import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

from segment_item import SegmentItem


class RemoteLookupCacheTests(unittest.TestCase):
    def test_does_not_cache_when_a_source_returns_none(self):
        from remote_lookup import fetch_remote_tv_segments_core

        cache = {}
        item = {"type": "episode"}
        context = {
            "type": "episode",
            "tmdb_id": 1,
            "imdb_id": "tt1",
            "show_imdb_id": "tt1",
            "season": 1,
            "episode": 1,
        }
        intro = [SegmentItem(0.0, 10.0, "intro", source="introdb")]
        with patch("remote_lookup.build_tv_episode_context", return_value=context), patch(
            "remote_lookup.fetch_theintrodb_segments", return_value=None
        ), patch(
            "remote_lookup.fetch_introdb_segments", return_value=intro
        ), patch(
            "remote_lookup.fetch_aniskip_segments", return_value=[]
        ), patch(
            "remote_lookup.fetch_introhater_segments", return_value=[]
        ), patch(
            "remote_lookup.is_anime_show", return_value=False
        ), patch(
            "remote_lookup.record_online_segments_downloaded"
        ):
            out = fetch_remote_tv_segments_core(item, 3600.0, cache)
        self.assertEqual(len(out), 1)
        self.assertEqual(cache, {})

    def test_caches_real_empty_when_both_sources_return_lists(self):
        from remote_lookup import build_tv_cache_key, fetch_remote_tv_segments_core

        cache = {}
        item = {"type": "episode"}
        context = {
            "type": "episode",
            "tmdb_id": 2,
            "imdb_id": "tt2",
            "show_imdb_id": "tt2",
            "season": 1,
            "episode": 2,
        }
        with patch("remote_lookup.build_tv_episode_context", return_value=context), patch(
            "remote_lookup.fetch_theintrodb_segments", return_value=[]
        ), patch(
            "remote_lookup.fetch_introdb_segments", return_value=[]
        ), patch(
            "remote_lookup.fetch_aniskip_segments", return_value=[]
        ), patch(
            "remote_lookup.fetch_introhater_segments", return_value=[]
        ), patch(
            "remote_lookup.is_anime_show", return_value=False
        ):
            out = fetch_remote_tv_segments_core(item, 3600.0, cache)
        self.assertEqual(out, [])
        self.assertIn(build_tv_cache_key(context), cache)
        self.assertEqual(cache[build_tv_cache_key(context)], [])


class SourceOrderTests(unittest.TestCase):
    """The user's first choice wins; the next one is for what the first does not have."""

    def order(self, **chosen):
        import remote_http

        values = {"tv_online_source_%s" % place[1:]: name for place, name in chosen.items()}
        with patch.object(remote_http, "addon_get_setting_text", lambda _addon, key, default="": values.get(key, default)):
            return remote_http.tv_source_order(object())

    def test_the_settings(self):
        everyone = ("TheIntroDB", "IntroDB.app", "IntroHater", "AniSkip")
        self.assertEqual(self.order(), everyone)
        self.assertEqual(self.order(_1="", _2="nonsense"), everyone)
        self.assertEqual(self.order(_1="AniSkip", _4="TheIntroDB"), ("AniSkip", "IntroDB.app", "IntroHater", "TheIntroDB"))
        self.assertEqual(self.order(_3="None"), ("TheIntroDB", "IntroDB.app", "AniSkip"))
        self.assertEqual(self.order(_1="IntroDB.app"), ("IntroDB.app", "IntroHater", "AniSkip"))  # one place each
        self.assertEqual(self.order(_1="None", _2="None", _3="None", _4="None"), ())

    def test_the_settings_page_offers_exactly_these(self):
        import os
        from xml.etree import ElementTree

        import remote_http

        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "settings.xml")
        settings = {s.get("id"): s for s in ElementTree.parse(path).iter("setting")}
        for key, default in zip(remote_http.TV_SOURCE_SETTINGS, remote_http.TV_SOURCES):
            self.assertEqual([o.text for o in settings[key].iter("option")], [*remote_http.TV_SOURCES, remote_http.NO_SOURCE])
            self.assertEqual(settings[key].findtext("default"), default)

    def test_only_the_sources_in_the_order_are_asked(self):
        import remote_lookup

        asked = []
        fetch = lambda name: lambda *_args: asked.append(name) or []  # noqa: E731
        context = {"type": "tv", "tmdb_id": 3, "season": 1, "episode": 1}
        with patch.object(remote_lookup, "build_tv_episode_context", return_value=context), patch.object(
            remote_lookup, "tv_source_order", return_value=("AniSkip", "IntroDB.app")
        ), patch.object(remote_lookup, "fetch_theintrodb_segments", fetch("the")), patch.object(
            remote_lookup, "fetch_introdb_segments", fetch("app")
        ), patch.object(remote_lookup, "fetch_aniskip_segments", fetch("ani")), patch.object(
            remote_lookup, "fetch_introhater_segments", fetch("hater")
        ):
            remote_lookup.fetch_remote_tv_segments_core({"type": "episode"}, 1400.0, {})
            self.assertEqual(sorted(asked), ["ani", "app"])
            remote_lookup.fetch_remote_tv_segments_core({"type": "episode"}, 1400.0, {}, also=("TheIntroDB",))
            self.assertEqual(sorted(asked), ["ani", "ani", "app", "app", "the"])

    def test_a_type_comes_from_the_first_source_that_has_it(self):
        from remote_lookup import merge_remote_segments

        first = [SegmentItem(60.0, 150.0, "intro", source="theintrodb")]
        second = [SegmentItem(300.0, 390.0, "intro", source="introdb"), SegmentItem(1300.0, 1390.0, "credits", source="introdb")]
        for primary, secondary, expected in (
            (first, second, [("intro", 60.0), ("credits", 1300.0)]),
            (second, first, [("intro", 300.0), ("credits", 1300.0)]),
            ([], second, [("intro", 300.0), ("credits", 1300.0)]),
        ):
            merged = merge_remote_segments(primary, secondary)
            self.assertEqual([(s.segment_type_label, s.start_seconds) for s in merged], expected)


class RemoteOutroLabelTests(unittest.TestCase):
    def test_payload_key_outro_maps_to_credits(self):
        from remote_http import local_label_for_remote_payload_key

        self.assertEqual(local_label_for_remote_payload_key("outro"), "credits")
        self.assertEqual(local_label_for_remote_payload_key("credits"), "credits")
        self.assertEqual(local_label_for_remote_payload_key("intro"), "intro")

    def test_introdb_entries_store_outro_as_credits(self):
        from remote_lookup import _introdb_segment_entries

        segs = _introdb_segment_entries(
            {"outro": {"start_sec": 500.0, "end_sec": 560.0}, "intro": {"start_sec": 0.0, "end_sec": 45.0}},
            900.0,
        )
        labels = sorted(s.segment_type_label for s in segs)
        self.assertEqual(labels, ["credits", "intro"])
        credits = next(s for s in segs if s.segment_type_label == "credits")
        self.assertEqual(credits.source, "introdb")
        self.assertEqual(credits.start_seconds, 500.0)

    def test_an_outdated_episode_id_is_left_out_the_second_time(self):
        import remote_lookup

        context = {"type": "episode", "tvdb_id": 7, "tvdb_episode_id": 99, "season": 6, "episode": 21}
        asked = []

        def fetch(url, _name, extra_headers=None):
            asked.append(url.split("?")[1])
            return replies.pop(0)

        answer = {"credits": [{"start_ms": 2500000, "end_ms": 2555000}]}
        with patch.object(remote_lookup, "fetch_remote_json", fetch), patch.object(remote_lookup, "_theintrodb_lookup_api_key", return_value=""):
            replies = [remote_lookup.QUESTION_REFUSED, answer]
            found = remote_lookup.fetch_theintrodb_segments(context, 2555.0)
            self.assertEqual(asked, ["season=6&episode=21&tvdb_id=7&tvdb_episode_id=99&duration_ms=2555000", "season=6&episode=21&tvdb_id=7&duration_ms=2555000"])
            self.assertEqual([(s.start_seconds, s.end_seconds) for s in found], [(2500.0, 2555.0)])
            for reply, result, count in (({}, [], 1), (None, None, 1), (remote_lookup.QUESTION_REFUSED, [], 2)):
                del asked[:]
                replies = [reply, reply]
                self.assertEqual((remote_lookup.fetch_theintrodb_segments(context, 2555.0), len(asked)), (result, count))

    def test_theintrodb_entries_map_outro_key(self):
        from remote_lookup import _theintrodb_segment_entries

        segs = _theintrodb_segment_entries(
            {
                "outro": [{"start_ms": 500000, "end_ms": 560000}],
                "credits": [{"start_ms": 600000, "end_ms": 660000}],
            },
            900.0,
        )
        labels = [s.segment_type_label for s in segs]
        self.assertEqual(labels, ["credits", "credits"])


if __name__ == "__main__":
    unittest.main()
