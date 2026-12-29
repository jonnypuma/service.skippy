# -*- coding: utf-8 -*-
"""IntroDB.app's open data as a source for many episodes."""

import gzip
import io
import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import introdb_export  # noqa: E402

TEXT = b"""imdb_id,is_movie,season,episode,segment,start_ms,end_ms,confidence,submission_count,updated_at
tt0020821,t,0,0,outro,4341718,4348576,1.000,1,2026-09-24T12:12:20Z
tt0042100,f,1,1,intro,0,89000,1.000,1,2026-12-08T05:32:13Z
tt0042100,f,1,1,outro,2900000,,1.000,1,2026-12-08T05:32:13Z
tt0042100,f,1,11,outro,2800000,2990000,1.000,1,2026-12-08T05:32:13Z
tt00421001,f,1,1,recap,1000,30000,1.000,1,2026-12-08T05:32:13Z"""


class ExportTests(unittest.TestCase):
    def found(self, imdb_id, season, episode, text=TEXT):
        context = {"show_imdb_id": imdb_id, "season": season, "episode": episode}
        return [(s.segment_type_label, s.start_seconds, s.end_seconds, s.source)
                for s in introdb_export.Export(text).segments(context, 3000.0)]

    def test_the_rows_of_one_episode(self):
        self.assertEqual(self.found("tt0042100", 1, 1), [("intro", 1.0, 89.0, "introdb"), ("credits", 2900.0, 3000.0, "introdb")])
        self.assertEqual(self.found("tt0042100", 1, 11, TEXT.replace(b"\n", b"\r\n")), [("credits", 2800.0, 2990.0, "introdb")])
        self.assertEqual(self.found("tt00421001", 1, 1), [("recap", 1.0, 30.0, "introdb")])  # the last line
        for nothing in (("tt0042100", 2, 1), ("tt0020821", 0, 0), (None, 1, 1), ("tt0042100", None, 1)):
            self.assertEqual(self.found(*nothing), [])

    def fetch(self, body):
        with patch.object(introdb_export, "urlopen", side_effect=body if isinstance(body, Exception) else [io.BytesIO(body)]):
            return introdb_export.fetch()

    def test_fetching(self):
        self.assertIsNotNone(self.fetch(gzip.compress(TEXT)))
        for bad in (OSError("no network"), b"<html>", gzip.compress(b"id,other\n1,2"), gzip.compress(TEXT)[:-9]):
            self.assertIsNone(self.fetch(bad))
        with patch.object(introdb_export, "MAX_BYTES", 300):
            self.assertIsNone(self.fetch(gzip.compress(TEXT)))


if __name__ == "__main__":
    unittest.main()
