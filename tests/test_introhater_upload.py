# -*- coding: utf-8 -*-
"""Uploading to IntroHater, and which services get an upload."""

import tempfile
import os
import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import online_segment_upload as upload  # noqa: E402
from segment_item import SegmentItem  # noqa: E402

EPISODE = {"type": "tv", "tmdb_id": 1, "show_imdb_id": "tt0903747", "season": 1, "episode": 2}
KEYS = {"theintrodb": "k1", "introdb": "k2", "introhater": "k3"}


class _Addon:
    def __init__(self, on=tuple(KEYS), **keys):
        self.values = {"online_upload_%s_api_key" % name: key for name, key in keys.items()}
        self.values.update({"online_upload_to_%s" % name: "true" for name in on})

    def getSetting(self, key):
        return self.values.get(key, "")


class ServiceTests(unittest.TestCase):
    def test_the_ones_turned_on_that_have_a_key(self):
        self.assertEqual(upload.chosen_services(_Addon(())), [])
        self.assertEqual(upload.chosen_services(_Addon(("introhater", "theintrodb"))), ["theintrodb", "introhater"])
        self.assertEqual(upload.services_with_key(KEYS, _Addon(introdb="  k2 ", introhater=" ")), {"introdb": "k2"})

    def test_the_settings_page_has_a_switch_and_a_key_that_shows_with_it(self):
        from xml.etree import ElementTree

        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "settings.xml")
        settings = {s.get("id"): s for s in ElementTree.parse(path).iter("setting")}
        for name in upload.SHOWN_NAMES:
            self.assertEqual(settings["online_upload_to_%s" % name].findtext("default"), "false")
            shown = settings["online_upload_%s_api_key" % name].find("dependencies/dependency")
            self.assertEqual((shown.get("type"), shown.get("setting"), shown.text), ("visible", "online_upload_to_%s" % name, "true"))


class SubmitTests(unittest.TestCase):
    def submit(self, answer=(201, {}, None), bucket="credits", key="k3", **context):
        self.sent = []
        with patch.object(upload, "_http_post_json", lambda *args: self.sent.append(args) or answer), patch.object(
            upload, "_translate", lambda number: "s%d" % number
        ):
            return upload._submit_introhater(dict(EPISODE, **context), bucket, 1300.123, 1390, key)

    def test_what_is_sent(self):
        self.assertEqual(self.submit(playback_duration_seconds=1400.0), (True, "ok"))
        self.assertEqual(self.sent, [("https://introhater.com/api/v1/segments", {"X-API-Key": "k3"}, {
            "videoId": "tt0903747:1:2", "start": 1300.12, "end": 1390.0, "label": "Credits", "sourceDuration": 1400.0})])
        self.submit()
        self.assertNotIn("sourceDuration", self.sent[0][2])

    def test_a_segment_they_have_already_is_done_with(self):
        self.assertTrue(self.submit((409, {"message": "Duplicate or invalid segment"}, None))[0])

    def test_refusals(self):
        self.assertEqual(self.submit((403, {"error": "Insufficient permissions"}, None)), (False, "s49438\n\nInsufficient permissions"))
        self.assertEqual(self.submit((400, {"error": "Too long"}, None)), (False, "s49439\n\nToo long"))

    def test_nothing_is_sent_without_a_key_or_an_episode(self):
        for change, text in ({"key": " "}, "s49437"), ({"show_imdb_id": None}, "s49440"), ({"season": 0}, "s49440"):
            self.assertEqual(self.submit(**change), (False, text))
            self.assertEqual(self.sent, [])


class UploadTests(unittest.TestCase):
    def upload(self, context, on=tuple(KEYS), **keys):
        sent, shown = [], []
        submit = {name: lambda _ctx, there, *_a, name=name: sent.append((name, there)) or (True, "ok") for name in KEYS}
        with patch.object(upload.xbmcaddon, "Addon", lambda *_a: _Addon(on, **keys)), patch.object(
            upload, "get_enriched_item_for_path", lambda _p: {}
        ), patch.object(upload, "build_upload_context", lambda _i: dict(context)), patch.object(
            upload, "playback_duration_seconds_for_upload", lambda *_a: 1400.0
        ), patch.object(upload, "_SUBMIT", submit), patch.object(upload, "_translate", lambda number: "s%d" % number), patch.object(
            upload, "_history_path", lambda: os.path.join(self.folder.name, "history.json")
        ), patch.object(upload, "record_online_segment_uploaded"), patch.object(
            upload, "show_editor_ok", lambda *args: shown.append(args)
        ):
            segments = [SegmentItem(1300, 1390, "credits"), SegmentItem(1391, 1399, "preview")]
            pending = [upload.segment_has_pending_upload(s, upload.services_with_key(on, _Addon(on, **keys)), upload._media_key(context)) for s in segments]
            upload.upload_segments_subset("/v.mkv", segments, on)
        return sent, pending, shown[0]

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def test_every_service_gets_what_it_takes_once(self):
        sent, pending, _shown = self.upload(EPISODE, **KEYS)
        self.assertEqual(sent, [("theintrodb", "credits"), ("introdb", "outro"), ("introhater", "credits"),
                                ("theintrodb", "preview"), ("introhater", "preview")])
        self.assertEqual(pending, [True, True])
        sent, pending, _shown = self.upload(EPISODE, **KEYS)
        self.assertEqual((sent, pending), ([], [False, False]))

    def test_a_film_does_not_go_to_introhater(self):
        film = {"type": "movie", "tmdb_id": 1, "imdb_id": "tt1"}
        sent, pending, shown = self.upload(film, ("introhater",), introhater="k3")
        self.assertEqual((sent, pending), ([], [False, False]))
        self.assertIn("s49440", shown[1])

    def test_a_missing_key_is_named(self):
        self.assertEqual(self.upload(EPISODE, ("introhater",), introdb="k2")[2], ("s39037", "s49437"))
        sent, _pending, shown = self.upload(EPISODE, ("introdb", "introhater"), introdb="k2")
        self.assertEqual(sent, [("introdb", "outro")])
        self.assertIn("IntroHater — s49437", shown[1])


if __name__ == "__main__":
    unittest.main()
