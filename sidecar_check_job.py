# -*- coding: utf-8 -*-
"""The sidecar check at work: it runs in Skippy's service, so it goes on when its window is closed.

The window (``sidecar_check_ui``, a script of its own) gives orders with ``JSONRPC.NotifyAll``; the job says how
far it is in a property of the Home window. What it finds goes into ``sidecar_check.json`` in the profile, which
only the job writes; what the user has dealt with goes into ``sidecar_check_kept.json``, which only the window
writes. So neither can overwrite the other's work.

Reading is local. While checking, the one question to the internet is what the online sources say about an episode
that is out of line: at most one a second and ``ASK_PER_DAY`` a day to each (TheIntroDB's limit is 5000 a day), and
only with online lookup on.

Fixing writes only what an online source has for the very episode, never the season's usual time. For both the
sources are gone through in the user's order (``remote_http.tv_source_order``): the next one only when the one before
has nothing. IntroDB.app's terms forbid going through many episodes with its API, so its open data is used here
(``introdb_export``). IntroHater has no such data and blocks an address that asks about a few episodes each of many
shows (250 questions, 50 shows), for playback too: it is left out here (``sources_for_many``). The window asks both
about the one episode that is open.
"""
from __future__ import annotations

import json
import os
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import introdb_export
import sidecar_check as rules
import sidecar_files as files
from remote_http import ANISKIP, INTRODB, INTROHATER, THEINTRODB, source_rests, tv_source_order
from settings_utils import addon_get_bool, get_addon, get_localized, log, log_always, notify_skippy
from skippy_profile_store import file_stamp, profile_path, read_json, write_json

ADDON_ID = "service.skippy"
MESSAGE = "sidecar_check"
STATUS_PROPERTY = "skippy_sidecar_check"
RESULTS_FILE, KEPT_FILE = "sidecar_check.json", "sidecar_check_kept.json"
VERSION = 1

CHECK, FIX = "check", "fix"
READERS = 3  # files read at the same time
SAVE_EVERY = 20.0
ANSWER_SECONDS = 4.0
ASK_PER_DAY = 1000
ASK_GAP = 1.0
ANSWER_LASTS = 30 * 86400.0  # so long the next full check uses an answer again, and asks about others instead


# ----------------------------------------------------------------------
# What is kept
# ----------------------------------------------------------------------
def load_results() -> dict:
    data = read_json(profile_path(RESULTS_FILE), None)
    if not isinstance(data, dict) or data.get("version") != VERSION or not isinstance(data.get("findings"), dict):
        return {"version": VERSION, "findings": {}}
    return data


def load_kept() -> dict:
    data = read_json(profile_path(KEPT_FILE), None)
    return data if isinstance(data, dict) else {}


def keep(finding) -> None:
    """Not listed any more, unless the sidecar gets other times that are out of line as well."""
    kept = load_kept()
    kept[rules.key_of(finding)] = [finding["start"], finding["end"]]
    write_json(profile_path(KEPT_FILE), kept)


def is_kept(finding, kept) -> bool:
    return kept.get(rules.key_of(finding)) == [finding["start"], finding["end"]]


def open_findings(results=None, kept=None) -> list:
    results = load_results() if results is None else results
    kept = load_kept() if kept is None else kept
    return rules.in_order(f for f in results["findings"].values() if not is_kept(f, kept))


def results_stamp():
    return file_stamp(profile_path(RESULTS_FILE)), file_stamp(profile_path(KEPT_FILE))


# ----------------------------------------------------------------------
# Between the window and the service
# ----------------------------------------------------------------------
def _home():
    import xbmcgui

    return xbmcgui.Window(10000)


def read_status() -> dict:
    """{} when nothing runs, else run, done, total, paused, minutes (left, or None) and token."""
    try:
        return json.loads(_home().getProperty(STATUS_PROPERTY) or "{}")
    except (TypeError, ValueError):
        return {}


def order(**what) -> bool:
    """Window side: ``do`` = start (with ``shows``), go_on, fix or stop. True when the service took it."""
    import xbmc

    token = "%.6f" % time.time()
    request = {"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.NotifyAll",
               "params": {"sender": ADDON_ID, "message": MESSAGE, "data": dict(what, token=token)}}
    try:
        xbmc.executeJSONRPC(json.dumps(request))
    except Exception:
        return False
    until = time.time() + ANSWER_SECONDS
    while time.time() < until:
        if _home().getProperty(STATUS_PROPERTY + "_ack") == token:
            return True
        xbmc.sleep(30)
    return False


_running = None  # the Job of this service
_lock = threading.Lock()


def is_order(method) -> bool:
    return (method or "").endswith("." + MESSAGE) or method == MESSAGE


def take_order(monitor, data) -> None:
    """Service side, from onNotification."""
    global _running
    try:
        what = json.loads(data) if isinstance(data, str) else dict(data or {})
    except (TypeError, ValueError):
        return
    with _lock:
        busy = _running is not None and _running.is_alive()
        if what.get("do") == "stop":
            if busy:
                _running.stopped = True
        elif not busy and what.get("do") in ("start", "go_on", "fix"):
            _running = Job(monitor, what)
            _running.publish(force=True)  # the window sees at once that something runs
            _running.start()
    _home().setProperty(STATUS_PROPERTY + "_ack", str(what.get("token") or ""))


def service_starts() -> None:
    """A status left behind by a service that was stopped in the middle (an update of the add-on)."""
    try:
        _home().clearProperty(STATUS_PROPERTY)
    except Exception:
        pass


class _Stopped(Exception):
    pass


def _rpc(method, params) -> dict:
    from remote_http import jsonrpc

    return jsonrpc(method, params, log_errors=False).get("result") or {}


def library_shows(newest=0, name="", ids=None) -> list:
    """[(id, title)], those watched last first: all, only the ``newest``, those with ``name`` in their title, or
    those with these ``ids``. (Not with Kodi's number of episodes: a show in two folders has twice as many there.)"""
    fields = {"properties": ["title"]}
    if ids is not None:
        rows = [_rpc("VideoLibrary.GetTVShowDetails", dict(fields, tvshowid=int(show))).get("tvshowdetails") for show in ids]
        rows = [row for row in rows if row]
    else:
        fields["sort"] = {"method": "lastplayed", "order": "descending"}
        if newest:
            fields["limits"] = {"start": 0, "end": newest}
        if name:
            fields["filter"] = {"field": "title", "operator": "contains", "value": name}
        rows = _rpc("VideoLibrary.GetTVShows", fields).get("tvshows") or []
    return [(row["tvshowid"], row.get("title") or row.get("label") or "?") for row in rows]


def episode_count(show_id=None) -> int:
    which = {} if show_id is None else {"tvshowid": int(show_id)}
    limits = _rpc("VideoLibrary.GetEpisodes", dict(which, limits={"start": 0, "end": 1})).get("limits") or {}
    return int(limits.get("total") or 0)


class Job(threading.Thread):
    def __init__(self, monitor, what):
        super().__init__(name="skippy-sidecar-check", daemon=True)
        self.monitor = monitor
        self.what = what
        self.stopped = False
        self.kind = FIX if what.get("do") == "fix" else CHECK
        self.done = self.total = 0
        self.paused = False
        self.results = {}
        self._worked = 0.0  # seconds of work, without the pauses
        self._since = time.time()
        self._first = 0  # how many were done before this run
        self._in_show = 0  # episodes of the show it is at
        self._published = self._saved = self._asked_at = 0.0
        self._player = None
        self._before = {}  # the findings of the last check
        self._before_at = 0.0
        self._export = None  # IntroDB.app's open data: None before it is needed, False when it did not come

    # -- keeping time --------------------------------------------------------

    def _plays(self) -> bool:
        try:
            if self._player is None:
                import xbmc

                self._player = xbmc.Player()
            return bool(self._player.isPlaying())
        except Exception:
            return False

    def breathe(self) -> None:
        """Between two pieces of work: stop when told to, wait while something plays."""
        if self.stopped or self.monitor.abortRequested():
            raise _Stopped()
        if self._plays():
            self._worked += time.time() - self._since
            self.paused = True
            self.publish(force=True)
            self.save()
            try:
                while self._plays():
                    if self.stopped or self.monitor.waitForAbort(1.0):
                        raise _Stopped()
            finally:
                self.paused = False
                self._since = time.time()
            self.publish(force=True)

    def minutes_left(self):
        worked = self._worked + (0.0 if self.paused else time.time() - self._since)
        fresh = self.done - self._first
        if worked < 20.0 or fresh < 20:
            return None
        return max(1, int(round((self.total - self.done) * worked / fresh / 60.0)))

    def publish(self, force=False) -> None:
        if not force and time.time() - self._published < 1.0:
            return
        self._published = time.time()
        status = {"run": self.kind, "done": self.done, "total": self.total, "paused": self.paused, "minutes": self.minutes_left()}
        try:
            _home().setProperty(STATUS_PROPERTY, json.dumps(status))
        except Exception:
            pass

    def save(self) -> None:
        self._saved = time.time()
        if self.results:
            if self.kind == CHECK and not self.what.get("shows"):
                self.results["done"] = self.done
            write_json(profile_path(RESULTS_FILE), self.results)

    # -- the thread ----------------------------------------------------------

    def run(self):
        message = ""
        try:
            message = self._fix() if self.kind == FIX else self._check()
        except _Stopped:
            log("Sidecar check: stopped at %d of %d" % (self.done, self.total))
        except Exception as error:
            log_always("Sidecar check failed: %r" % error)
        finally:
            try:
                self.save()
            except Exception as error:
                log_always("Sidecar check: results not saved: %r" % error)
            service_starts()
        if message and not self.monitor.abortRequested():
            addon = get_addon()
            notify_skippy(addon, message, title=get_localized(addon, 49379, "Sidecar check"))

    # -- checking ------------------------------------------------------------

    def _check(self) -> str:
        only = self.what.get("shows")
        shows = library_shows(ids=only) if only else library_shows()
        old = load_results()
        self._before, self._before_at = dict(old["findings"]), float(old.get("finished") or 0)
        if only:
            # single shows: the rest of the list stays as it is
            self.results = old
            self.total = sum(episode_count(show_id) for show_id, _title in shows)
            finished = None
        else:
            going_on = self.what.get("do") == "go_on" and old.get("state") == "open"
            self.results = old if going_on else {"version": VERSION, "findings": {}, "asked": old.get("asked")}
            finished = self.results.setdefault("shows_done", [])
            self.results.pop("last", None)
            self.results.update(state="open", total=episode_count())
            self.total = self.results["total"]
            before = set(finished)
            self.done = self._first = int(old.get("done") or 0) if going_on else 0
            shows = [show for show in shows if show[0] not in before]
        log("Sidecar check: %d shows, %d episodes" % (len(shows), self.total - self.done))
        self._since = self._saved = time.time()
        self.publish(force=True)
        with ThreadPoolExecutor(READERS) as readers:
            for show_id, title in shows:
                self.breathe()
                began, self._in_show = self.done, 0
                try:
                    found = self._one_show(show_id, readers)
                except _Stopped:
                    self.done = began  # this show starts anew when the check goes on
                    raise
                except Exception as error:
                    log_always("Sidecar check: %s left out: %r" % (title, error))
                    found = None
                if found is not None:
                    findings = self.results["findings"]
                    for key in [key for key, value in findings.items() if value["show_id"] == show_id]:
                        del findings[key]
                    findings.update((rules.key_of(finding), finding) for finding in found)
                if finished is not None:
                    finished.append(show_id)
                self.done = min(began + self._in_show, self.total)
                self.publish()
                if time.time() - self._saved > SAVE_EVERY:
                    self.save()
        self._ask_the_rest({finding["show_id"] for finding in self.results["findings"].values()} if not only else {show[0] for show in shows})
        if only:
            self.results["last"] = ", ".join(show[1] for show in shows)
        else:
            self.results.update(state="done", finished=int(time.time()), shows_done=[])
        log("Sidecar check: done")
        addon = get_addon()
        listed = len(open_findings(self.results))
        if not listed:
            return get_localized(addon, 49393, "Nothing is out of line.")
        return get_localized(addon, 49417, "Done: %s to look at", listed)

    def _episodes(self, show_id) -> list:
        """The show's episodes that can have a sidecar, each file once; no specials. The length of a file with several
        episodes is left out: Kodi can have that of one of them."""
        rows = _rpc("VideoLibrary.GetEpisodes", {"tvshowid": show_id, "properties": [
            "title", "season", "episode", "showtitle", "file", "streamdetails"]}).get("episodes") or []
        self._in_show = len(rows)
        out, seen = [], set()
        shared = Counter(row.get("file") or "" for row in rows)
        for row in rows:
            path = row.get("file") or ""
            if int(row.get("season") or 0) < 1 or path in seen or not files.supported(path):
                continue
            seen.add(path)
            video = (row.get("streamdetails") or {}).get("video") or [{}]
            out.append(dict(row, length=float(video[0].get("duration") or 0) if shared[path] == 1 else 0.0))
        return out

    def _one_show(self, show_id, readers) -> list:
        began = self.done
        rows = self._episodes(show_id)
        folder = files.Folder()

        def read(row):
            self.breathe_quietly()
            segments = files.read_segments(folder, row["file"])
            return rules.Episode(row["episodeid"], row["file"], show_id, row.get("showtitle") or "", row["season"], row["episode"],
                                 row.get("title") or "", row["length"], segments)

        if rows:
            read(rows[0])  # lists the folder once, before the readers all ask for it
        episodes = []
        for episode in readers.map(read, rows):
            episodes.append(episode)
            self.done = min(began + len(episodes), self.total)
            self.publish()
        self.breathe()
        out = []
        for finding in rules.judge_show(episodes):
            finding = self._second_opinion(finding)
            if finding is not None:
                out.append(finding)
        return out

    def breathe_quietly(self) -> None:
        """For the readers: they only have to stop soon; the pause itself is made by the job."""
        if self.stopped or self.monitor.abortRequested():
            raise _Stopped()
        while self._plays():
            if self.stopped or self.monitor.waitForAbort(1.0):
                raise _Stopped()

    # -- the online sources --------------------------------------------------

    def _may_ask(self, name) -> bool:
        if name == INTRODB:
            return self._export is not False
        today = time.strftime("%Y-%m-%d")
        asked = self.results.get("asked") or {}
        if asked.get("day") != today:
            asked = {"day": today}
        self.results["asked"] = asked
        return asked.get(name, 0) < ASK_PER_DAY and not source_rests(name)

    def _second_opinion(self, finding):
        """The finding with what the online sources say, up to the first in the user's order that has a time for the
        episode; None when that one says the sidecar is right. One that gives no answer is passed over: nothing is
        written here, and a later one may know."""
        before = self._before.get(rules.key_of(finding)) or {}
        if (before.get("start"), before.get("end")) != (finding["start"], finding["end"]):
            before = {}
        asked_at = before.get("asked_at", self._before_at)
        fresh = not self.what.get("shows") and 0 <= time.time() - asked_at < ANSWER_LASTS
        answers = dict((before.get("online") or {}) if fresh else {}, **(finding.get("online") or {}))
        stamp = finding.get("asked_at") or (asked_at if answers else int(time.time()))  # the oldest answer counts
        for name in sources_for_many():
            times = answers.get(name)
            if times is None:
                times = self._times_from(name, finding)
                if times is None:
                    continue
            finding = rules.with_opinion(dict(finding, asked_at=stamp), name, times)
            if finding is None:
                return None
            if times:
                break
        if before.get("against"):  # seen by the bulk fix
            finding = dict(finding, sure=False, against=before["against"])
        return finding

    def _times_from(self, name, finding):
        """What ``ask_source`` says; None when there is no answer or it may not be asked now. For IntroDB.app it is
        its open data, for the others there is a pause between two questions."""
        if not self._may_ask(name):
            return None
        self.breathe()
        if name == INTRODB:
            if self._export is None:
                self._export = introdb_export.fetch() or False
            return ask_source(name, finding, self._export) if self._export else None
        wait = self._asked_at + ASK_GAP - time.time()
        if wait > 0 and self.monitor.waitForAbort(wait):
            raise _Stopped()
        self._asked_at = time.time()
        self.results["asked"][name] = self.results["asked"].get(name, 0) + 1
        return ask_source(name, finding)

    def _ask_the_rest(self, show_ids) -> None:
        """A source rests for minutes after a failure. Those that came up meanwhile get their turn at the end."""
        findings, order = self.results["findings"], sources_for_many()
        for key, finding in list(findings.items()):
            known = finding.get("online") or {}
            if finding["show_id"] not in show_ids or any(known.get(name) for name in order):
                continue
            if not any(name not in known and self._may_ask(name) for name in order):
                continue
            finding = self._second_opinion(finding)
            if finding is None:
                del findings[key]
            else:
                findings[key] = finding

    # -- fixing the sure ones --------------------------------------------------

    def _online_time(self, finding):
        """(source, [start, end]) from the first source in the user's order that has a time for this episode;
        (None, None) when none has. None when one of them did not answer: a later one must not take its place."""
        known = finding.setdefault("online", {})
        for name in sources_for_many():
            if name not in known:
                times = self._times_from(name, finding)
                if times is None:
                    return None
                known[name] = [list(pair) for pair in times]
            pair = rules.pair_for(finding, known[name])
            if pair:
                return name, pair
        return None, None

    def _against(self, finding, start) -> str:
        """The pictures have the last word (see ``Pictures.against``); "unseen" when none came."""
        def interrupted():
            return self.stopped or self.monitor.abortRequested() or self._plays()

        while True:
            self.breathe()
            seen = pictures_against(finding, start, interrupted)
            if seen is not None:
                return seen
            if not interrupted():
                return "unseen"

    def _fix(self) -> str:
        self.results = load_results()
        order = sources_for_many()
        todo = [finding for finding in open_findings(self.results) if rules.can_be_fixed(finding, order)]
        self.total = len(todo)
        self._since = self._saved = time.time()
        self.publish(force=True)
        changed = nowhere = 0
        for finding in todo:
            self.breathe()
            found = self._online_time(finding)
            name = "%s %dx%02d" % (finding["show"], finding["season"], finding["episode"])
            if found is None:
                log("Sidecar check: %s not changed: a source did not answer" % name)  # it can be tried again
            elif found[1] is None:
                log("Sidecar check: %s not changed: no time online" % name)
                nowhere += 1
            elif self._fix_one(finding, name, *found):
                changed += 1
            self.done += 1
            self.publish()
            if time.time() - self._saved > SAVE_EVERY:
                self.save()
        done = get_localized(get_addon(), 49418, "%s of %s sidecars fixed", changed, self.total)
        if nowhere:
            done += ". " + get_localized(get_addon(), 49427, "No online source has a time for %s.", nowhere)
        return done

    def _fix_one(self, finding, name, source, pair) -> bool:
        """Writes the online time, unless something speaks against it: then it stays listed, to be looked at."""
        against = ""
        if rules.is_doubtful(finding, pair):
            against = "doubtful"
        elif not rules.as_the_season(finding, pair):
            against = self._against(finding, pair[0])
        if against:
            log("Sidecar check: %s not changed: %s (%s: %.1f)" % (name, against, source, pair[0]))
            finding["sure"] = False
            if against not in ("unseen", "doubtful"):
                finding["against"] = against
            return False
        try:
            files.retime(finding["file"], finding["type"], (finding["start"], finding["end"]), pair)
        except Exception as error:
            log_always("Sidecar check: %s not changed: %s" % (name, error))
            finding["sure"] = False
            return False
        log("Sidecar check: %s now starts at %.1f (%s)" % (name, pair[0], source))
        self.results["findings"].pop(rules.key_of(finding), None)
        return True


# ----------------------------------------------------------------------
# One episode
# ----------------------------------------------------------------------
def sources_in_order() -> list:
    """The online sources that may be asked, the user's first choice first. Empty with online lookup off."""
    addon = get_addon()
    if not addon or not addon_get_bool(addon, "tv_use_online_segment_lookup", False):
        return []
    return list(tv_source_order(addon))


def sources_for_many() -> list:
    """Those that may be asked about one episode after the other: not IntroHater, which takes that for harvesting."""
    return [name for name in sources_in_order() if name != INTROHATER]


def pictures_against(finding, start, cancelled):
    """``Pictures.against`` for the credits' old and new start."""
    import xbmcvfs

    from sidecar_pictures import Pictures

    folder = os.path.join(xbmcvfs.translatePath("special://temp/"), "skippy_check_fix")  # the window has its own
    try:
        pictures = Pictures(finding["file"], folder, log)
        try:
            return pictures.against(finding["start"], start, cancelled)
        finally:
            pictures.close()
    except Exception as error:
        log("Sidecar check: no pictures of %s: %r" % (finding["file"], error))
        return None


def ask_source(name, finding, export=None):
    """[(start, end)] this source has for the finding's type, [] when it has none, None when it did not answer.
    ``export``: IntroDB.app's open data, to be used instead of its API."""
    import remote_lookup
    from remote_library import _fetch_episode_details, build_tv_episode_context, is_anime_show

    fetch = export.segments if export else {
        THEINTRODB: remote_lookup.fetch_theintrodb_segments, INTRODB: remote_lookup.fetch_introdb_segments,
        INTROHATER: remote_lookup.fetch_introhater_segments, ANISKIP: remote_lookup.fetch_aniskip_segments}[name]
    try:
        row, _error = _fetch_episode_details(finding["id"])
        item = dict(row or {}, type="episode", id=finding["id"])
        context = build_tv_episode_context(item)
        if context and name == INTROHATER:
            context["is_anime"] = is_anime_show(item)
        found = fetch(context, finding["duration"]) if context else []
    except Exception as error:
        log("Sidecar check: %s: %r" % (name, error))
        return None
    if found is None:
        return None
    return [(round(s.start_seconds, 2), round(s.end_seconds, 2)) for s in found if s.segment_type_label == finding["type"]]
