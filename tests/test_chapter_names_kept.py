# -*- coding: utf-8 -*-
"""A chapter keeps the spelling it has in the file when Skippy writes it again."""

import unittest
import xml.etree.ElementTree as ET

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

from segment_item import SegmentItem, written_name  # noqa: E402
from service_embedded_chapters import _segments_from_rows  # noqa: E402
from service_online_sidecar_merge import _segment_item_with_times  # noqa: E402
from service_online_sidecar_write import _build_chapters_xml_tree  # noqa: E402
from service_segment_sources import _parse_chapter_xml_string  # noqa: E402


def _names(segments):
    return [e.text for e in _build_chapters_xml_tree(segments).iter("ChapterString")]


class ChapterNameTests(unittest.TestCase):
    ROWS = [
        {"name": "OPENING", "start": 0.0, "end": 60.0},
        {"name": " Chapter 2 ", "start": 60.0, "end": 900.0},
        {"name": "The Battle of Aqaba", "start": 900.0, "end": 1200.0},
    ]

    def test_embedded_chapters_keep_their_names(self):
        segments = _segments_from_rows(self.ROWS, None)
        self.assertEqual([s.segment_type_label for s in segments], ["intro", "chapter 2", "the battle of aqaba"])
        self.assertEqual(_names(segments), ["Intro", "Chapter 2", "The Battle of Aqaba"])

    def test_a_chapter_file_keeps_its_names_when_written_again(self):
        first = ET.tostring(_build_chapters_xml_tree(_segments_from_rows(self.ROWS, None)), encoding="unicode")
        self.assertEqual(_names(_parse_chapter_xml_string(first)), ["Intro", "Chapter 2", "The Battle of Aqaba"])

    def test_a_trimmed_copy_keeps_the_name_and_a_changed_label_wins(self):
        segment = SegmentItem(0, 10, "Chapter 2")
        self.assertEqual(written_name(_segment_item_with_times(segment, 1, 9)), "Chapter 2")
        segment.segment_type_label = "intro"
        self.assertEqual(written_name(segment), "intro")


if __name__ == "__main__":
    unittest.main()
