# -*- coding: utf-8 -*-
"""The library's pictures in the Studios' previews: one question to the library gives both."""
import threading
import time
import types
import unittest
from unittest import mock

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import preview_art  # noqa: E402
import remote_http  # noqa: E402


class PreviewArtTests(unittest.TestCase):
    def setUp(self):
        for known in (preview_art._FOUND, preview_art._GIVEN):
            patch = mock.patch.dict(known, clear=True)
            patch.start()
            self.addCleanup(patch.stop)

    def ask(self, answers):
        asked = []

        def jsonrpc(method, _params, **_more):
            asked.append(method)
            key = "tvshows" if method.endswith("TVShows") else "movies"
            return {"result": {key: [{"art": art} for art in answers.get(key, [])]}}

        with mock.patch.object(remote_http, "jsonrpc", jsonrpc):
            return preview_art.library_fanart("f"), preview_art.library_poster("p"), asked

    def test_one_question_gives_both(self):
        shows = [{"poster": "1p"}, {"fanart": "2f", "poster": "2p"}]
        self.assertEqual(self.ask({"tvshows": shows}), ("2f", "1p", ["VideoLibrary.GetTVShows"]))

    def test_a_film_fills_what_the_shows_lack(self):
        self.assertEqual(self.ask({"tvshows": [{"fanart": "f1"}], "movies": [{"fanart": "x", "poster": "m"}]})[:2], ("f1", "m"))

    def test_an_empty_library_is_asked_once(self):
        self.assertEqual(self.ask({}), ("f", "p", ["VideoLibrary.GetTVShows", "VideoLibrary.GetMovies"]))

    def test_a_busy_library_is_not_waited_for(self):
        """8.51.0 on a box: the Studio opened right after a film and stood still for five seconds."""
        gate, texts = threading.Event(), types.SimpleNamespace(fanart="", poster="")

        def jsonrpc(_method, _params, **_more):
            gate.wait(10)
            return {"result": {"tvshows": [{"art": {"fanart": "f1", "poster": "p1"}}]}}

        with mock.patch.object(remote_http, "jsonrpc", jsonrpc), mock.patch.object(preview_art, "WAIT_S", 0.05):
            started = time.time()
            texts.fanart, texts.poster = preview_art.library_fanart("f"), preview_art.library_poster("p")
            self.assertLess(time.time() - started, 5)
            self.assertEqual((texts.fanart, texts.poster), ("f", "p"))
            self.assertFalse(preview_art.came_late(texts))
            asking = preview_art._ASKING[0]
            gate.set()
            asking.join(10)
        self.assertTrue(preview_art.came_late(texts))
        preview_art.fill(texts)
        self.assertEqual((texts.fanart, texts.poster), ("f1", "p1"))
        self.assertFalse(preview_art.came_late(texts))
        self.assertEqual(preview_art.library_poster("p"), "p1")

    def test_a_picture_of_its_own_is_left_alone(self):
        preview_art._GIVEN.update(fanart="f")
        preview_art._FOUND.update(fanart="f1", poster="")
        texts = types.SimpleNamespace(fanart="its own", poster="p")
        preview_art.fill(texts)
        self.assertEqual((texts.fanart, texts.poster), ("its own", "p"))


if __name__ == "__main__":
    unittest.main()
