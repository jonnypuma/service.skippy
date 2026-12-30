# -*- coding: utf-8 -*-
"""Sidecar check: the job in the service, and its windows."""

import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree

from tests.kodi_stubs import install_kodi_stubs

install_kodi_stubs()

import sidecar_check as rules
import sidecar_check_job as job
import sidecar_check_ui as ui
import sidecar_files
import skippy_panel_ui as panel

ANISKIP_LAST = ("TheIntroDB", "IntroDB.app", "AniSkip")

class Home:
    def __init__(self):
        self.properties = {}

    def getProperty(self, name):
        return self.properties.get(name, "")

    def setProperty(self, name, value):
        self.properties[name] = value

    def clearProperty(self, name):
        self.properties.pop(name, None)


class Monitor:
    def __init__(self, waits=10 ** 6):
        self.waits = waits

    def abortRequested(self):
        return self.waits <= 0

    def waitForAbort(self, _seconds):
        self.waits -= 1
        return self.waits <= 0


SHOWS = [{"tvshowid": 1, "title": "One", "episode": 14, "lastplayed": "2026-01-01"},
         {"tvshowid": 2, "title": "Two", "episode": 6, "lastplayed": "2026-05-01"},
         {"tvshowid": 3, "title": "Three", "episode": 0, "lastplayed": ""}]


def library(show, count, odd=()):
    """Episodes of 3000 seconds; the credits begin at 2900, in the ``odd`` ones at 2000."""
    rows, segments = [], {}
    for n in range(1, count + 1):
        path = "/tv/%d/e%d.mkv" % (show, n)
        rows.append({"episodeid": show * 100 + n, "file": path, "season": 1, "episode": n, "title": "T%d" % n, "showtitle": {1: "One", 2: "Two"}[show],
                     "streamdetails": {"video": [{"duration": 3000}]}})
        start = 2000.0 if n in odd else 2900.0 + n % 3
        segments[path] = [("credits", start, 3000.0)]
    return rows, segments


class JobCase(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="skippy-check-")
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.home = Home()
        self.rows, self.segments = {}, {}
        for show, count, odd in ((1, 7, (3,)), (2, 6, (5,))):
            self.rows[show], segments = library(show, count, odd)
            self.segments.update(segments)
        self.asked, self.online = [], False
        self.exports, self.answers = [], {}
        self.order = ("TheIntroDB", "IntroDB.app")
        self.looked, self.pictures = [], {}
        self.fetches, self.export = [], "the open data"
        self.plays = [False]
        self.calls = []
        for target, name, value in (
            (job, "profile_path", lambda name: os.path.join(self.folder, name)),
            (job, "_home", lambda: self.home),
            (job, "_rpc", self.rpc),
            (job, "get_addon", MagicMock()),
            (job, "get_localized", lambda _addon, _id, default, *args: default % args if args else default),
            (job, "addon_get_bool", lambda *_a: self.online),
            (job, "notify_skippy", MagicMock()),
            (job, "ask_source", self.ask),
            (job, "pictures_against", self.look),
            (job, "ASK_GAP", 0.0),
            (job, "tv_source_order", lambda _addon: self.order),
            (job.introdb_export, "fetch", lambda: self.fetches.append(1) or self.export),
            (job.files, "read_segments", lambda _folder, path: self.segments[path]),
            (job.Job, "_plays", lambda _self: self.plays.pop(0) if len(self.plays) > 1 else self.plays[0]),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def rpc(self, method, params):
        self.calls.append((method, params.get("tvshowid")))
        if method == "VideoLibrary.GetTVShows":
            self.assertEqual(params["sort"], {"method": "lastplayed", "order": "descending"})
            return {"tvshows": sorted(({k: row[k] for k in ("tvshowid", "title", "episode")} for row in SHOWS), key=lambda row: [2, 1, 3].index(row["tvshowid"]))}
        if method == "VideoLibrary.GetTVShowDetails":
            return {"tvshowdetails": next(dict(row) for row in SHOWS if row["tvshowid"] == params["tvshowid"])}
        rows = self.rows.get(params["tvshowid"], []) if "tvshowid" in params else [row for rows in self.rows.values() for row in rows]
        if "limits" in params:
            self.calls.pop()
            return {"limits": {"start": 0, "end": 1, "total": len(rows)}}
        return {"episodes": rows}

    def ask(self, name, finding, export=None):
        self.asked.append((name, finding["episode"]))
        self.exports.append(export)
        return self.answers.get(name, lambda _finding: [])(finding)

    def look(self, finding, _start, cancelled):
        self.looked.append(finding["file"])
        seen = self.pictures.get(finding["file"], [""])
        return seen.pop(0) if len(seen) > 1 else seen[0]

    def run_job(self, monitor=None, **what):
        work = job.Job(monitor or Monitor(), what)
        work.run()  # on this thread
        return work

    def found(self):
        return [(f["show"], f["episode"]) for f in job.open_findings()]


class JobTests(JobCase):
    def test_a_full_check(self):
        work = self.run_job(do="start")
        self.assertEqual(sorted(self.found()), [("One", 3), ("Two", 5)])
        results = job.load_results()
        self.assertEqual((results["state"], results["total"], results["done"], results["shows_done"]), ("done", 13, 13, []))
        self.assertEqual((work.done, work.total), (13, 13))
        self.assertEqual(job.read_status(), {})  # nothing runs any more
        self.assertEqual([call[1] for call in self.calls], [None, 2, 1, 3])  # watched last first
        self.assertEqual(job.notify_skippy.call_args[0][1], "Done: 2 to look at")
        self.assertEqual(self.asked, [])  # online lookup is off

    def test_the_counter_moves_during_a_show(self):
        said = []
        work = job.Job(Monitor(), {"do": "start", "shows": [1]})
        work.publish = lambda force=False: said.append((work.done, work.total))
        work.run()
        self.assertEqual(said[-8:], [(n, 7) for n in range(1, 8)] + [(7, 7)])  # Kodi's own number for this show is 14

    def test_a_single_show_leaves_the_rest_of_the_list(self):
        self.run_job(do="start")
        self.segments["/tv/1/e3.mkv"] = [("credits", 2901.0, 3000.0)]  # put right by hand
        self.run_job(do="start", shows=[1])
        self.assertEqual(self.found(), [("Two", 5)])
        results = job.load_results()
        self.assertEqual((results["last"], results["done"], results["state"]), ("One", 13, "done"))

    def test_specials_doubles_and_streams_are_left_out(self):
        rows = self.rows[1]
        rows += [dict(rows[0], episodeid=9), dict(rows[1], file="plugin://x", episodeid=10), dict(rows[2], season=0, file="/tv/1/s.mkv")]
        self.assertEqual(len(job.Job(Monitor(), {})._episodes(1)), 7)

    def test_the_length_of_a_file_with_two_episodes_is_not_used(self):
        # 2 Broke Girls 1x23-24: a file of 41:50 that Kodi has as 20:54, with a sidecar that is right
        rows = self.rows[1]
        rows.append(dict(rows[6], episodeid=108, episode=8))
        self.segments[rows[6]["file"]] = [("credits", 5800.0, 6000.0)]
        self.assertEqual([row["length"] for row in job.Job(Monitor(), {})._episodes(1)], [3000.0] * 6 + [0.0])
        self.run_job(do="start")
        self.assertEqual(sorted(self.found()), [("One", 3), ("Two", 5)])

    def test_stopped_and_continued(self):
        work = job.Job(Monitor(), {"do": "start"})
        real = work._one_show

        def one(show_id, readers):
            found = real(show_id, readers)
            work.stopped = True
            return found

        work._one_show = one
        work.run()
        results = job.load_results()
        self.assertEqual((results["state"], results["shows_done"], results["done"], results["total"]), ("open", [2], 6, 13))
        self.assertEqual(self.found(), [("Two", 5)])
        self.assertEqual(ui.status_line({}, results), "Stopped at 6 of 13 episodes")
        job.notify_skippy.assert_not_called()
        self.calls = []
        self.run_job(do="go_on")
        self.assertEqual([call[1] for call in self.calls], [None, 1, 3])  # not the one it had done
        self.assertEqual(job.load_results()["done"], 13)
        self.assertEqual(sorted(self.found()), [("One", 3), ("Two", 5)])

    def test_a_show_that_fails_does_not_end_the_check(self):
        self.segments.pop("/tv/2/e1.mkv")  # KeyError while reading
        self.run_job(do="start")
        self.assertEqual(self.found(), [("One", 3)])
        self.assertEqual(job.load_results()["state"], "done")

    def test_it_waits_while_something_plays(self):
        said = []
        work = job.Job(Monitor(), {"do": "start"})
        real = work.publish
        work.publish = lambda force=False: (said.append(work.paused), real(force))
        self.plays = [True, True, False]
        work.run()
        self.assertIn(True, said)
        self.assertEqual(len(self.found()), 2)

    def test_kodi_closes_while_it_waits(self):
        self.plays = [True]
        self.run_job(Monitor(waits=3), do="start")
        self.assertEqual(job.load_results()["state"], "open")
        self.assertEqual(self.found(), [])

    def test_a_source_is_asked_about_the_found_ones_only(self):
        self.online, self.order = True, ("TheIntroDB",)
        self.run_job(do="start")
        self.assertEqual(sorted(self.asked), [("TheIntroDB", 3), ("TheIntroDB", 5)])
        self.assertEqual(job.load_results()["asked"]["TheIntroDB"], 2)
        os.remove(os.path.join(self.folder, job.RESULTS_FILE))
        with patch.object(job, "ASK_PER_DAY", 1):
            self.run_job(do="start")
        self.assertEqual(len(self.asked), 3)

    def test_the_next_full_check_asks_about_the_others(self):
        self.online, self.order = True, ("TheIntroDB",)
        with patch.object(job, "ASK_PER_DAY", 1):
            self.run_job(do="start")
        self.assertEqual(self.asked, [("TheIntroDB", 5)])
        self.run_job(do="start")
        self.assertEqual(self.asked, [("TheIntroDB", 5), ("TheIntroDB", 3)])
        self.run_job(do="start")
        self.assertEqual(len(self.asked), 2)
        self.assertEqual([f["online"] for f in job.open_findings()], [{"TheIntroDB": []}] * 2)
        self.run_job(do="start", shows=[1])  # one show: the user wants to know now
        self.assertEqual(self.asked[2:], [("TheIntroDB", 3)])

    def test_an_old_answer_and_one_about_other_times_are_not_used_again(self):
        self.online, self.order = True, ("TheIntroDB",)
        self.run_job(do="start")
        self.segments["/tv/1/e3.mkv"] = [("credits", 1900.0, 3000.0)]
        self.run_job(do="start")
        self.assertEqual(self.asked[2:], [("TheIntroDB", 3)])
        with patch.object(job, "ANSWER_LASTS", 0.0):
            self.run_job(do="start")
        self.assertEqual(sorted(self.asked[3:]), [("TheIntroDB", 3), ("TheIntroDB", 5)])

    def test_when_a_source_confirms_the_sidecar_it_is_not_listed(self):
        self.online = True
        self.segments["/tv/1/e3.mkv"] = [("credits", 2810.0, 3000.0)]  # a minute and a half: it can well be right
        with patch.object(job, "ask_source", lambda _name, finding, *_a: [(finding["start"], finding["end"])]):
            self.run_job(do="start")
        self.assertEqual(self.found(), [("Two", 5)])  # a quarter of an hour: to be looked at, not to be fixed unseen
        self.assertEqual([(f["sure"], f["online"]) for f in job.open_findings()], [(False, {"TheIntroDB": [[2000.0, 3000.0]]})])
        self.run_job(do="start")  # with the answer of the last check
        self.assertEqual([(f["episode"], f["sure"]) for f in job.open_findings() if f["show"] == "Two"], [(5, False)])

    def test_those_it_was_not_asked_about_get_their_turn_at_the_end(self):
        self.online, self.order = True, ("TheIntroDB",)
        rests = [False, True]  # up for the first, resting at the second, back at the end
        with patch.object(job, "source_rests", lambda _name: bool(rests) and rests.pop(0)):
            self.run_job(do="start")
        self.assertEqual(self.asked, [("TheIntroDB", 5), ("TheIntroDB", 3)])
        self.assertEqual([f["online"] for f in job.open_findings()], [{"TheIntroDB": []}] * 2)
        self.assertEqual(job.load_results()["asked"]["TheIntroDB"], 2)

    def confirms(self, finding):
        return [(finding["start"], finding["end"])]

    def test_the_check_goes_through_the_sources_in_the_users_order(self):
        self.online, self.order = True, ("AniSkip", "IntroDB.app", "TheIntroDB")
        self.segments[self.ONE] = [("credits", 2810.0, 3000.0)]
        self.segments[self.TWO] = [("credits", 2811.0, 3000.0)]
        self.answers = {"IntroDB.app": lambda f: self.confirms(f) if f["show"] == "One" else [], "TheIntroDB": self.near(1.0)}
        self.run_job(do="start")
        self.assertEqual(self.found(), [("Two", 5)])  # the second source confirms the other one
        self.assertEqual([name for name, episode in self.asked if episode == 3], ["AniSkip", "IntroDB.app"])  # no further
        self.assertEqual([name for name, episode in self.asked if episode == 5], list(self.order))
        self.assertEqual({e for (name, _n), e in zip(self.asked, self.exports) if name == "IntroDB.app"}, {"the open data"})
        self.assertEqual(len(self.fetches), 1)
        self.assertEqual({k: v for k, v in job.load_results()["asked"].items() if k != "day"}, {"AniSkip": 2, "TheIntroDB": 1})
        self.assertTrue(job.open_findings()[0]["sure"])  # that one names the season's time too

    def test_the_first_with_a_time_decides(self):
        self.online = True
        self.segments[self.ONE] = [("credits", 2810.0, 3000.0)]
        self.answers = {"TheIntroDB": self.near(1.0), "IntroDB.app": self.confirms}
        self.run_job(do="start")
        self.assertIn(("One", 3), self.found())
        self.assertEqual({name for name, _episode in self.asked}, {"TheIntroDB"})

    def test_a_source_the_user_left_out_is_not_asked_by_the_check(self):
        self.online, self.order = True, ("IntroDB.app",)
        self.run_job(do="start")
        self.assertEqual({name for name, _episode in self.asked}, {"IntroDB.app"})
        self.online = False
        self.run_job(do="start")
        self.assertEqual(len(self.asked), 2)
        self.assertEqual([f.get("online") for f in job.open_findings()], [None, None])

    def test_a_source_without_an_answer_is_passed_over(self):
        self.online = True
        self.segments[self.ONE] = [("credits", 2810.0, 3000.0)]
        self.answers = {"TheIntroDB": lambda _finding: None, "IntroDB.app": self.confirms}
        self.run_job(do="start")
        self.assertNotIn(("One", 3), self.found())
        self.asked, self.export = [], None  # its open data does not come either
        self.run_job(do="start")
        self.assertIn(("One", 3), self.found())
        self.assertNotIn("IntroDB.app", [name for name, _episode in self.asked])

    def test_answers_of_the_last_check_are_kept_and_only_new_sources_asked(self):
        self.online, self.order = True, ("TheIntroDB",)
        self.run_job(do="start")
        self.asked, self.order = [], ("TheIntroDB", "AniSkip")
        self.run_job(do="start")
        self.assertEqual(sorted(self.asked), [("AniSkip", 3), ("AniSkip", 5)])

    def test_a_check_of_one_show_asks_about_that_show_only(self):
        self.run_job(do="start")
        self.online, self.order = True, ("TheIntroDB",)
        self.run_job(do="start", shows=[1])
        self.assertEqual(self.asked, [("TheIntroDB", 3)])

    def test_no_answer_is_no_opinion(self):
        self.online = True
        with patch.object(job, "ask_source", lambda *_a: None):
            self.run_job(do="start")
        self.assertEqual([f.get("online") for f in job.open_findings()], [None, None])

    def near(self, seconds):
        """An answer so many seconds from the season's time."""
        return lambda finding: [(finding["usual"][0] + seconds, finding["end"])]

    def fix(self, fail=""):
        """What is written: {episode's file: start}."""
        written = {}

        def retime(path, _kind, old, new):
            self.assertEqual(old, (2000.0, 3000.0))
            if fail and path.startswith(fail):
                raise sidecar_files.NotChanged("in the way")
            written[path] = new[0]

        with patch.object(job.files, "retime", retime):
            self.run_job(do="fix")
        return written

    def left(self):
        return [(f["show"], f["sure"]) for f in job.open_findings()]

    def said(self):
        return job.notify_skippy.call_args[0][1]

    def usual(self, episode):
        return next(f["usual"][0] for f in job.load_results()["findings"].values() if f["file"] == episode)

    ONE, TWO = "/tv/1/e3.mkv", "/tv/2/e5.mkv"

    def test_the_online_time_is_written_and_not_the_seasons(self):
        self.online, self.answers = True, {"TheIntroDB": self.near(-3.0)}
        self.run_job(do="start")
        wanted = {path: self.usual(path) - 3.0 for path in (self.ONE, self.TWO)}
        self.assertEqual(self.fix(), wanted)
        self.assertEqual((self.left(), self.looked, self.fetches), ([], [], []))  # the season agrees: no look, no other source
        self.assertEqual(self.said(), "2 of 2 sidecars fixed")
        self.assertEqual(job.load_results()["done"], 13)

    def test_without_a_time_online_nothing_is_written(self):
        self.run_job(do="start")
        self.online = True
        self.assertEqual(self.fix(), {})
        self.assertEqual(self.said(), "0 of 2 sidecars fixed. No online source has a time for 2.")
        self.assertEqual(self.left(), [("One", True), ("Two", True)])
        self.assertEqual(ui.fixable_ones(job.open_findings()), [])  # there is nothing to try again
        self.online = False
        self.run_job(do="start")
        self.assertEqual((self.fix(), ui.fixable_ones(job.open_findings())), ({}, []))  # lookup is off

    def test_the_next_source_is_for_what_the_first_does_not_have(self):
        self.answers = {"IntroDB.app": lambda f: self.near(4.0)(f) if f["show"] == "One" else [], "AniSkip": self.near(6.0)}
        self.run_job(do="start")
        self.online, self.order = True, ANISKIP_LAST
        wanted = {self.ONE: self.usual(self.ONE) + 4.0, self.TWO: self.usual(self.TWO) + 6.0}
        self.asked, self.exports = [], []
        self.assertEqual(self.fix(), wanted)
        self.assertEqual(self.asked, [("TheIntroDB", 3), ("IntroDB.app", 3), ("TheIntroDB", 5), ("IntroDB.app", 5), ("AniSkip", 5)])
        self.assertEqual(self.exports, [None, "the open data", None, "the open data", None])  # never its API
        self.assertEqual(len(self.fetches), 1)

    def test_the_users_first_choice_wins(self):
        self.online = True
        self.answers = {"TheIntroDB": self.near(1.0), "IntroDB.app": self.near(2.0), "AniSkip": self.near(3.0)}
        for order, seconds in ((("IntroDB.app", "TheIntroDB", "AniSkip"), 2.0), (("AniSkip", "IntroDB.app", "TheIntroDB"), 3.0)):
            self.order = order
            self.run_job(do="start", shows=[1])
            wanted = {self.ONE: self.usual(self.ONE) + seconds}
            self.assertEqual(self.fix(), wanted)

    def test_a_source_that_is_off_is_left_out(self):
        self.online, self.answers = True, {"AniSkip": self.near(0.0)}
        self.run_job(do="start")
        self.assertEqual(self.fix(), {})
        self.assertNotIn("AniSkip", [name for name, _episode in self.asked])

    def test_when_a_source_does_not_answer_no_later_one_takes_its_place(self):
        self.export, self.answers = None, {"AniSkip": self.near(0.0)}
        self.run_job(do="start")
        self.online, self.order = True, ANISKIP_LAST
        self.assertEqual(self.fix(), {})
        self.assertEqual((len(self.fetches), self.said()), (1, "0 of 2 sidecars fixed"))
        self.assertEqual(len(ui.fixable_ones(job.open_findings())), 2)  # can be tried again

    def test_an_online_time_away_from_the_season_is_looked_at_first(self):
        self.online, self.answers = True, {"TheIntroDB": self.near(-100.0)}
        self.run_job(do="start")
        self.pictures[self.ONE] = ["credits"]
        wanted = {self.TWO: self.usual(self.TWO) - 100.0}
        self.assertEqual(self.fix(), wanted)
        self.assertEqual(self.left(), [("One", False)])
        self.assertEqual(sorted(self.looked), [self.ONE, self.TWO])
        self.run_job(do="start")  # and the next check remembers it
        self.assertEqual(self.left(), [("Two", True), ("One", False)])

    def test_introhater_is_never_asked_about_many_episodes(self):
        """It blocks an address that looks up a few episodes each of many shows, for playback too."""
        self.online, self.answers = True, {"IntroHater": self.near(0.0)}
        for self.order in (("IntroHater",), ("IntroHater", "TheIntroDB", "IntroDB.app", "AniSkip")):
            for shows in ({}, {"shows": [1]}):
                self.run_job(do="start", **shows)
                self.assertEqual(self.fix(), {})
        self.assertIn("TheIntroDB", [name for name, _episode in self.asked])
        self.assertNotIn("IntroHater", [name for name, _episode in self.asked])
        self.assertEqual(job.sources_in_order()[0], "IntroHater")  # the window of one episode does ask it

    def test_the_sidecars_own_time_or_a_later_one_is_not_written_unseen(self):
        self.online = True
        for start in (2003.0, 1500.0, 2950.0):
            self.answers = {"IntroDB.app": lambda _finding, start=start: [(start, 3000.0)]}
            self.run_job(do="start")
            self.assertEqual((self.fix(), self.looked), ({}, []))
            self.assertEqual(self.left(), [("One", False), ("Two", False)])

    def test_a_file_that_cannot_be_changed_stays_listed(self):
        self.online, self.answers = True, {"TheIntroDB": self.near(0.0)}
        self.run_job(do="start")
        self.assertEqual(list(self.fix(fail="/tv/2")), [self.ONE])
        self.assertEqual((self.left(), self.said()), ([("Two", False)], "1 of 2 sidecars fixed"))

    def test_when_something_starts_to_play_it_looks_again_afterwards(self):
        self.online, self.answers = True, {"TheIntroDB": self.near(-100.0)}
        self.run_job(do="start", shows=[1])
        self.pictures[self.ONE] = [None, "end"]  # the first look was cut short
        self.plays = [False, False, True, True, False]
        self.assertEqual(self.fix(), {})
        self.assertEqual(len(self.looked), 2)

    def test_when_no_picture_comes_nothing_is_changed(self):
        self.online, self.answers = True, {"TheIntroDB": self.near(-100.0)}
        self.run_job(do="start", shows=[1])
        self.pictures[self.ONE] = [None]
        self.assertEqual(self.fix(), {})
        self.assertEqual((len(self.looked), self.left()), (1, [("One", False)]))
        self.run_job(do="start", shows=[1])  # the next check tries again
        self.assertEqual(self.left(), [("One", True)])

    def test_what_was_kept_is_not_listed_until_its_times_change(self):
        self.run_job(do="start")
        job.keep(next(f for f in job.open_findings() if f["show"] == "One"))
        self.assertEqual(self.found(), [("Two", 5)])
        self.run_job(do="start")
        self.assertEqual(self.found(), [("Two", 5)])
        self.segments["/tv/1/e3.mkv"] = [("credits", 1800.0, 3000.0)]
        self.run_job(do="start")
        self.assertEqual(sorted(self.found()), [("One", 3), ("Two", 5)])

    def test_orders(self):
        self.assertTrue(job.is_order("Other.sidecar_check"))
        started = []
        with patch.object(job, "_running", None), patch.object(job.Job, "start", lambda work: started.append(work)), \
                patch.object(job.Job, "is_alive", lambda work: work in started):
            job.take_order(Monitor(), json.dumps({"do": "start", "token": "1"}))
            self.assertEqual(self.home.properties[job.STATUS_PROPERTY + "_ack"], "1")
            self.assertEqual(job.read_status()["run"], job.CHECK)
            job.take_order(Monitor(), json.dumps({"do": "fix", "token": "2"}))
            self.assertEqual(len(started), 1)  # one at a time
            job.take_order(Monitor(), json.dumps({"do": "stop", "token": "3"}))
            self.assertTrue(started[0].stopped)
        job.take_order(Monitor(), "nonsense")

    def test_the_time_left(self):
        work = job.Job(Monitor(), {})
        work.total, work.done, work._first, work._worked, work._since = 1100, 200, 100, 120.0, job.time.time()
        self.assertEqual(work.minutes_left(), 18)
        work.done = 110
        self.assertIsNone(work.minutes_left())


def finding(**changes):
    out = {"id": 7, "file": "/tv/1/e3.mkv", "show_id": 1, "show": "One", "season": 1, "episode": 3, "title": "T3", "duration": 3000.0, "type": "credits",
           "fault": rules.EARLY, "seconds": 900.0, "start": 2000.0, "end": 3000.0, "sure": True, "usual": [2902.0, 3000.0]}
    out.update(changes)
    return out


class PanelFileTests(unittest.TestCase):
    def test_right_leads_from_a_long_list_to_the_buttons(self):
        skins = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "resources", "skins", "default")
        found = [os.path.join(skins, size, name) for size in ("720p", "1080i") for name in os.listdir(os.path.join(skins, size)) if name.startswith("SkippyPanel")]
        self.assertEqual(len(found), 10)
        for path in found:
            rows = next(node for node in ElementTree.parse(path).iter("control") if node.get("id") == "7050")
            self.assertEqual((rows.findtext("ondown"), rows.findtext("onright")), ("7090", "7090"), path)

    def test_the_window_sets_the_same_ways(self):
        controls = {number: MagicMock() for number in (panel.ID_LIST,) + tuple(panel.FOOTER_IDS)}
        window = MagicMock(_buttons=["Check", "Close"], _rows=[1], _ctrl=controls.get)
        panel.SkippyPanel._link_focus(window)
        first, second = controls[panel.FOOTER_IDS[0]], controls[panel.FOOTER_IDS[1]]
        rows = controls[panel.ID_LIST]
        rows.controlRight.assert_called_once_with(first)
        rows.controlDown.assert_called_once_with(first)
        first.controlUp.assert_called_once_with(rows)
        first.controlRight.assert_called_once_with(second)


class WindowTests(unittest.TestCase):
    def setUp(self):
        for target, name, value in (
            (ui, "get_addon", MagicMock()),
            (ui, "get_localized", lambda _addon, _id, default, *args: default % args if args else default),
            (ui, "_amount", lambda seconds: "%ds" % seconds),
            (ui, "tv_source_order", lambda _addon: ("TheIntroDB", "IntroDB.app", "IntroHater")),
            (ui.job, "sources_in_order", lambda: ["TheIntroDB", "IntroDB.app"] if self.online else []),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.online = True

    def test_the_list(self):
        late = finding(episode=4, fault=rules.LATE, sure=False, seconds=95.0)
        rows, behind = ui.list_rows([finding(), late])
        self.assertEqual([(r.label, r.label2, r.header) for r in rows], [
            ("Fix all almost certain ones", "1", False),
            ("Credits start too early (almost certain)", "", True), ("One 1x03", "900s", False),
            ("Credits start later than usual", "", True), ("One 1x04", "95s", False)])
        self.assertEqual(behind, [ui.FIX_ALL, None, finding(), None, late])
        self.assertTrue(rows[0].enabled)
        self.assertFalse(ui.list_rows([finding()], running=True)[0][0].enabled)
        self.assertFalse(ui.list_rows([late])[0][0].enabled)
        nowhere = finding(online={"TheIntroDB": [], "IntroDB.app": []})
        self.assertEqual([(r.label2, r.enabled) for r in ui.list_rows([nowhere])[0][:1]], [("0", False)])
        self.online = False
        self.assertEqual([(r.label2, r.enabled) for r in ui.list_rows([finding()])[0][:1]], [("lookup is off", False)])

    def test_an_empty_list(self):
        self.assertEqual([ui.list_rows([], running)[0][0].label for running in (False, True)], ["Nothing is out of line.", "Nothing found so far."])

    def test_a_very_long_list_ends_with_how_many_more(self):
        rows, behind = ui.list_rows([finding(episode=n) for n in range(ui.MAX_ROWS + 5)])
        self.assertEqual((rows[-1].label, rows[-1].enabled, behind[-1]), ("And 5 more", False, None))

    def test_the_place_in_the_list_is_kept(self):
        three = [finding(file="/%d" % n) for n in range(3)]
        behind = ui.list_rows(three)[1]
        self.assertEqual(ui._place_of(behind, rules.key_of(three[1]), 9), 3)
        self.assertEqual(ui._place_of(behind[:3], "gone", 4), 2)

    def test_the_line_under_the_heading(self):
        self.assertEqual(ui.status_line({"run": "check", "done": 10, "total": 90, "minutes": 5}, {}), "Checked 10 of 90 episodes · about 5 min left")
        self.assertEqual(ui.status_line({"run": "check", "done": 10, "total": 90, "paused": True, "minutes": 5}, {}), "Checked 10 of 90 episodes · waits until nothing plays")
        self.assertEqual(ui.status_line({"run": "fix", "done": 1, "total": 9}, {}), "Fixing: 1 of 9")
        self.assertEqual(ui.status_line({"run": "check", "done": 0, "total": 0}, {"last": "One"}), "")
        self.assertEqual(ui.status_line({}, {"state": "open", "done": 3, "total": 9}), "Stopped at 3 of 9 episodes")
        self.assertEqual(ui.status_line({}, {"last": "One", "state": "open"}), "Checked: One")

    def test_the_times_of_an_online_source(self):
        self.assertEqual(rules.pair_for(finding(), [(100.0, 130.0), (2910.0, 2990.0)]), [2910.0, 3000.0])
        self.assertIsNone(rules.pair_for(finding(), [(3500.0, 3600.0)]))  # another cut of the episode
        intro = finding(type="intro", start=60.0, end=200.0)
        self.assertEqual(rules.pair_for(intro, [(62.0, 150.0)]), [62.0, 150.0])

    def test_the_rows_of_an_episode(self):
        rows = ui._Episode(finding()).panel_rows()
        self.assertEqual([(r.label, r.label2, r.enabled) for r in rows], [
            ("Keep as it is", "33:20", True), ("As the rest of the season", "48:22, estimate", False),
            ("TheIntroDB", "asking…", False), ("IntroDB.app", "asking…", False), ("IntroHater", "left out in the settings", False),
            ("AniSkip", "left out in the settings", False)])
        self.online = False
        rows = ui._Episode(finding(type="intro", fault=rules.LONG, start=60.0, end=200.0, usual=None)).panel_rows()
        self.assertEqual([(r.label, r.label2, r.enabled) for r in rows], [
            ("Keep as it is", "1:00 – 3:20", True), ("As the rest of the season", "not known", False),
            ("TheIntroDB", "lookup is off", False), ("IntroDB.app", "lookup is off", False),
            ("IntroHater", "lookup is off", False), ("AniSkip", "lookup is off", False), ("Remove this intro", "", True)])

    def choose(self, row, one=None, error=None):
        one = ui._Episode(one or finding())
        one.rows[3][3] = [2905.0, 3000.0]
        with patch.object(ui, "show_panel", return_value=(panel.RESULT_ROW, row)), patch.object(ui, "show_panel_message") as said, \
                patch.object(ui.files, "retime", side_effect=error) as retime, patch.object(ui.job, "keep") as keep:
            return one.show(), retime.call_args, keep.called, said.called

    def test_what_a_row_does(self):
        self.assertEqual(self.choose(0), ("done", None, True, False))
        self.assertEqual(self.choose(1), ("", None, False, False))  # the season's time is never written
        self.assertEqual(self.choose(3)[1][0], ("/tv/1/e3.mkv", "credits", (2000.0, 3000.0), [2905.0, 3000.0]))
        removed = self.choose(5, finding(type="intro", fault=rules.LONG, usual=None))
        self.assertEqual((removed[0], removed[1][0][3]), ("done", None))

    def test_a_file_that_cannot_be_changed_stays_in_the_list(self):
        self.assertEqual(self.choose(3, error=sidecar_files.NotChanged("x")), ("", unittest.mock.ANY, False, True))

    def test_the_sources_are_asked_one_at_a_time(self):
        one = ui._Episode(finding(online={"TheIntroDB": [[2904.0, 3000.0]]}))
        window = MagicMock()
        with patch.object(ui.job, "ask_source", return_value=None) as ask:
            self.assertEqual(one.rows[2][2:], ["48:24", [2904.0, 3000.0]])  # the check knew this one already
            self.assertFalse(one._ask_next(window))
            window.set_value.assert_called_with(3, "no answer", False)
            self.assertTrue(one._ask_next(window))
        self.assertEqual(ask.call_args[0][0], "IntroDB.app")

    def test_the_pictures_say_what_is_shown_and_what_is_skipped(self):
        window = MagicMock(closing=False)
        window.selected.return_value = 0
        pictures = MagicMock()
        pictures.at = lambda seconds, after, _moved: (seconds + (5 if after else -5), "/p%d%d.jpg" % (seconds, after))
        self.assertTrue(ui._Episode(finding())._show_pictures(window, pictures, [2000.0, 3000.0], 0))
        window.set_pictures.assert_called_with("/p20000.jpg", "33:15: still shown", "/p20001.jpg", "33:25: skipped")
        ui._Episode(finding(type="intro"))._show_pictures(window, pictures, [60.0, 200.0], 0)
        window.set_pictures.assert_called_with("/p601.jpg", "1:05: skipped", "/p2001.jpg", "3:25: still shown")
        window.selected.return_value = 1  # the user has gone on: not these pictures
        self.assertFalse(ui._Episode(finding())._show_pictures(window, pictures, [2000.0, 3000.0], 0))

    def test_choosing_a_show(self):
        near, hits = [(1, "One"), (2, "Two")], [(9, "Nine")]
        with patch.object(ui.job, "library_shows", lambda **which: hits if which.get("name") else near), \
                patch("xbmcgui.Dialog") as dialog, patch.object(ui, "show_panel_list_pick") as pick:
            pick.side_effect = [2]
            self.assertEqual(ui._pick_show(), [2])
            pick.side_effect = [0, 0]  # search, then the first hit
            dialog.return_value.input.return_value = "nin"
            self.assertEqual(ui._pick_show(), [9])
            pick.side_effect = [0, -1, -1]  # back from the hits to the list, back from the list
            self.assertIsNone(ui._pick_show())

    def test_back_from_the_shows_returns_to_the_first_window(self):
        with patch.object(ui.job, "library_shows", return_value=[(1, "One")]), patch.object(ui, "show_panel_list_pick", return_value=-1), \
                patch.object(ui, "show_panel", side_effect=[(panel.RESULT_BUTTON, 1), (panel.RESULT_BUTTON, 2)]) as shown:
            self.assertFalse(ui._first_time())
        self.assertEqual(shown.call_count, 2)

    def test_the_first_window(self):
        with patch.object(ui.job, "load_results", return_value={"findings": {}}), patch.object(ui.job, "read_status", return_value={}), \
                patch.object(ui, "show_panel", return_value=(panel.RESULT_BUTTON, 2)) as shown:
            ui.show_sidecar_check()
        self.assertEqual(shown.call_count, 1)
        self.assertEqual(shown.call_args[1]["buttons"], ["All shows", "One show…", "Close"])


if __name__ == "__main__":
    unittest.main()
