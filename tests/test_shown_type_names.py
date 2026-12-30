# -*- coding: utf-8 -*-
"""Built-in segment types are shown in Kodi's language, and saved with their English name."""

import re
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import marker_overlay
import segment_marker
import segment_types as st
import settings_utils

ROOT = Path(__file__).resolve().parents[1]


def german():
    text = (ROOT / "resources/language/resource.language.de_de/strings.po").read_text(encoding="utf-8")
    found = {int(n): t for n, t in re.findall(r'msgctxt "#(\d+)"\r?\nmsgid ".*"\r?\nmsgstr "(.*)"', text)}
    addon = MagicMock()
    addon.getLocalizedString = lambda number: found.get(number, "")
    addon.getSetting = lambda _key: "false"
    addon.getAddonInfo = lambda _key: ""
    return addon


class ShownNames(unittest.TestCase):
    def setUp(self):
        custom = st.seeded_builtin_types()
        st.add_custom_type(custom, "Recap of the war")
        st.set_catalog_for_tests(custom)
        self.addCleanup(st.set_catalog_for_tests, None)
        self.addon = german()
        for name in ("settings_utils.get_addon", "segment_marker.get_addon"):
            p = patch(name, return_value=self.addon)
            p.start()
            self.addCleanup(p.stop)

    def test_every_built_in_type_has_a_text(self):
        self.assertEqual(set(st.NAME_STRING_IDS), set(st.BUILTIN_BY_ID))
        self.assertLessEqual(set(st.PICKER_STRING_IDS), set(st.BUILTIN_BY_ID))

    def test_shown_in_german_and_kept_in_english(self):
        self.assertEqual(settings_utils.format_segment_label_for_ui("recap"), "Rückblick")
        self.assertEqual(settings_utils.format_segment_label_for_ui("bts"), "Hinter den Kulissen")
        self.assertEqual(st.display_label_for("recap"), "Recap")

    def test_custom_and_unknown_names_are_left_alone(self):
        self.assertEqual(st.shown_label_for("Recap of the war"), "Recap of the war")
        self.assertEqual(st.shown_label_for("Chapter 7"), "Chapter 7")

    def test_the_marker_shows_german_and_returns_the_catalog_name(self):
        names = st.get_custom_segment_keyword_labels()
        seen = []
        for i, name in enumerate(names):
            with patch.object(segment_marker, "pick_marker_index", return_value=i) as pick:
                self.assertEqual(segment_marker.pick_segment_type(self.addon), name)
            seen = pick.call_args[0][3]
        self.assertIn("Prolog (Handlung vor dem Vorspann)", seen)
        self.assertIn("Recap of the war", seen)
        with patch.object(segment_marker, "pick_marker_index", return_value=None):
            self.assertIsNone(segment_marker.pick_segment_type(self.addon))

    def test_the_save_confirmation_is_german(self):
        with patch.object(segment_marker.xbmcgui, "Dialog") as dialog:
            segment_marker.confirm_save(self.addon, 1, 2, "Recap")
        self.assertIn("Rückblick:", dialog.return_value.yesno.call_args[0][1])

    def test_the_save_method_is_german_and_returns_its_key(self):
        keys = []
        for i in range(5):
            with patch.object(segment_marker, "pick_marker_index", return_value=i) as pick:
                keys.append(segment_marker.ask_marker_existing_policy(self.addon, []))
        self.assertEqual(keys, ["MergeNonOverlapping", "KeepBothOldAfterNew", "OverwriteOverlapping",
                                "AppendAlways", "ReplaceFile"])
        self.assertIn("Datei ersetzen", pick.call_args[0][3])

    def test_the_marks_bar_is_german(self):
        bar = marker_overlay.layout({"start": 10, "end": 20, "label": "Recap", "saved": True}, 100)
        self.assertTrue(bar["left_label"][4].startswith("Rückblick"))


class WhyNothingCanBeMarked(unittest.TestCase):
    EMBY = "http://127.0.0.1:57342/dynamic/abc/v-1-episode.mkv"

    def setUp(self):
        self.addon = MagicMock()
        self.addon.getLocalizedString = lambda _n: ""
        self.addon.getSetting = lambda key: "true" if key == "segment_marker_enabled" else ""

    def test_the_reason_fits_what_is_playing(self):
        why = settings_utils.no_segments_reason
        self.assertEqual(why(self.addon, "smb://nas/show.mkv"), "")
        self.assertIn("Native (direct paths)", why(self.addon, self.EMBY))
        self.assertNotIn("Emby", why(self.addon, "https://host/film.mkv"))
        self.assertIn("web address", why(self.addon, "https://host/film.mkv"))
        with patch.object(settings_utils, "is_live_tv_playback", return_value=True):
            self.assertIn("live TV", why(self.addon, "pvr://channels/tv/1"))

    def test_a_press_is_answered_and_nothing_is_marked(self):
        with patch.object(segment_marker, "get_addon", return_value=self.addon), \
                patch.object(segment_marker, "get_current_playback_time", return_value=5.0), \
                patch.object(segment_marker, "get_video_path", return_value=self.EMBY), \
                patch.object(segment_marker, "set_pending_start") as start, \
                patch.object(segment_marker, "log") as log, \
                patch.object(segment_marker.xbmcgui, "Dialog") as dialog:
            segment_marker.main()
        start.assert_not_called()
        self.assertIn("Emby", dialog.return_value.ok.call_args[0][1])
        self.assertNotIn("live TV", log.call_args[0][0])

    def test_the_editor_gives_the_same_reason(self):
        import segment_editor_session as session

        with patch.object(session.xbmc, "Player") as player:
            player.return_value.getPlayingFile.return_value = self.EMBY
            self.assertIn("Emby", session._why_no_video(self.addon))
            player.return_value.getPlayingFile.side_effect = RuntimeError
            self.assertEqual(session._why_no_video(self.addon), "")


if __name__ == "__main__":
    unittest.main()
