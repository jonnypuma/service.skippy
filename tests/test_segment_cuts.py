# -*- coding: utf-8 -*-
"""Finding the cut near a time: the arithmetic on ffmpeg's numbers, and one search with a made-up ffmpeg."""

import math
import os
import tempfile
import unittest
from array import array
from unittest.mock import patch

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import segment_cuts as cuts  # noqa: E402

HD = "  Stream #0:0: Video: h264 (High), yuv420p(tv, bt709, progressive), 1920x1080, 24 fps\n"
DV5 = ("  Stream #0:0: Video: hevc (Main 10), yuv420p10le(pc), 3840x2160, 24 fps\n"
       "      DOVI configuration record: version: 1.0, profile: 5, level: 6, rpu flag: 1, el flag: 0, bl flag: 1, compatibility id: 0\n")
HDR = "  Stream #0:0: Video: hevc (Main 10), yuv420p10le(tv, bt2020nc/bt2020/smpte2084), 3840x2160, 24 fps\n"


def frames(*rows, start=0.0, step=0.04):
    """(average, change) or an average alone, one per picture."""
    out = []
    for i, row in enumerate(rows):
        average, change = row if isinstance(row, tuple) else (row, 0.2)
        out.append(cuts.Frame(start + i * step, average, average, average, change))
    return out


def printed(rows, first=0.0, step=0.04):
    """What ffmpeg writes for these (average, change)."""
    out = ""
    for i, (average, change) in enumerate(rows):
        out += "[Parsed_metadata_3 @ 0x1] frame:%d    pts:%d    pts_time:%.3f\n" % (i, i, first + i * step)
        for key, value in (("YMIN", 16), ("YAVG", average), ("YHIGH", average), ("YMAX", average), ("YDIF", change)):
            out += "[Parsed_metadata_3 @ 0x1] lavfi.signalstats.%s=%g\n" % (key, value)
    return out


def sound(*pieces):
    """(seconds, loudness 0..1) pieces of a tone as 16-bit samples."""
    data = array("h")
    for seconds, volume in pieces:
        data.extend(int(30000 * volume * math.sin(i * 0.7)) for i in range(int(seconds * cuts.RATE)))
    return data.tobytes()


class NumbersTests(unittest.TestCase):
    def test_the_header_tells_the_level_of_black_and_the_kind_of_picture(self):
        self.assertEqual(cuts.parse_header(HD), (16, False, False))
        self.assertEqual(cuts.parse_header(HDR), (16, True, False))
        self.assertEqual(cuts.parse_header(DV5), (0, True, True))
        self.assertEqual(cuts.parse_header(""), (16, False, False))

    def test_the_pictures_get_the_time_of_the_film(self):
        got = cuts.parse_frames(HD + printed([(80, 0), (16, 64)]), 100.0)
        self.assertEqual([(round(f.time, 3), f.average, f.change) for f in got], [(100.0, 80.0, 0.0), (100.04, 16.0, 64.0)])

    def test_a_picture_without_numbers_is_left_out(self):
        self.assertEqual(cuts.parse_frames("frame:0 pts:0 pts_time:0\n", 0), [])

    def test_loudness_in_steps_of_a_twentieth_of_a_second(self):
        levels = cuts.loudness(sound((0.5, 0.5), (0.5, 0.0)))
        self.assertEqual(len(levels), 20)
        self.assertAlmostEqual(levels[0], -9.8, delta=0.5)
        self.assertEqual(levels[-1], -99.0)
        self.assertEqual(cuts.loudness(b""), [])
        self.assertEqual(cuts.loudness(b"\x01"), [])

    def test_quiet_is_a_dip_below_the_sound_around_it(self):
        self.assertEqual(cuts.quiet_stretches([-20.0] * 20 + [-49.0] * 10 + [-20.0] * 20, 50.0), [(51.0, 51.5)])
        self.assertEqual(cuts.quiet_stretches([-20.0] * 20 + [-30.0] * 10 + [-20.0] * 20, 0), [])  # only softer
        self.assertEqual(cuts.quiet_stretches([-20.0] * 20 + [-49.0] * 2 + [-20.0] * 20, 0), [])  # a tenth of a second
        self.assertEqual(cuts.quiet_stretches([-80.0] * 40, 0), [])  # a film without sound here
        self.assertEqual(cuts.quiet_stretches([], 0), [])

    def test_a_dip_at_the_end_counts(self):
        self.assertEqual(cuts.quiet_stretches([-20.0] * 20 + [-60.0] * 10, 0), [(1.0, 1.5)])

    def test_black_pictures(self):
        got = cuts.black_stretches(frames(80, 80, 16, 16, 17, 80), 16)
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in got], [(0.08, 0.2)])
        self.assertEqual(cuts.black_stretches(frames(80, 25, 30), 16), [])  # a dark scene is not black
        self.assertEqual(cuts.black_stretches(frames(16, 16), 0), [])  # for a film whose black is 0
        self.assertEqual(cuts.black_stretches([], 16), [])

    def test_black_with_a_title_in_it_is_not_black(self):
        self.assertEqual(cuts.black_stretches([cuts.Frame(0.0, 17.0, 17.0, 235.0, 0.0)], 16), [])

    def test_with_key_frames_only_black_ends_where_it_was_last_seen(self):
        self.assertEqual(cuts.black_stretches(frames(80, 16, 16, 80, step=2.0), 16, every_picture=False), [(2.0, 4.0)])

    def test_a_new_picture_is_a_jump_compared_with_the_others(self):
        self.assertEqual(cuts.picture_changes(frames((80, 0), (80, 1), (80, 40), (80, 1))), [(0.08, 40)])
        self.assertEqual(cuts.picture_changes(frames((80, 0), *[(80, 9)] * 6)), [])  # a wild scene all through


class SpotTests(unittest.TestCase):
    def test_black_and_quiet_together(self):
        spot, = cuts.find_spots([(10.0, 10.6)], [(10.1, 10.7)], [], "start")
        self.assertEqual((spot.kind, spot.first, spot.last), ("both", 10.0, 10.6))
        self.assertAlmostEqual(spot.time, 10.35)

    def test_a_long_black_break_is_entered_by_half_a_second_only(self):
        for edge, expected in (("start", 90.5), ("end", 92.5), ("split", 91.5)):
            self.assertAlmostEqual(cuts.find_spots([(90.0, 93.0)], [], [], edge)[0].time, expected)

    def test_quiet_counts_only_where_the_picture_changes_most(self):
        self.assertEqual(cuts.find_spots([], [(20.0, 20.5)], [], "start"), [])
        self.assertEqual(cuts.find_spots([], [(20.0, 20.5)], [(25.0, 50)], "start"), [])
        self.assertEqual(cuts.find_spots([], [(20.0, 20.2)], [(20.1, 50)], "start"), [])  # a pause between words
        self.assertEqual(cuts.find_spots([], [(20.0, 20.5)], [(20.1, 7), (20.3, 60)], "start"), [("quiet", 20.3, 20.3, 20.3)])

    def test_quiet_at_a_black_break_is_not_offered_twice(self):
        self.assertEqual(len(cuts.find_spots([(10.0, 10.6)], [(10.1, 10.9)], [(10.6, 60)], "start")), 1)


class ChooseTests(unittest.TestCase):
    def spot(self, kind, at, wide=0.0):
        return cuts.Spot(kind, at - wide, at + wide, at)

    def test_nothing_near_enough(self):
        self.assertIsNone(cuts.choose([], 50))
        self.assertIsNone(cuts.choose([self.spot("both", 55.5)], 50))
        self.assertIsNone(cuts.choose([self.spot("quiet", 53.5)], 50))
        self.assertIsNotNone(cuts.choose([self.spot("both", 54.5)], 50))

    def test_no_offer_when_the_time_is_on_a_cut_already(self):
        self.assertIsNone(cuts.choose([self.spot("both", 50.1)], 50))
        self.assertIsNone(cuts.choose([self.spot("black", 51, 1.5), self.spot("both", 48)], 50))

    def test_a_better_one_wins_over_a_slightly_nearer_one(self):
        both, quiet = self.spot("both", 52.0), self.spot("quiet", 49.0)
        self.assertIs(cuts.choose([quiet, both], 50), both)
        self.assertIs(cuts.choose([self.spot("quiet", 49.7), self.spot("both", 54.0)], 50).kind, "quiet")

    def test_a_start_stays_before_its_end(self):
        self.assertIsNone(cuts.choose([self.spot("both", 52)], 50, 0.0, 51.5))
        self.assertIsNone(cuts.choose([self.spot("both", 48)], 50, 49.0, None))

    def test_which_dips_of_a_4k_film_are_read_picture_by_picture(self):
        self.assertEqual(cuts.close_stretches([(10.0, 10.5)], 12), [(9.6, 10.9)])
        first, last = cuts.close_stretches([(10.0, 16.0)], 9)[0]  # a long one: the end that is nearer
        self.assertAlmostEqual(first, 9.6)
        self.assertAlmostEqual(last, 12.0)
        self.assertEqual(cuts.close_stretches([(1.0, 1.5)], 12), [])
        self.assertEqual(cuts.close_stretches([(9, 9.3), (10, 10.3), (11, 11.3), (12, 12.3)], 10), [])  # pauses in talk
        self.assertEqual(len(cuts.close_stretches([(9, 9.3), (10, 10.3), (11, 11.3)], 10)), 2)


class CommandTests(unittest.TestCase):
    def test_sound_numbers_and_pictures_in_one_reading(self):
        cmd = cuts.command("ff", "http://127.0.0.1:1/x", 44.0, 12.0, False, "/tmp/p", "9_a")
        text = " ".join(cmd)
        self.assertLess(cmd.index("-ss"), cmd.index("-i"))
        self.assertNotIn("-skip_frame", cmd)
        for part in ("-map 0:a:0", "aresample=8000:async=1:first_pts=0", "signalstats,metadata=print", "select=not(mod(n\\,12))"):
            self.assertIn(part, text)
        self.assertTrue(cmd[-1].endswith("9_a%d.jpg"))

    def test_key_frames_only_for_a_4k_film_and_no_pictures_without_a_folder(self):
        cmd = cuts.command("ff", "x.mkv", 0, 12, True, sound=False)
        self.assertEqual(cmd[cmd.index("-skip_frame") + 1], "nokey")
        self.assertNotIn("0:a:0", cmd)
        self.assertNotIn("image2", cmd)

    def test_no_ffmpeg_on_this_device(self):
        with patch("segment_cuts.shutil.which", return_value=None), patch("xbmcaddon.Addon", side_effect=RuntimeError("not installed")):
            self.assertEqual(cuts.find_ffmpeg(), "")
            self.assertIsNone(cuts.search("/videos/a.mkv", 50.0))

    def test_the_add_on_of_coreelec_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, "bin"))
            program = os.path.join(folder, "bin", "ffmpeg")
            with open(program, "w") as handle:
                handle.write("x")
            os.chmod(program, 0o755)
            with patch("xbmcaddon.Addon") as addon:
                addon.return_value.getAddonInfo.return_value = folder
                self.assertEqual(cuts.find_ffmpeg(), program)
                addon.assert_called_with("tools.ffmpeg-tools")


class SearchTests(unittest.TestCase):
    """``_run`` gives what ffmpeg would have printed; the rest is the real search."""

    def setUp(self):
        self.calls = []
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def search(self, answers, wanted, **more):
        answers = list(answers)

        def run(cmd, limit, cancelled):
            self.calls.append(cmd)
            if "image2" in cmd:  # the pictures ffmpeg writes
                for i in range(30):
                    open(cmd[-1] % i, "wb").close()
            return answers.pop(0) if answers else (b"", "")

        with patch("segment_cuts._run", side_effect=run):
            return cuts.search("/videos/a.mkv", wanted, ffmpeg="ff", folder=self.folder, **more)

    def film(self, black=None, quiet=None, jump=None, seconds=12.0, step=0.04):
        """A 1080p stretch: grey pictures; ``black`` (from, to), ``quiet`` (from, to), ``jump`` = a new picture there."""
        rows = []
        for i in range(int(seconds / step)):
            at = i * step
            dark = black and black[0] <= at < black[1]
            rows.append((16 if dark else 90, 50 if jump and abs(at - jump) < step / 2 else 0.3))
        a, b = quiet or (0, 0)
        return sound((a, 0.3), (b - a, 0.001), (seconds - b, 0.3)), HD + printed(rows, step=step)

    def test_black_and_quiet_before_the_time(self):
        cut = self.search([self.film(black=(4.6, 5.0), quiet=(4.5, 5.1))], 46.0)
        self.assertEqual(cut.kind, "both")
        self.assertAlmostEqual(cut.time, 44.8, delta=0.06)
        self.assertTrue(os.path.isfile(cut.before))
        self.assertEqual(cut.after, "")  # a black picture has none
        self.assertEqual(len(self.calls), 1)
        self.assertIn("40.000", self.calls[0])

    def test_quiet_where_the_picture_changes_shows_both_sides(self):
        cut = self.search([self.film(quiet=(7.0, 7.5), jump=7.2)], 46.0)
        self.assertEqual((cut.kind, cut.time), ("quiet", 47.2))
        self.assertTrue(cut.before and cut.after and cut.before != cut.after)

    def test_nothing_there(self):
        self.assertIsNone(self.search([self.film()], 46.0))

    def test_at_the_start_and_the_end_of_the_file(self):
        self.assertIsNone(self.search([self.film(seconds=8)], 2.0, duration=5.0))
        cmd = self.calls[0]
        self.assertEqual((cmd[cmd.index("-ss") + 1], cmd[cmd.index("-t") + 1]), ("0.000", "5.000"))
        self.assertIsNone(self.search([], 90.0, duration=80.0))
        self.assertEqual(len(self.calls), 1)

    def test_a_film_without_sound_is_read_again_without_it(self):
        _sound, text = self.film(black=(4.6, 5.0))
        cut = self.search([(b"", "Stream map '0:a:0' matches no streams."), (b"", text)], 46.0)
        self.assertEqual(cut.kind, "black")
        self.assertIn("0:a:0", self.calls[0])
        self.assertNotIn("0:a:0", self.calls[1])

    def test_4k_reads_every_picture_only_round_the_dip(self):
        loud, _text = self.film(quiet=(4.5, 5.0))
        keys = HDR + printed([(90, 5)] * 5, step=2.4)
        exact = HDR + printed([(90, 0.3)] * 8 + [(16, 50)] * 6 + [(90, 50)] + [(90, 0.3)] * 8, step=0.05)
        cut = self.search([(loud, keys), (b"", exact), (b"", ""), (b"", "")], 46.0, heavy=True)
        self.assertEqual(cut.kind, "both")
        self.assertIn("-skip_frame", self.calls[0])
        self.assertNotIn("-skip_frame", self.calls[1])
        self.assertAlmostEqual(cut.time, 44.65, delta=0.1)

    def test_4k_black_on_key_frames_needs_no_second_reading(self):
        keys = HDR + printed([(90, 5), (16, 70), (16, 0), (90, 70), (90, 5)], step=2.0)
        cut = self.search([(self.film()[0], keys)], 46.0, heavy=True, edge="start")
        self.assertEqual((cut.kind, cut.time), ("black", 42.5))

    def test_stopped_in_between(self):
        self.assertIsNone(self.search([self.film(black=(4.6, 5.0))], 46.0, cancelled=lambda: True))

    def test_streams_are_left_alone(self):
        with patch("segment_cuts._run") as run:
            for path in ("https://example.org/a.mkv", "plugin://x/y", "bluray://a", "/films/a.iso", ""):
                self.assertIsNone(cuts.search(path, 46.0, ffmpeg="ff"), path)
        run.assert_not_called()

    def test_only_its_own_pictures_are_removed(self):
        mine, other = "1797970197999_a0.jpg", "poster.jpg"
        for name in (mine, other):
            open(os.path.join(self.folder, name), "wb").close()
        cuts.clear_pictures(self.folder)
        self.assertEqual(os.listdir(self.folder), [other])
        cuts.clear_pictures(os.path.join(self.folder, "not there"))


class RunTests(unittest.TestCase):
    def test_a_program_is_stopped_when_nobody_waits_for_it(self):
        import sys
        import time

        began = time.time()
        cuts._run([sys.executable, "-c", "import time; time.sleep(90)"], 80, lambda: True)
        cuts._run([sys.executable, "-c", "import time; time.sleep(90)"], 0.2, lambda: False)
        self.assertLess(time.time() - began, 45)  # a busy PC starts a program slowly

    def test_what_it_prints_comes_back(self):
        import sys

        out, err = cuts._run([sys.executable, "-c", "import sys; sys.stdout.write('a'); sys.stderr.write('b')"], 90, lambda: False)
        self.assertEqual((out, err), (b"a", "b"))


if __name__ == "__main__":
    unittest.main()
