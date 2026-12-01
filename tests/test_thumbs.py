# -*- coding: utf-8 -*-
"""The thumbnail readers of the frame designs (.bif index, sheet folder names and cells)."""

import struct
import unittest

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import skippy_thumbs as th  # noqa: E402


def bif(frames, mult=1000):
    header = th.BIF_MAGIC + struct.pack("<III", 0, len(frames), mult) + b"\0" * 44
    offset = 64 + (len(frames) + 1) * 8
    index, body = b"", b""
    for ts, data in frames:
        index += struct.pack("<II", ts, offset)
        body += data
        offset += len(data)
    index += struct.pack("<II", 0xFFFFFFFF, offset)
    return header + index + body


class BifTests(unittest.TestCase):
    def test_index_and_nearest_frame(self):
        data = bif([(0, b"a" * 5), (10, b"b" * 7), (20, b"c" * 3)])
        size = th.bif_size(data[:64])
        self.assertEqual(size, 64 + 4 * 8)
        entries = th.bif_index(data[:size])
        self.assertEqual([e[0] for e in entries], [0, 10000, 20000])
        ms, offset, length = th.nearest(entries, 15000)
        self.assertEqual(data[offset:offset + length], b"b" * 7)
        self.assertEqual(th.nearest(entries, 0)[0], 0)
        self.assertEqual(th.nearest(entries, 999999)[0], 20000)

    def test_not_a_bif(self):
        self.assertEqual(th.bif_size(b"nothing at all here"), 0)
        self.assertEqual(th.bif_index(b"x" * 100), ())


class SheetTests(unittest.TestCase):
    def test_folder_names(self):
        self.assertEqual(th.parse_folder("320 - 10x10"), (320, 10, 10, th.SHEET_INTERVAL_MS))
        self.assertEqual(th.parse_folder("320 - 5x5 - 2000"), (320, 5, 5, 2000))
        self.assertIsNone(th.parse_folder("poster"))

    def test_cell(self):
        self.assertEqual(th.cell_of(0, 10, 10, 10000), (0, 0, 0))
        self.assertEqual(th.cell_of(125, 10, 10, 10000), (0, 2, 1))
        self.assertEqual(th.cell_of(1005, 10, 10, 10000), (1, 0, 0))


class CallTests(unittest.TestCase):
    def test_streams_have_none(self):
        self.assertEqual(th.frames("plugin://x/y.mkv", [1]), [])
        self.assertEqual(th.frames("", [1]), [])

    def test_strip_times_end_where_skip_lands(self):
        self.assertEqual(th.strip_times(0, 90, 4), [0, 30, 60, 90])
        self.assertEqual(th.strip_times(5, 9, 1), [9])


if __name__ == "__main__":
    unittest.main()
