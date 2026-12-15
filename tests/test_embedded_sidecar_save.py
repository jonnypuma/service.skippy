# -*- coding: utf-8 -*-
"""8.37.0: a file's own chapters are written as sidecars only when they are all there is and name known types."""

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import service_embedded_sidecar_save as es  # noqa: E402

VIDEO = "nfs://server/tv/Show/Show.S01E01.mkv"


def seg(label, start=0.0, end=10.0):
    return SimpleNamespace(segment_type_label=label, start_seconds=start, end_seconds=end)


KNOWN = [seg("Intro", 0, 60), seg("Chapter 2", 60, 1200), seg("Credits", 1200, 1300)]
UNKNOWN = [seg("Chapter 1", 0, 600), seg("Chapter 2", 600, 1300)]


class WantedTests(unittest.TestCase):
    def wanted(self, fmt="Both", segments=KNOWN, origin="embedded", sidecar=False, path_ok=True, monitor=None):
        with patch.object(es, "save_format", lambda _addon: fmt), patch(
            "service_sidecar_paths.local_chapter_or_edl_file_exists", lambda *_a, **_k: sidecar
        ), patch("service_sidecar_paths.playback_path_supports_sidecar_chapters_xml", lambda _p: path_ok), patch(
            "service_segment_sources.has_known_type", lambda s: any(x.segment_type_label != "Chapter 1" and
                                                                    x.segment_type_label != "Chapter 2" for x in s)
        ):
            return es.wanted(object(), VIDEO, segments, origin, monitor)

    def test_known_embedded_chapters_without_sidecar_are_saved(self):
        self.assertEqual(self.wanted(), "Both")
        self.assertEqual(self.wanted(fmt="XML"), "XML")

    def test_off_saves_nothing(self):
        self.assertEqual(self.wanted(fmt="Off"), "")

    def test_only_when_the_embedded_chapters_won(self):
        self.assertEqual(self.wanted(origin="remote"), "")
        self.assertEqual(self.wanted(origin="local"), "")

    def test_chapters_without_a_known_type_are_not_saved(self):
        self.assertEqual(self.wanted(segments=UNKNOWN), "")

    def test_an_existing_sidecar_is_left_alone(self):
        self.assertEqual(self.wanted(sidecar=True), "")

    def test_streams_and_plugins_have_no_folder(self):
        self.assertEqual(self.wanted(path_ok=False), "")

    def test_once_per_file(self):
        monitor = SimpleNamespace(embedded_sidecar_saved_path=VIDEO)
        self.assertEqual(self.wanted(monitor=monitor), "")


class WriteTests(unittest.TestCase):
    def write(self, fmt):
        xml_writes, edl_writes = [], []
        writer = MagicMock(_write_chapters_xml_to_path=lambda path, items: xml_writes.append((path, items)))
        parser = MagicMock(save_edl=lambda path, items: edl_writes.append((path, items)) or True)
        paths = MagicMock(_default_new_sidecar_chapter_xml_path=lambda p: p.rsplit(".", 1)[0] + "_chapters.xml")
        with patch.dict(sys.modules, {"service_online_sidecar_write": writer, "segment_editor_parser": parser,
                                      "service_sidecar_paths": paths}), \
                patch.object(es, "known_only", lambda s: [x for x in s if not x.segment_type_label.startswith("Chapter")]):
            written = es.write(VIDEO, KNOWN, fmt)
        return written, xml_writes, edl_writes

    def test_xml_keeps_every_chapter(self):
        written, xml_writes, edl_writes = self.write("XML")
        self.assertEqual(written, ["nfs://server/tv/Show/Show.S01E01_chapters.xml"])
        self.assertEqual(len(xml_writes[0][1]), 3)
        self.assertEqual(edl_writes, [])

    def test_edl_gets_only_the_known_types(self):
        written, xml_writes, edl_writes = self.write("EDL")
        self.assertEqual(written, ["nfs://server/tv/Show/Show.S01E01.edl"])
        self.assertEqual([s.segment_type_label for s in edl_writes[0][1]], ["Intro", "Credits"])
        self.assertEqual(xml_writes, [])

    def test_both(self):
        written, _x, _e = self.write("Both")
        self.assertEqual(len(written), 2)


if __name__ == "__main__":
    unittest.main()
