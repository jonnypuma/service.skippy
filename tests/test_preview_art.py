# -*- coding: utf-8 -*-
"""The library's pictures in the Studios' previews: one question to the library gives both."""
import unittest
from unittest import mock

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import preview_art  # noqa: E402
import remote_http  # noqa: E402


class PreviewArtTests(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(preview_art._FOUND, clear=True)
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


if __name__ == "__main__":
    unittest.main()
