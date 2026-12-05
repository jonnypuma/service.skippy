# -*- coding: utf-8 -*-
"""Statistics counters, the statistics modal text, and per-title override storage."""

import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import per_show_overrides
import skippy_profile_store
import skippy_statistics_ui
import skippy_stats


class _ProfileTempDir(unittest.TestCase):
    """Point the profile store at a throwaway directory for each test."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        patcher = patch.object(
            skippy_profile_store, "profile_dir", return_value=self._tmp.name
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._tmp.cleanup)
        skippy_stats.clear_cache()
        per_show_overrides.clear_cache()
        self.addCleanup(skippy_stats.clear_cache)
        self.addCleanup(per_show_overrides.clear_cache)


class StatisticsTests(_ProfileTempDir):
    def test_skips_accumulate_per_type_and_total(self):
        skippy_stats.record_skip("Intro", 62.5)
        skippy_stats.record_skip("intro", 30.0)
        skippy_stats.record_skip("Recap", 20.25)

        stats = skippy_stats.load_statistics()
        self.assertEqual(stats["skips"]["total"], 3)
        self.assertEqual(stats["skips"]["by_type"], {"intro": 2, "recap": 1})
        self.assertAlmostEqual(stats["skips"]["seconds_saved"], 112.75, places=3)

    def test_online_counters_are_separate(self):
        skippy_stats.record_online_segments_downloaded(4)
        skippy_stats.record_online_segments_downloaded(0)
        skippy_stats.record_online_segment_uploaded()

        stats = skippy_stats.load_statistics()
        self.assertEqual(stats["online"]["segments_downloaded"], 4)
        self.assertEqual(stats["online"]["segments_uploaded"], 1)

    def test_counters_survive_a_cache_drop(self):
        skippy_stats.record_skip("Intro", 10.0)
        skippy_stats.clear_cache()
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 1)

    def test_returned_stats_are_a_copy(self):
        skippy_stats.record_skip("Intro", 10.0)
        stats = skippy_stats.load_statistics()
        stats["skips"]["by_type"]["intro"] = 99
        stats["skips"]["total"] = 99
        self.assertEqual(
            skippy_stats.load_statistics()["skips"]["by_type"], {"intro": 1}
        )
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 1)

    def test_reset_zeroes_everything(self):
        skippy_stats.record_skip("Intro", 10.0)
        skippy_stats.record_online_segment_uploaded()
        skippy_stats.reset_statistics()

        stats = skippy_stats.load_statistics()
        self.assertEqual(stats["skips"]["total"], 0)
        self.assertEqual(stats["skips"]["by_type"], {})
        self.assertEqual(stats["online"]["segments_uploaded"], 0)

    def test_corrupt_file_falls_back_to_empty(self):
        path = skippy_profile_store.profile_path(skippy_stats.STATS_FILENAME)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 0)


class StatisticsTextTests(_ProfileTempDir):
    def test_saved_time_units(self):
        addon = None
        self.assertEqual(skippy_statistics_ui.format_saved_time(addon, 45), "45s")
        self.assertEqual(skippy_statistics_ui.format_saved_time(addon, 125), "2m 05s")
        self.assertEqual(skippy_statistics_ui.format_saved_time(addon, 8100), "2h 15m")
        self.assertEqual(skippy_statistics_ui.format_saved_time(addon, -5), "0s")
        self.assertEqual(skippy_statistics_ui.format_saved_time(addon, None), "0s")

    def test_body_lists_totals_and_types(self):
        skippy_stats.record_skip("Intro", 90.0)
        skippy_stats.record_skip("Intro", 30.0)
        skippy_stats.record_skip("Recap", 20.0)
        skippy_stats.record_online_segments_downloaded(7)
        skippy_stats.record_online_segment_uploaded(2)

        text = skippy_statistics_ui.build_statistics_text(None)
        self.assertIn("Time saved: 2m 20s", text)
        self.assertIn("Segments skipped: 3", text)
        self.assertIn("Intro: 2", text)
        self.assertIn("Recap: 1", text)
        self.assertIn("Online segments downloaded: 7", text)
        self.assertIn("Online segments uploaded: 2", text)
        self.assertLess(text.index("Intro: 2"), text.index("Recap: 1"))

    def test_body_without_skips_shows_placeholder(self):
        text = skippy_statistics_ui.build_statistics_text(None)
        self.assertIn("No skips recorded yet", text)
        self.assertIn("Segments skipped: 0", text)

    def test_modal_is_read_only(self):
        skippy_stats.record_skip("Intro", 30.0)
        with patch("skippy_panel_ui.show_panel_rows") as show:
            skippy_statistics_ui.show_statistics_modal()
        heading, rows = show.call_args[0][:2]
        self.assertIn("Statistics", heading)
        self.assertIn(("Segments skipped", "1"), [(r.label, r.label2) for r in rows])
        self.assertIn("Counting since", show.call_args.kwargs["footnote"])
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 1)

    def test_rows_have_the_name_at_the_left_and_the_value_at_the_right(self):
        skippy_stats.record_skip("Intro", 90.0)
        skippy_stats.record_skip("Intro", 30.0)
        skippy_stats.record_skip("Recap", 20.0)
        skippy_stats.record_online_segments_downloaded(7)
        skippy_stats.record_online_segment_uploaded(2)
        rows, footnote = skippy_statistics_ui.build_statistics_rows(None)
        pairs = [(r.label, r.label2) for r in rows if not r.header]
        self.assertEqual(
            pairs,
            [
                ("Time saved", "2m 20s"),
                ("Segments skipped", "3"),
                ("Today", "2m 20s"),
                ("Last 7 days", "2m 20s"),
                ("Last 30 days", "2m 20s"),
                ("Last 365 days", "2m 20s"),
                ("Intro", "2"),
                ("Recap", "1"),
                ("Online segments downloaded", "7"),
                ("Online segments uploaded", "2"),
            ],
        )
        headers = [r.label for r in rows if r.header]
        self.assertEqual(headers[:2], ["Time saved recently", "Skips by segment type"])
        self.assertEqual(headers[2], "")  # a gap before the online rows
        self.assertTrue(footnote.startswith("Counting since "))

    def test_time_saved_per_period_and_per_season(self):
        import datetime

        today = datetime.date(2026, 12, 5)
        days = {"2026-12-05": 60.0, "2026-12-01": 120.0, "2026-11-20": 300.0, "2025-01-01": 900.0}
        self.assertEqual(skippy_statistics_ui.period_totals(days, today),
                         [(1, 60.0), (7, 180.0), (30, 480.0), (365, 480.0)])
        by_title = {"tv:1": {"name": "Show", "skips": 3, "seconds_saved": 400.0, "seasons": {"1": 100.0, "2": 300.0}},
                    "movie:2": {"name": "Film", "skips": 1, "seconds_saved": 60.0}}
        lines = skippy_statistics_ui._title_lines(None, by_title)
        self.assertEqual([name.strip() for name, _value in lines], ["Show", "Season 2", "Season 1", "Film"])

    def test_days_are_kept_and_merged_from_a_backup(self):
        skippy_stats.record_skip("Intro", 30.0)
        days = skippy_stats.load_statistics()["skips"]["by_day"]
        self.assertEqual(list(days.values()), [30.0])
        skippy_stats.merge_statistics_from_backup({"skips": {"by_day": {"2026-01-02": 50.0}}})
        self.assertEqual(skippy_stats.load_statistics()["skips"]["by_day"]["2026-01-02"], 50.0)

    def test_without_skips_the_placeholder_is_a_plain_row(self):
        rows, _footnote = skippy_statistics_ui.build_statistics_rows(None)
        plain = [r for r in rows if not r.header]
        self.assertIn(("No skips recorded yet", ""), [(r.label, r.label2) for r in plain])

    def test_a_translated_line_that_does_not_end_with_its_value_stays_whole(self):
        row = skippy_statistics_ui._name_value_row("42 segments skipped so far", 42)
        self.assertEqual((row.label, row.label2), ("42 segments skipped so far", ""))
        row = skippy_statistics_ui._name_value_row("Temps \u00e9conomis\u00e9 : 2h 14m", "2h 14m")
        self.assertEqual((row.label, row.label2), ("Temps \u00e9conomis\u00e9", "2h 14m"))
        row = skippy_statistics_ui._name_value_row("Zeit gespart:2m", "2m")
        self.assertEqual((row.label, row.label2), ("Zeit gespart", "2m"))
        row = skippy_statistics_ui._name_value_row("3", 3)
        self.assertEqual((row.label, row.label2), ("3", ""))

    def test_the_text_form_is_still_available(self):
        text = skippy_statistics_ui.build_statistics_text(None)
        self.assertIn("Segments skipped: 0", text)

    def test_reset_needs_confirmation(self):
        skippy_stats.record_skip("Intro", 30.0)
        with patch("skippy_panel_ui.show_panel_yesno", return_value=False) as ask:
            skippy_statistics_ui.confirm_and_reset_statistics()
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 1)
        heading, message, yes, no = ask.call_args[0]
        self.assertEqual((yes, no), ("Reset", "Cancel"))

        with patch("skippy_panel_ui.show_panel_yesno", return_value=True):
            skippy_statistics_ui.confirm_and_reset_statistics()
        self.assertEqual(skippy_stats.load_statistics()["skips"]["total"], 0)


class OverrideKeyTests(unittest.TestCase):
    def test_tmdb_id_preferred_over_imdb(self):
        key = per_show_overrides.override_key_for_identity(
            {"type": "episode", "tmdb_id": 1396, "imdb_id": "tt0903747"}
        )
        self.assertEqual(key, "tv_tmdb_1396")

    def test_imdb_fallback_and_movie_kind(self):
        key = per_show_overrides.override_key_for_identity(
            {"type": "movie", "imdb_id": "tt0133093"}
        )
        self.assertEqual(key, "movie_imdb_tt0133093")

    def test_no_ids_gives_no_key(self):
        self.assertIsNone(
            per_show_overrides.override_key_for_identity({"type": "movie"})
        )
        self.assertIsNone(per_show_overrides.override_key_for_identity(None))


class OverrideStoreTests(_ProfileTempDir):
    def test_save_and_lookup_is_label_normalized(self):
        self.assertTrue(
            per_show_overrides.save_override(
                "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
            )
        )
        self.assertEqual(
            per_show_overrides.lookup_override("tv_tmdb_1396", "intro"),
            per_show_overrides.MODE_AUTO,
        )
        self.assertIsNone(
            per_show_overrides.lookup_override("tv_tmdb_1396", "Recap")
        )
        self.assertIsNone(per_show_overrides.lookup_override("tv_tmdb_9999", "Intro"))

    def test_declined_is_remembered_so_we_stop_asking(self):
        per_show_overrides.save_override(
            "movie_tmdb_603", "Credits", per_show_overrides.MODE_DECLINED
        )
        self.assertEqual(
            per_show_overrides.lookup_override("movie_tmdb_603", "credits"),
            per_show_overrides.MODE_DECLINED,
        )

    def test_second_segment_type_keeps_the_first(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO
        )
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Recap", per_show_overrides.MODE_DECLINED
        )
        per_show_overrides.clear_cache()
        stored = per_show_overrides.load_overrides("tv_tmdb_1396")
        self.assertEqual(
            stored,
            {
                "intro": per_show_overrides.MODE_AUTO,
                "recap": per_show_overrides.MODE_DECLINED,
            },
        )

    def test_one_file_per_title(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO
        )
        per_show_overrides.save_override(
            "movie_tmdb_603", "Intro", per_show_overrides.MODE_AUTO
        )
        files = [
            os.path.basename(p) for p in per_show_overrides.stored_override_files()
        ]
        self.assertEqual(files, ["movie_tmdb_603.json", "tv_tmdb_1396.json"])

    def test_path_traversal_keys_are_refused(self):
        self.assertFalse(
            per_show_overrides.save_override(
                "../evil", "Intro", per_show_overrides.MODE_AUTO
            )
        )
        self.assertEqual(per_show_overrides.stored_override_files(), [])

    def test_invalid_mode_is_refused(self):
        self.assertFalse(
            per_show_overrides.save_override("tv_tmdb_1396", "Intro", "maybe")
        )
        self.assertEqual(per_show_overrides.stored_override_files(), [])

    def test_clear_all_removes_every_file(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO
        )
        per_show_overrides.save_override(
            "movie_tmdb_603", "Intro", per_show_overrides.MODE_DECLINED
        )
        self.assertEqual(per_show_overrides.clear_all_overrides(), 2)
        self.assertEqual(per_show_overrides.stored_override_files(), [])
        self.assertIsNone(per_show_overrides.lookup_override("tv_tmdb_1396", "Intro"))
        self.assertEqual(per_show_overrides.clear_all_overrides(), 0)

    def test_list_title_entries_auto_only_and_sorted(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
        )
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Recap", per_show_overrides.MODE_AUTO, title="Friends"
        )
        per_show_overrides.save_override(
            "movie_tmdb_603", "Credits", per_show_overrides.MODE_DECLINED, title="The Matrix"
        )
        per_show_overrides.save_override(
            "movie_tmdb_11", "Intro", per_show_overrides.MODE_AUTO, title="Star Wars"
        )

        entries = per_show_overrides.list_title_entries(auto_only=True)
        self.assertEqual([e["title"] for e in entries], ["Friends", "Star Wars"])
        self.assertEqual(entries[0]["auto_labels"], ["intro", "recap"])
        self.assertEqual(entries[0]["key"], "tv_tmdb_1396")

        all_entries = per_show_overrides.list_title_entries(auto_only=False)
        self.assertEqual(
            [e["title"] for e in all_entries],
            ["Friends", "Star Wars", "The Matrix"],
        )

    def test_list_falls_back_to_id_when_title_missing(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO
        )
        entries = per_show_overrides.list_title_entries()
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "TV · TMDB 1396")

    def test_delete_override_removes_one_title(self):
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
        )
        per_show_overrides.save_override(
            "movie_tmdb_11", "Intro", per_show_overrides.MODE_AUTO, title="Star Wars"
        )
        self.assertTrue(per_show_overrides.delete_override("tv_tmdb_1396"))
        self.assertIsNone(per_show_overrides.lookup_override("tv_tmdb_1396", "Intro"))
        self.assertEqual(
            per_show_overrides.lookup_override("movie_tmdb_11", "Intro"),
            per_show_overrides.MODE_AUTO,
        )
        self.assertFalse(per_show_overrides.delete_override("tv_tmdb_1396"))
        self.assertFalse(per_show_overrides.delete_override("../evil"))


class ManageTitleAutoskipUiTests(_ProfileTempDir):
    def test_title_entry_row(self):
        from per_show_overrides_ui import title_entry_row

        row = title_entry_row({"title": "Friends", "auto_labels": ["intro", "recap"]})
        self.assertEqual(row, ("Friends", "Intro, Recap"))

    def test_manage_modal_deletes_selected_title_and_loops(self):
        import per_show_overrides_ui

        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
        )
        per_show_overrides.save_override(
            "movie_tmdb_11", "Intro", per_show_overrides.MODE_AUTO, title="Star Wars"
        )

        # First open: pick Friends (index 0), confirm delete.
        # Second open: only Star Wars left — cancel/close.
        with patch("skippy_panel_ui.show_panel_list_pick", side_effect=[0, -1]) as pick, patch(
            "skippy_panel_ui.show_panel_yesno", return_value=True
        ):
            with patch.object(per_show_overrides_ui, "notify_skippy") as notify:
                per_show_overrides_ui.show_manage_title_autoskip_modal()

        self.assertIsNone(per_show_overrides.lookup_override("tv_tmdb_1396", "Intro"))
        self.assertEqual(
            per_show_overrides.lookup_override("movie_tmdb_11", "Intro"),
            per_show_overrides.MODE_AUTO,
        )
        self.assertEqual(pick.call_count, 2)
        notify.assert_called()

    def test_manage_modal_rows_have_the_title_at_the_left_and_its_types_at_the_right(self):
        import per_show_overrides_ui

        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
        )
        per_show_overrides.save_override(
            "tv_tmdb_1396", "Recap", per_show_overrides.MODE_AUTO, title="Friends"
        )
        with patch("skippy_panel_ui.show_panel_list_pick", return_value=-1) as pick:
            per_show_overrides_ui.show_manage_title_autoskip_modal()
        heading, options = pick.call_args[0][:2]
        self.assertEqual(options, [("Friends", "Intro, Recap")])
        self.assertEqual(pick.call_args.kwargs["cancel_label"], "Close")
        self.assertTrue(pick.call_args.kwargs["subtitle"])
        self.assertEqual(
            per_show_overrides_ui.title_entry_row({"key": "k", "auto_labels": []}), ("k", "")
        )

    def test_manage_modal_empty_shows_ok(self):
        import per_show_overrides_ui

        with patch("skippy_panel_ui.show_panel_message") as message, patch(
            "skippy_panel_ui.show_panel_list_pick"
        ) as pick:
            per_show_overrides_ui.show_manage_title_autoskip_modal()
        message.assert_called_once()
        self.assertIn("No titles", message.call_args[0][1])
        pick.assert_not_called()

    def test_manage_modal_cancel_delete_keeps_entry(self):
        import per_show_overrides_ui

        per_show_overrides.save_override(
            "tv_tmdb_1396", "Intro", per_show_overrides.MODE_AUTO, title="Friends"
        )
        with patch("skippy_panel_ui.show_panel_list_pick", side_effect=[0, -1]), patch(
            "skippy_panel_ui.show_panel_yesno", return_value=False
        ) as ask:
            per_show_overrides_ui.show_manage_title_autoskip_modal()
        self.assertEqual(ask.call_args[0][2:], ("Delete", "Cancel"))
        self.assertEqual(
            per_show_overrides.lookup_override("tv_tmdb_1396", "Intro"),
            per_show_overrides.MODE_AUTO,
        )


class GlobalAutoskipIntactTests(unittest.TestCase):
    def test_per_title_only_upgrades_ask(self):
        from service_loop_per_show import apply_per_show_override

        monitor = MagicMock()
        addon = MagicMock()
        with patch(
            "service_loop_per_show.per_show_override_enabled", return_value=True
        ), patch("service_loop_per_show.playback_override_identity", return_value=(None, "")):
            self.assertEqual(
                apply_per_show_override(monitor, addon, "/v.mkv", "intro", "auto"),
                "auto",
            )
            self.assertEqual(
                apply_per_show_override(monitor, addon, "/v.mkv", "credits", "never"),
                "never",
            )

    def test_global_always_skip_unaffected_when_per_title_enabled(self):
        """Catalog Always skip is decided before per-title; no override must not demote it."""
        import settings_utils
        from segment_types import seeded_builtin_types, set_catalog_for_tests, set_skip_mode

        settings_utils.invalidate_settings_cache()
        types = seeded_builtin_types()
        set_skip_mode(types, "intro", "auto")
        set_skip_mode(types, "recap", "ask")
        set_skip_mode(types, "credits", "never")
        set_catalog_for_tests(types)
        try:
            self.assertEqual(settings_utils.get_user_skip_mode("intro"), "auto")
            self.assertEqual(settings_utils.get_user_skip_mode("recap"), "ask")
            self.assertEqual(settings_utils.get_user_skip_mode("credits"), "never")
        finally:
            set_catalog_for_tests(None)


if __name__ == "__main__":
    unittest.main()
