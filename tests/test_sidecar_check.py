# -*- coding: utf-8 -*-
"""Sidecar check: what is out of line, and changing times in the files without touching anything else."""

import json
import os
import struct
import unittest
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import segment_editor_parser
import sidecar_check as rules
import sidecar_files as files
import sidecar_pictures
from tests import fake_vfs


def episode(number, segments, duration=3000.0, season=1, show=1):
    return rules.Episode(1000 * season + number, "/tv/s%de%d.mkv" % (season, number), show, "Show", season, number, "Title", duration, segments)


def with_credits(starts, duration=3000.0, season=1):
    return [episode(n, [("main", 0.0, start), ("credits", start, duration)], duration, season) for n, start in enumerate(starts, 1)]


def with_intros(lengths):
    return [episode(n, [("intro", 60.0, 60.0 + length)]) for n, length in enumerate(lengths, 1)]


class RuleTests(unittest.TestCase):
    def judged(self, episodes):
        return [(f["episode"], f["fault"], f["sure"]) for f in rules.judge_show(episodes)]

    def test_a_season_that_agrees_has_no_findings(self):
        self.assertEqual(rules.judge_show(with_credits([2900, 2901, 2899, 2900, 2902, 2900])), [])

    def test_credits_far_too_early_are_sure_and_get_the_seasons_time(self):
        found = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))
        self.assertEqual([(f["episode"], f["fault"], f["sure"], f["seconds"]) for f in found], [(4, rules.EARLY, True, 500.0)])
        start, end = found[0]["usual"]
        self.assertEqual(end, 3000.0)
        self.assertGreaterEqual(start, 2900.0)  # rather a second of credits than a lost second of story
        self.assertLess(start, 2903.0)

    def test_the_length_of_the_file_does_not_matter_only_the_distance_from_its_end(self):
        episodes = [episode(n, [("credits", length - 100.0, float(length))], float(length)) for n, length in enumerate((2400, 2900, 3500, 2650, 3100, 2800), 1)]
        self.assertEqual(rules.judge_show(episodes), [])

    def test_a_smaller_difference_is_listed_but_not_sure(self):
        self.assertEqual(self.judged(with_credits([2900, 2901, 2899, 2810, 2902, 2900])), [(4, rules.EARLY, False)])
        # a season opener with a preview inside its credits, measured: 139 seconds more
        self.assertEqual(self.judged(with_credits([2761, 2900, 2901, 2899, 2902, 2900, 2900])), [(1, rules.EARLY, False)])
        self.assertEqual(self.judged(with_credits([2650, 2900, 2901, 2899, 2902, 2900, 2900])), [(1, rules.EARLY, True)])

    def test_two_peers_with_the_same_value_are_how_the_season_is_made(self):
        # two double episodes and the pilot with longer credits
        self.assertEqual(self.judged(with_credits([2700, 2700, 2701, 2900, 2901, 2899, 2902, 2900])), [])

    def test_a_season_that_agrees_on_nothing_is_never_sure(self):
        found = rules.judge_show(with_credits([2900, 2700, 2600, 2100, 2800, 2650, 2750]))
        self.assertEqual([f for f in found if f["sure"]], [])

    def test_too_few_episodes_to_know_what_is_usual(self):
        self.assertEqual(rules.judge_show(with_credits([2900, 2901, 2400, 2900])), [])

    def test_a_short_season_is_compared_with_the_whole_show(self):
        short = with_credits([2400, 2900], season=2)
        self.assertEqual([f["season"] for f in rules.judge_show(with_credits([2900, 2901, 2899, 2900, 2902]) + short)], [2])

    def test_late_credits_and_intros_are_never_sure(self):
        self.assertEqual(self.judged(with_credits([2800, 2801, 2799, 2950, 2802, 2800])), [(4, rules.LATE, False)])
        self.assertEqual(self.judged(with_intros([90, 91, 90, 89, 200, 90])), [(5, rules.LONG, False)])
        self.assertEqual(self.judged(with_intros([90, 91, 90, 89, 20, 90])), [(5, rules.SHORT, False)])

    def test_an_intro_of_minutes_is_listed_however_many_there_are(self):
        # Andor season 1 and Superjail!: marks that run on to the credits
        self.assertEqual(self.judged(with_intros([2524, 2271, 2722, 2660, 17, 17, 17, 14, 14])), [(n, rules.LONG, False) for n in (1, 2, 3, 4)])
        self.assertEqual({n for n, _fault, _sure in self.judged(with_intros([589, 642, 612, 644, 620, 622, 627, 29, 618]))}, {1, 2, 3, 4, 5, 6, 7, 9})  # not the right one
        self.assertEqual(self.judged(with_intros([2510])), [(1, rules.LONG, False)])  # nothing to compare it with
        self.assertEqual(self.judged(with_intros([180, 179, 178, 180, 177])), [])

    def test_a_long_intro_has_no_time_to_suggest(self):
        self.assertIsNone(rules.judge_show(with_intros([90, 91, 90, 89, 200, 90]))[0]["usual"])
        self.assertEqual(rules.judge_show(with_intros([90, 91, 90, 89, 20, 90]))[0]["usual"], [60.0, 150.0])

    def test_times_after_the_end_of_the_file(self):
        episodes = with_credits([2900, 2901, 2899, 2900, 2902]) + [episode(9, [("credits", 5800.0, 5900.0)])]
        found = rules.judge_show(episodes)
        self.assertEqual([(f["episode"], f["fault"], f["sure"]) for f in found], [(9, rules.PAST, False)])

    def test_kodi_does_not_know_the_length(self):
        episodes = with_credits([2900, 2901, 2899, 2900, 2902]) + [episode(9, [("credits", 100.0, 200.0)], 0.0)]
        self.assertEqual(rules.judge_show(episodes), [])

    def test_a_length_that_cannot_be_right_is_not_used(self):
        episodes = with_credits([2900, 2901, 2899, 2902, 2900, 2900])
        self.assertEqual(rules.judge_show(episodes + [episode(7, [("credits", 2900.0, 84000.0)], 84000.0)]), [])  # 23 hours
        double = episode(7, [("credits", 5000.0, 6000.0)], 6000.0)
        self.assertEqual(self.judged(episodes + [double]), [(7, rules.EARLY, True)])

    def test_never_sure_when_kodi_and_the_sidecar_do_not_agree_on_the_length_of_the_file(self):
        episodes = with_credits([2900, 2901, 2899, 2902, 2900, 2900])
        episodes.append(episode(7, [("main", 0.0, 2400.0), ("credits", 2400.0, 2500.0)]))  # right for the file it was made for
        found = rules.judge_show(episodes)
        self.assertEqual([(f["episode"], f["sure"], f["length_agrees"]) for f in found], [(7, False, False)])
        self.assertFalse(rules.with_opinion(found[0], "TheIntroDB", [(2901.0, 3000.0)])["sure"])

    def test_the_last_credits_and_the_first_intro_count(self):
        episodes = with_credits([2900, 2901, 2899, 2902, 2900])
        episodes.append(episode(6, [("credits", 40.0, 70.0), ("credits", 2900.0, 3000.0)]))
        self.assertEqual(rules.judge_show(episodes), [])

    def test_an_online_source_can_confirm_either_side(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2810, 2902, 2900]))[0]
        self.assertIsNone(rules.with_opinion(finding, "TheIntroDB", [(2812.0, 3000.0)]))
        self.assertTrue(rules.with_opinion(finding, "TheIntroDB", [(2905.0, 3000.0)])["sure"])
        neither = rules.with_opinion(finding, "TheIntroDB", [(2500.0, 3000.0)])
        self.assertFalse(neither["sure"])
        self.assertEqual(neither["online"], {"TheIntroDB": [[2500.0, 3000.0]]})
        self.assertFalse(finding["sure"])  # the finding itself is not changed

    def test_a_clearly_later_time_online_is_a_reason_to_look_first(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))[0]
        self.assertTrue(finding["sure"])
        self.assertFalse(rules.with_opinion(finding, "TheIntroDB", [(2930.0, 3000.0)])["sure"])
        self.assertTrue(rules.with_opinion(finding, "TheIntroDB", [(2700.0, 3000.0)])["sure"])  # earlier: no story is lost
        self.assertTrue(rules.with_opinion(finding, "TheIntroDB", [(2910.0, 2925.0), (2940.0, 3000.0)])["sure"])

    def test_a_time_online_before_the_sidecars_speaks_for_long_credits(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))[0]
        self.assertFalse(rules.with_opinion(finding, "TheIntroDB", [(2280.0, 3000.0)])["sure"])  # Downton Abbey 3x02
        self.assertTrue(rules.with_opinion(finding, "TheIntroDB", [(2280.0, 2300.0), (2905.0, 3000.0)])["sure"])

    def test_the_same_time_online_does_not_hide_one_that_is_minutes_off(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))[0]
        self.assertTrue(finding["sure"])
        agreed = rules.with_opinion(finding, "TheIntroDB", [(2401.0, 3000.0)])  # Arrow 3x09: wrong in both
        self.assertEqual((agreed["sure"], agreed["online"]), (False, {"TheIntroDB": [[2401.0, 3000.0]]}))
        self.assertTrue(rules.is_doubtful(agreed, [2401.0, 3000.0]))

    def test_which_ones_can_be_fixed(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))[0]
        both = ("TheIntroDB", "IntroDB.app")
        self.assertTrue(rules.can_be_fixed(finding, both))  # not asked yet
        self.assertFalse(rules.can_be_fixed(finding, ()))
        self.assertFalse(rules.can_be_fixed(dict(finding, sure=False), both))
        self.assertTrue(rules.can_be_fixed(dict(finding, online={"TheIntroDB": []}), both))
        self.assertFalse(rules.can_be_fixed(dict(finding, online={"TheIntroDB": [], "IntroDB.app": [[3500.0, 3600.0]]}), both))
        self.assertTrue(rules.can_be_fixed(dict(finding, online={"TheIntroDB": [], "IntroDB.app": [[2905.0, 3000.0]]}), both))

    def test_what_the_season_says_about_an_online_time(self):
        finding = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2900]))[0]
        for start, agrees, doubtful in ((2905.0, True, False), (2700.0, False, False), (2410.0, False, True), (2300.0, False, True), (2950.0, False, True)):
            self.assertEqual((rules.as_the_season(finding, [start, 3000.0]), rules.is_doubtful(finding, [start, 3000.0])), (agrees, doubtful), start)

    def test_order(self):
        found = rules.in_order(rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900, 2810, 2300])))
        self.assertEqual([(f["episode"], f["sure"]) for f in found], [(8, True), (4, True), (7, False)])

    def test_findings_can_be_saved(self):
        found = rules.judge_show(with_credits([2900, 2901, 2899, 2400, 2902, 2900]))
        self.assertEqual(json.loads(json.dumps(found)), found)


CHAPTERS = ('\ufeff<?xml version="1.0" encoding="UTF-8"?>\r\n<!-- made by hand -->\r\n<Chapters>\r\n  <EditionEntry>\r\n'
            '    <ChapterAtom>\r\n      <ChapterUID>123</ChapterUID>\r\n      <ChapterTimeStart>00:00:00.00</ChapterTimeStart>\r\n'
            '      <ChapterTimeEnd>00:40:00.47</ChapterTimeEnd>\r\n      <ChapterDisplay><ChapterString>Main</ChapterString><ChapterLanguage>eng</ChapterLanguage></ChapterDisplay>\r\n    </ChapterAtom>\r\n'
            '    <ChapterAtom>\r\n      <ChapterUID>456</ChapterUID>\r\n      <ChapterTimeStart>00:40:00.47</ChapterTimeStart>\r\n'
            '      <ChapterTimeEnd>00:50:00.000000000</ChapterTimeEnd>\r\n      <ChapterDisplay><ChapterString>Credits</ChapterString><ChapterLanguage>eng</ChapterLanguage></ChapterDisplay>\r\n    </ChapterAtom>\r\n'
            '  </EditionEntry>\r\n</Chapters>\r\n')
EDL = "0 2400.470 12\n2400.470 3000.000 8\n"


class ChangedTextTests(unittest.TestCase):
    old = (2400.47, 3000.0)

    def test_only_the_times_change_and_the_chapter_before_follows(self):
        fresh = files.changed_text(CHAPTERS, "xml", "credits", self.old, (2900.5, 3000.0))
        self.assertEqual(fresh, CHAPTERS.replace("00:40:00.47", "00:48:20.50"))

    def test_an_edl_file(self):
        self.assertEqual(files.changed_text(EDL, "edl", "credits", self.old, (2900.5, 3000.0)), "0 2900.500 12\n2900.500 3000.000 8\n")

    def test_a_time_that_only_differs_by_rounding_is_not_written(self):
        text = "0 2400.4704 12\n2400.4704 3000.904 8\n"
        self.assertEqual(files.changed_text(text, "edl", "credits", (2400.47, 3000.9), (2900.5, 3000.9)), "0 2900.500 12\n2900.500 3000.904 8\n")

    def test_the_number_of_decimals_stays(self):
        self.assertEqual(files._clock(3661.2345, "00:00:00.00"), "01:01:01.23")
        self.assertEqual(files._clock(3661.2345, "00:00:00.000"), "01:01:01.234")
        self.assertEqual(files._clock(3661.2345, "00:00:00.000000000"), "01:01:01.234000000")
        self.assertEqual(files._clock(59.999, "00:00:00.00"), "00:01:00.00")
        self.assertEqual(files._clock(59.999, "12.5"), "59.999")

    def test_other_times_than_expected_change_nothing(self):
        self.assertIsNone(files.changed_text(EDL, "edl", "credits", (2300.0, 3000.0), (2900.0, 3000.0)))
        self.assertIsNone(files.changed_text(EDL, "edl", "intro", self.old, (2900.0, 3000.0)))

    def test_a_segment_in_the_way(self):
        text = "0 100 12\n100 200 8\n200 260 12\n260 300 9\n"
        kinds = files._types()[1]
        self.assertEqual(kinds(8), "credits")
        with self.assertRaises(files.NotChanged):  # it would reach over the next two
            files.changed_text(text, "edl", "credits", (100.0, 200.0), (100.0, 290.0))
        with self.assertRaises(files.NotChanged):  # the one before would be gone
            files.changed_text(text, "edl", "credits", (100.0, 200.0), (0.2, 200.0))

    def test_the_one_after_follows_a_new_end(self):
        text = "60.000 80.000 4\n80.000 2000.000 12\n"
        kind = files._types()[1](4)
        fresh = files.changed_text(text, "edl", kind, (60.0, 80.0), (60.0, 150.0))
        self.assertEqual(fresh, "60.000 150.000 4\n150.000 2000.000 12\n")

    def test_credits_in_the_middle_move_to_the_end(self):
        # Gold Rush 7x17: what ran on after them ends where they start now; the one before them stays
        text = "0 2115.9 12\n2115.9 2130.3 8\n2130.3 2518.1 9\n"
        fresh = files.changed_text(text, "edl", "credits", (2115.9, 2130.3), (2500.4, 2518.0))
        self.assertEqual(fresh, "0 2115.9 12\n2500.400 2518.000 8\n2130.3 2500.400 9\n")
        # The Ranch 4x09: "credits" that are the intro
        text = "0 113.0 10\n113.0 180.6 5\n113.0 180.6 8\n180.6 2092.8 9\n"
        fresh = files.changed_text(text, "edl", "credits", (113.0, 180.6), (2006.0, 2092.8))
        self.assertEqual(fresh, "0 113.0 10\n113.0 180.6 5\n2006.000 2092.800 8\n180.6 2006.000 9\n")

    def test_no_move_to_the_end_when_there_is_no_room_for_it(self):
        old = (1857.6, 2313.4)
        with self.assertRaises(files.NotChanged):  # next to nothing would be left of the last one (Ahsoka 1x02)
            files.changed_text("0 1857.6 12\n1857.6 2313.4 8\n2311.9 2538.0 9\n", "edl", "credits", old, (2314.7, 2538.0))
        with self.assertRaises(files.NotChanged):  # the last one goes on after the credits
            files.changed_text("0 1857.6 12\n1857.6 2313.4 8\n2313.4 2538.0 9\n", "edl", "credits", old, (2400.0, 2500.0))
        with self.assertRaises(files.NotChanged):  # something else begins there
            files.changed_text("0 1857.6 12\n1857.6 2313.4 8\n2313.4 2410.0 9\n2410.0 2538.0 10\n", "edl", "credits", old, (2400.0, 2538.0))

    def test_a_segment_that_is_there_twice(self):
        text = "0 1951.0 12\n1951.0 2584.6 8\n1951.0 2584.6 8\n"  # Lost 4x04
        fresh = files.changed_text(text, "edl", "credits", (1951.0, 2584.6), (2551.0, 2584.6))
        self.assertEqual(fresh, "0 2551.000 12\n2551.000 2584.6 8\n2551.000 2584.6 8\n")
        self.assertEqual(files.changed_text(text, "edl", "credits", (1951.0, 2584.6), None), "0 1951.0 12\n")

    def test_the_same_segment_a_little_off_in_the_other_file(self):
        fresh = files.changed_text("0 2514.4697 12\n2514.4697 3134.4229 8\n", "edl", "credits", (2514.17, 3134.42), (3092.8, 3134.42))
        self.assertEqual(fresh, "0 3092.800 12\n3092.800 3134.4229 8\n")  # Damages 5x09
        text = "0 113.0 10\n113.0 170.2 8\n170.2 2092.8 12\n"  # The Ranch 4x09: 180.6 in the first file
        fresh = files.changed_text(text, "edl", "credits", (113.0, 180.6), (2006.0, 2092.8))
        self.assertEqual(fresh, "0 113.0 10\n2006.000 2092.800 8\n170.2 2006.000 12\n")

    def test_taking_a_segment_out(self):
        self.assertEqual(files.changed_text(EDL, "edl", "credits", self.old, None), "0 2400.470 12\n")
        fresh = files.changed_text(CHAPTERS, "xml", "credits", self.old, None)
        self.assertNotIn("456", fresh)
        self.assertIn("<ChapterUID>123</ChapterUID>", fresh)
        self.assertTrue(fresh.endswith("    </ChapterAtom>\r\n  </EditionEntry>\r\n</Chapters>\r\n"))

    def test_chapters_inside_chapters_are_left_alone(self):
        nested = CHAPTERS.replace("<ChapterUID>123</ChapterUID>", "<ChapterUID>123</ChapterUID><ChapterAtom><ChapterUID>9</ChapterUID></ChapterAtom>")
        with self.assertRaises(files.NotChanged):
            files.changed_text(nested, "xml", "credits", self.old, (2900.0, 3000.0))


class FileTests(unittest.TestCase):
    def setUp(self):
        self.vfs, self.folder = fake_vfs.install(self, files, segment_editor_parser)
        self.folder = self.folder.replace("\\", "/")
        self.video = self.folder + "/Show S01E01.mkv"

    def put(self, ending, text):
        path = self.folder + "/Show S01E01" + ending
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def raw(self, path):
        with open(path, "rb") as handle:
            return handle.read().decode("utf-8")

    def test_a_sidecar_without_its_video_is_not_read(self):
        self.put(".edl", EDL)
        self.assertEqual(files.read_segments(files.Folder(), self.video), [])
        self.put(".MKV", "video")  # Kodi's spelling can differ
        self.assertEqual(len(files.read_segments(files.Folder(), self.video)), 2)

    def test_reading(self):
        self.put(".mkv", "video")
        self.put("_chapters.xml", CHAPTERS)
        self.put(".edl", "1 2 8\n")
        self.assertEqual(files.read_segments(files.Folder(), self.video), [("main", 0.0, 2400.47), ("credits", 2400.47, 3000.0)])

    def test_a_broken_chapters_file_falls_back_to_the_edl(self):
        with open(self.folder + "/Show S01E01_chapters.xml", "wb") as handle:
            handle.write("\ufeffx".encode("utf-16"))
        self.put(".mkv", "video")
        self.put(".edl", EDL)
        self.assertEqual(len(files.read_segments(files.Folder(), self.video)), 2)

    def test_the_folder_is_listed_once_for_a_season_and_a_folders_chapters_xml_is_nobodys(self):
        with open(self.folder + "/chapters.xml", "w", encoding="utf-8") as handle:
            handle.write(CHAPTERS)
        listed = []
        real = self.vfs.listdir
        self.vfs.listdir = lambda path: (listed.append(path), real(path))[1]
        folder = files.Folder()
        for n in range(1, 9):
            with open(self.folder + "/Show S01E0%d.mkv" % n, "wb"):
                pass
        for n in range(1, 9):
            self.assertEqual(files.read_segments(folder, self.folder + "/Show S01E0%d.mkv" % n), [])
        self.assertEqual(listed, [self.folder])

    def test_the_hidden_folder(self):
        os.mkdir(self.folder + "/.chapters")
        fake_vfs.write(self.folder + "/.chapters/Show S01E01.edl", EDL)
        self.assertEqual([kind for _path, kind in files.Folder().sidecars(self.video)], ["edl"])

    def test_both_files_change_and_the_old_ones_are_kept(self):
        xml, edl = self.put("_chapters.xml", CHAPTERS), self.put(".edl", EDL)
        with patch("service_sidecar_probe_cache.request_sidecar_probe_invalidation") as told:
            self.assertEqual(files.retime(self.video, "credits", (2400.47, 3000.0), (2900.5, 3000.0)), 2)
        self.assertEqual(self.raw(xml), CHAPTERS.replace("00:40:00.47", "00:48:20.50"))
        self.assertEqual(self.raw(edl), "0 2900.500 12\n2900.500 3000.000 8\n")
        self.assertEqual((self.raw(xml + ".bck"), self.raw(edl + ".bck")), (CHAPTERS, EDL))
        told.assert_called_once_with(self.video)

    def test_no_copy_no_change(self):
        edl = self.put(".edl", EDL)
        self.vfs.copy = lambda src, dst: False
        with self.assertRaises(files.NotChanged):
            files.retime(self.video, "credits", (2400.47, 3000.0), (2900.5, 3000.0))
        self.assertEqual(self.raw(edl), EDL)

    def test_when_the_second_file_cannot_be_written_the_first_goes_back(self):
        xml, edl = self.put("_chapters.xml", CHAPTERS), self.put(".edl", EDL)
        self.vfs.fail_writes_to[edl] = 1
        with self.assertRaises(files.NotChanged):
            files.retime(self.video, "credits", (2400.47, 3000.0), (2900.5, 3000.0))
        self.assertEqual((self.raw(xml), self.raw(edl)), (CHAPTERS, EDL))

    def test_a_file_that_was_edited_since_is_left_alone(self):
        edl = self.put(".edl", "0 2890.000 12\n2890.000 3000.000 8\n")
        with self.assertRaises(files.NotChanged):
            files.retime(self.video, "credits", (2400.47, 3000.0), (2900.5, 3000.0))
        self.assertFalse(os.path.exists(edl + ".bck"))

    def test_what_can_have_a_sidecar(self):
        for path in ("plugin://x/y", "http://a/b.mkv", "/a/b.strm", "stack:///a/1.mkv , /a/2.mkv", ""):
            self.assertFalse(files.supported(path), path)
        self.assertTrue(files.supported("nfs://nas/tv/a.mkv"))


def bif(times, unit=1000):
    pictures = [b"\xff\xd8picture%d" % n for n in range(len(times))]
    head = files.Thumbnails.MAGIC + struct.pack("<III", 0, len(times), unit) + b"\0" * 44
    at, table = 64 + 8 * (len(times) + 1), b""
    for time, picture in zip(times, pictures):
        table += struct.pack("<II", time, at)
        at += len(picture)
    return head + table + struct.pack("<II", 0xFFFFFFFF, at) + b"".join(pictures)


class PictureTests(unittest.TestCase):
    def setUp(self):
        self.vfs, self.folder = fake_vfs.install(self, files)
        self.video = os.path.join(self.folder, "Show S01E01.mkv")

    def put(self, name, data):
        with open(os.path.join(self.folder, name), "wb") as handle:
            handle.write(data)

    def test_the_picture_before_and_after_a_time(self):
        self.put("Show S01E01-320.bif", bif([0, 10, 20, 30]))
        self.put("Show S01E011-640.bif", b"of another episode")
        pictures = sidecar_pictures.Pictures(self.video, os.path.join(self.folder, "out"))
        self.assertEqual(pictures.source, "bif")
        time, path = pictures.at(20.0)
        with open(path, "rb") as handle:
            self.assertEqual((time, handle.read()), (15.0, b"\xff\xd8picture1"))  # taken in the middle of 10 to 20
        self.assertEqual(pictures.at(20.0, True)[0], 25.0)
        self.assertEqual(pictures.at(26.0, True)[0], 35.0)
        self.assertEqual(pictures.at(99.0, True)[0], 35.0)
        self.assertIs(pictures.at(20.0), pictures.at(20.0))
        pictures.close()

    def test_a_broken_file_falls_back_to_the_video(self):
        self.put("Show S01E01-320.bif", b"\x89BIF nothing")
        with patch.object(sidecar_pictures.segment_cuts, "find_ffmpeg", return_value=""):
            pictures = sidecar_pictures.Pictures(self.video, os.path.join(self.folder, "out"))
        self.assertEqual((pictures.source, pictures.at(5.0)), ("", None))

    def test_a_picture_from_the_video(self):
        commands = []

        def run(cmd, limit, cancelled):
            commands.append(cmd)
            with open(cmd[-1], "wb") as handle:
                handle.write(b"jpeg")
            return b"", "[Parsed_showinfo_1] n: 0 pts: 1 pts_time:98.5 duration"

        with patch.object(sidecar_pictures.segment_cuts, "find_ffmpeg", return_value="ffmpeg"), patch.object(sidecar_pictures.segment_cuts, "_run", run):
            pictures = sidecar_pictures.Pictures(self.video, os.path.join(self.folder, "out"))
            self.assertEqual(pictures.source, "video")
            self.assertEqual(pictures.at(100.0)[0], 98.5)
            pictures.at(100.0, True)
        self.assertIn("-noaccurate_seek", commands[0])  # the key frame before the time, not one after it
        self.assertNotIn("-noaccurate_seek", commands[1])
        self.assertEqual([cmd[cmd.index("-ss") + 1] for cmd in commands], ["99.000", "101.000"])

    # -- are these the credits?

    POINTS = sidecar_pictures.SMALL[0] * sidecar_pictures.SMALL[1]

    def grey(self, ground, letters=0, rest=0):
        """A plain ground with so many points of letters, and ``rest`` points of a moving picture."""
        return (bytes([255 - ground]) * letters + bytes(n % 256 for n in range(rest)) + bytes([ground]) * self.POINTS)[:self.POINTS]

    def test_letters_on_a_plain_ground_are_credits(self):
        few, many = self.POINTS // 100, self.POINTS // 5
        self.assertTrue(sidecar_pictures.looks_like_credits(self.grey(6, few)))
        self.assertTrue(sidecar_pictures.looks_like_credits(self.grey(230, few)))  # dark letters on white
        self.assertFalse(sidecar_pictures.looks_like_credits(self.grey(6)))  # black
        self.assertFalse(sidecar_pictures.looks_like_credits(self.grey(6, many)))
        self.assertFalse(sidecar_pictures.looks_like_credits(self.grey(6, few, self.POINTS // 3)))  # a dark scene

    def test_dim_and_dense_credits(self):
        def grey(*parts):
            found = b"".join(bytes([level]) * int(share * self.POINTS) for level, share in parts)
            return bytes([6]) * (self.POINTS - len(found)) + found

        self.assertTrue(sidecar_pictures.looks_like_credits(grey((45, 0.0045), (75, 0.0007))))  # Westworld 3x08
        self.assertTrue(sidecar_pictures.looks_like_credits(grey((25, 0.013), (45, 0.024), (200, 0.103))))  # Spooks 10x04
        self.assertFalse(sidecar_pictures.looks_like_credits(grey((45, 0.0002))))  # as good as black

    def against(self, greys, new=48.0, ffmpeg="ffmpeg"):
        self.put("Show S01E01-320.bif", bif([0, 10, 20, 30, 40, 50]))
        asked = []

        def run(cmd, limit, cancelled):
            asked.append(cmd[cmd.index("-i") + 1])
            return greys.pop(0), ""

        with patch.object(sidecar_pictures.segment_cuts, "find_ffmpeg", return_value=ffmpeg), patch.object(sidecar_pictures.segment_cuts, "_run", run):
            pictures = sidecar_pictures.Pictures(self.video, os.path.join(self.folder, "out"))
            return pictures.against(12.0, new), len(set(asked))

    def test_credits_are_seen_twice(self):
        credits, scene = self.grey(6, self.POINTS // 100), self.grey(6, 0, self.POINTS // 2)
        self.assertEqual(self.against([credits, credits]), ("credits", 2))
        self.assertEqual(self.against([credits, scene]), ("", 2))
        self.assertEqual(self.against([scene]), ("", 1))

    def test_a_new_time_after_the_end_of_the_video(self):
        scene = self.grey(6, 0, self.POINTS // 2)
        self.assertEqual(self.against([scene], new=300.0), ("end", 1))
        self.assertEqual(self.against([scene], new=59.0), ("", 1))

    def test_what_cannot_be_seen_is_not_known(self):
        self.assertEqual(self.against([b""]), (None, 1))
        self.assertEqual(self.against([], ffmpeg=""), ("", 0))  # this device cannot look: the times decide


if __name__ == "__main__":
    unittest.main()
