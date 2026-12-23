# -*- coding: utf-8 -*-
"""The small local web server that hands ffmpeg a network file."""

import time
import unittest
import urllib.error
import urllib.request

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import cut_feed  # noqa: E402

DATA = bytes(range(256)) * 5000


class Plain:
    opened = []

    def __init__(self, path):
        self.size = len(DATA)
        Plain.opened.append(path)

    def read_at(self, offset, count):
        return DATA[offset:offset + count]

    def close(self):
        Plain.opened.append("closed")


class PathTests(unittest.TestCase):
    def test_what_can_be_read(self):
        for path in ("nfs://nas/a.mkv", "SMB://nas/a.mkv", "/storage/a.mkv", "C:\\films\\a.mkv"):
            self.assertTrue(cut_feed.is_readable(path), path)
        for path in ("", None, "http://x/a.mkv", "plugin://a", "stack://a , b", "bluray://a", "nfs://nas/a.iso", "/a/b.strm", "pvr://x"):
            self.assertFalse(cut_feed.is_readable(path), path)

    def test_ranges(self):
        self.assertEqual(cut_feed.parse_range("", 100), (0, 99))
        self.assertEqual(cut_feed.parse_range("bytes=10-", 100), (10, 99))
        self.assertEqual(cut_feed.parse_range("bytes=10-19", 100), (10, 19))
        self.assertEqual(cut_feed.parse_range("bytes=90-500", 100), (90, 99))
        self.assertEqual(cut_feed.parse_range("bytes=-5", 100), (95, 99))
        for bad in ("bytes=100-", "bytes=20-10", "bytes=-", "bytes=-0", "items=1-2", "bytes=0-1,5-6"):
            self.assertIsNone(cut_feed.parse_range(bad, 100), bad)
        self.assertIsNone(cut_feed.parse_range("", 0))


class ServerTests(unittest.TestCase):
    def setUp(self):
        Plain.opened = []

    def get(self, address, span=None):
        request = urllib.request.Request(address, headers={"Range": span} if span else {})
        with urllib.request.urlopen(request, timeout=5) as answer:
            return answer.status, answer.read(), answer.headers

    def test_a_plain_file_needs_no_server(self):
        with cut_feed.Feed("/storage/a.mkv", Plain) as feed:
            self.assertEqual(feed.address, "/storage/a.mkv")
        self.assertEqual(Plain.opened, [])

    def test_a_network_file_is_served_to_this_device_only(self):
        with cut_feed.Feed("nfs://nas/a.mkv", Plain) as feed:
            self.assertTrue(feed.address.startswith("http://127.0.0.1:"))
            status, body, _headers = self.get(feed.address)
            self.assertEqual((status, body == DATA), (200, True))
            status, body, headers = self.get(feed.address, "bytes=1000-1999")
            self.assertEqual((status, body), (206, DATA[1000:2000]))
            self.assertEqual(headers["Content-Range"], "bytes 1000-1999/%d" % len(DATA))
            for wrong, span, code in ((feed.address + "x", None, 404), (feed.address.rsplit("/", 1)[0] + "/", None, 404),
                                      (feed.address, "bytes=99999999-", 416)):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    self.get(wrong, span)
                self.assertEqual(caught.exception.code, code)
                caught.exception.close()
            address = feed.address
        for _ in range(100):  # the thread that answered closes its file just after the answer has arrived
            if Plain.opened.count("closed") == Plain.opened.count("nfs://nas/a.mkv"):
                break
            time.sleep(0.02)
        self.assertEqual(Plain.opened.count("closed"), Plain.opened.count("nfs://nas/a.mkv"))
        with self.assertRaises(OSError):
            self.get(address)

    def test_the_address_cannot_be_guessed(self):
        with cut_feed.Feed("nfs://nas/a.mkv", Plain) as one, cut_feed.Feed("nfs://nas/a.mkv", Plain) as two:
            self.assertNotEqual(one.address.rsplit("/", 1)[1], two.address.rsplit("/", 1)[1])
            self.assertGreaterEqual(len(one.address.rsplit("/", 1)[1]), 16)


if __name__ == "__main__":
    unittest.main()
