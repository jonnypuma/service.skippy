# -*- coding: utf-8 -*-
"""The windows of the sidecar check: the list of what is out of line, and one episode with its pictures and times.

The check itself runs in Skippy's service (``sidecar_check_job``): closing these windows does not stop it. They read
its results file and, for what the user decides, write a file of their own.
"""
from __future__ import annotations

import os
import time

import sidecar_check as rules
import sidecar_check_job as job
import sidecar_files as files
from remote_http import TV_SOURCES, tv_source_order
from settings_utils import get_addon, get_localized, log, log_always
from skippy_panel_ui import (
    RESULT_BUTTON,
    RESULT_CANCEL,
    RESULT_ROW,
    PanelRow,
    show_panel,
    show_panel_list_pick,
    show_panel_message,
    show_panel_yesno,
)

REFRESH = "refresh"
USUAL = "usual"
FIX_ALL = "fix all"  # stands for the first row of the list
MAX_ROWS = 300  # more than this in one list is slow to fill and nobody reads it; the rest follows as these are done
RECENT_SHOWS = 60
QUIET = 2.5  # seconds without a key before the open list may change

FAULT_TEXTS = {
    (rules.EARLY, True): (49394, "Credits start too early (almost certain)"),
    (rules.EARLY, False): (49395, "Credits start earlier than usual"),
    (rules.LATE, False): (49396, "Credits start later than usual"),
    (rules.LONG, False): (49397, "Intro longer than usual"),
    (rules.SHORT, False): (49398, "Intro shorter than usual"),
    (rules.PAST, False): (49399, "Times after the end of the file"),
}


def _t(number, default, *args):
    return get_localized(get_addon(), number, default, *args)


def _amount(seconds) -> str:
    from skippy_statistics_ui import format_saved_time

    return format_saved_time(get_addon(), round(seconds))


def clock(seconds) -> str:
    whole = int(max(0.0, seconds) + 0.5)
    if whole >= 3600:
        return "%d:%02d:%02d" % (whole // 3600, whole // 60 % 60, whole % 60)
    return "%d:%02d" % (whole // 60, whole % 60)


def episode_name(finding) -> str:
    return "%s %dx%02d" % (finding["show"], finding["season"], finding["episode"])


# ----------------------------------------------------------------------
# The list
# ----------------------------------------------------------------------
def fixable_ones(findings) -> list:
    order = job.sources_for_many()
    return [finding for finding in findings if rules.can_be_fixed(finding, order)]


def list_rows(findings, running=False):
    """(rows, what each row stands for: a finding, FIX_ALL or None): a heading for every kind of fault, the surest first."""
    if not findings:
        words = _t(49425, "Nothing found so far.") if running else _t(49393, "Nothing is out of line.")
        return [PanelRow(words, "", False, False)], [None]
    count = len(fixable_ones(findings))
    said = str(count) if job.sources_in_order() else _t(49406, "lookup is off")  # only online times are written
    rows, behind, last = [PanelRow(_t(49386, "Fix all almost certain ones"), said, False, bool(count) and not running)], [FIX_ALL], None
    for finding in findings[:MAX_ROWS]:
        kind = (finding["fault"], bool(finding["sure"]))
        if kind != last:
            last = kind
            rows.append(PanelRow(_t(*FAULT_TEXTS.get(kind, FAULT_TEXTS[(finding["fault"], False)])), "", True))
            behind.append(None)
        rows.append(PanelRow(episode_name(finding), _amount(finding["seconds"])))
        behind.append(finding)
    if len(findings) > MAX_ROWS:
        rows.append(PanelRow(_t(49400, "And %s more", len(findings) - MAX_ROWS), "", False, False))
        behind.append(None)
    return rows, behind


def status_line(status, results) -> str:
    if status and not status.get("total"):
        return ""  # it is still counting them
    if status:
        if status.get("run") == job.FIX:
            text = _t(49388, "Fixing: %s of %s", status.get("done", 0), status.get("total", 0))
        else:
            text = _t(49387, "Checked %s of %s episodes", status.get("done", 0), status.get("total", 0))
        if status.get("paused"):
            return "%s · %s" % (text, _t(49390, "waits until nothing plays"))
        if status.get("minutes"):
            return "%s · %s" % (text, _t(49389, "about %s min left", status["minutes"]))
        return text
    if results.get("last"):
        return _t(49424, "Checked: %s", results["last"])
    if results.get("state") == "open":
        return _t(49391, "Stopped at %s of %s episodes", results.get("done", 0), results.get("total", 0))
    if results.get("finished"):
        return _t(49392, "All shows checked on %s", _date(results["finished"]))
    return ""


def _date(stamp) -> str:
    try:
        import xbmc

        return time.strftime(xbmc.getRegion("dateshort"), time.localtime(stamp))
    except Exception:
        return time.strftime("%Y-%m-%d", time.localtime(stamp))


def _place_of(behind, key, before) -> int:
    """Where the finding is now, or what has come in its place."""
    for index, finding in enumerate(behind):
        if isinstance(finding, dict) and rules.key_of(finding) == key:
            return index
    return max(0, min(before, len(behind) - 1))


class _List:
    def __init__(self):
        self.index = 1  # the first finding, not "fix all"
        self.key = ""
        self.behind = []

    def show(self):
        """("button", n, running), ("row", a finding or FIX_ALL, running), ("cancel", ...) or ("refresh", ...)"""
        status, results = job.read_status(), job.load_results()
        stamp = job.results_stamp()
        running = bool(status)
        rows, self.behind = list_rows(job.open_findings(results), running)
        buttons = [_t(49383, "Stop") if running else _t(49385, "Check…"), _t(40001, "Close")]

        def live(panel):
            seen = stamp
            while panel.wait(0.5):
                now = job.read_status()
                if bool(now) != running:
                    # the buttons are other ones now; not under the user's fingers
                    if panel.idle_for() > 1.0:
                        panel.finish(REFRESH)
                        return
                    continue
                if now:
                    panel.set_subtitle(status_line(now, {}))
                fresh = job.results_stamp()
                if fresh != seen and panel.idle_for() > QUIET:
                    seen = fresh
                    at = panel.selected()
                    standing = self.behind[at] if 0 <= at < len(self.behind) else None
                    new_rows, behind = list_rows(job.open_findings(), running)
                    first = self.behind == [None]  # until now there was nothing to stand on
                    place = 1 if first else _place_of(behind, rules.key_of(standing) if isinstance(standing, dict) else "", at)
                    self.behind = behind
                    panel.set_rows(new_rows, place)

        kind, index = show_panel(
            _t(49379, "Sidecar check"), rows=rows, subtitle=status_line(status, results) or " ", buttons=buttons,
            preselect=_place_of(self.behind, self.key, self.index), worker=live)
        if kind in (RESULT_ROW, REFRESH) and 0 <= index < len(self.behind):
            self.index, finding = index, self.behind[index]
            self.key = rules.key_of(finding) if isinstance(finding, dict) else ""
            if kind == RESULT_ROW:
                return kind, finding, running
        return kind, index, running


# ----------------------------------------------------------------------
# One episode
# ----------------------------------------------------------------------
def _edge(finding, pair) -> float:
    """What counts: where the credits begin, where the intro ends."""
    return pair[0] if finding["type"] == rules.CREDITS else pair[1]


def _said(finding, pair) -> str:
    return clock(pair[0]) if finding["type"] == rules.CREDITS else "%s – %s" % (clock(pair[0]), clock(pair[1]))


class _Episode:
    def __init__(self, finding):
        self.finding = finding
        now = [finding["start"], finding["end"]]
        self.rows = [["keep", _t(49401, "Keep as it is"), _said(finding, now), now]]
        usual = finding["usual"]
        # an estimate: its pictures can be looked at, but it is never written
        self.rows.append([USUAL, _t(49402, "As the rest of the season"),
                          _t(49426, "%s, estimate", _said(finding, usual)) if usual else _t(49404, "not known"), usual])
        self.sources = job.sources_in_order()
        order = tv_source_order(get_addon())
        for name in order + tuple(name for name in TV_SOURCES if name not in order):
            said = _t(49405, "asking…") if name in self.sources else _t(49441, "left out in the settings") if self.sources else _t(49406, "lookup is off")
            self.rows.append([name, name, said, None])
        for index, row in enumerate(self.rows):
            if row[0] in self.sources and row[0] in (finding.get("online") or {}):
                self._answer(index, finding["online"][row[0]])  # the check knows this one already
        if finding["type"] == rules.INTRO:
            self.rows.append(["remove", _t(49403, "Remove this intro"), "", now])

    def panel_rows(self):
        return [PanelRow(label, value, False, pair is not None and kind != USUAL) for kind, label, value, pair in self.rows]

    def _answer(self, index, times) -> None:
        pair = rules.pair_for(self.finding, times) if times else None
        self.rows[index][3] = pair
        self.rows[index][2] = _said(self.finding, pair) if pair else (_t(49407, "no answer") if times is None else _t(49408, "has none"))

    def work(self, panel):
        """Beside the open window: the pictures of the row the user is on, and what the online sources say."""
        from sidecar_pictures import Pictures

        pictures = Pictures(self.finding["file"], picture_folder(), log)
        try:
            if not pictures.source:
                panel.set_pictures("", _t(49409, "No picture"), "", _t(49410, "needs the add-on FFmpeg Tools"))
            asked, shown = not self.sources, None
            while panel.wait(0.1):
                row = panel.selected()
                pair = self.rows[row][3] if 0 <= row < len(self.rows) else None
                if pictures.source and pair and tuple(pair) != shown:
                    if self._show_pictures(panel, pictures, pair, row):
                        shown = tuple(pair)
                elif not asked:
                    asked = self._ask_next(panel)
        finally:
            pictures.close()

    def _show_pictures(self, panel, pictures, pair, row) -> bool:
        moved = lambda: panel.closing or panel.selected() != row  # noqa: E731
        if self.finding["type"] == rules.CREDITS:
            wanted = ((pair[0], False, True), (pair[0], True, False))  # (time, the picture after it, is it shown)
        else:
            wanted = ((pair[0], True, False), (pair[1], True, True))
        out = []
        for seconds, after, stays in wanted:
            found = pictures.at(seconds, after, moved)
            if moved():
                return False
            text = _t(49411, "%s: still shown", clock(found[0])) if found and stays else _t(49412, "%s: skipped", clock(found[0])) if found else _t(49409, "No picture")
            out += [found[1] if found else "", text]
        panel.set_pictures(*out)
        return True

    def _ask_next(self, panel) -> bool:
        """One source at a time, so that the pictures do not have to wait for both. True when all have answered."""
        for index, row in enumerate(self.rows):
            if row[0] in self.sources and row[3] is None and row[2] == _t(49405, "asking…"):
                self._answer(index, job.ask_source(row[0], self.finding))
                panel.set_value(index, self.rows[index][2], self.rows[index][3] is not None)
                return False
        return True

    def show(self) -> str:
        """"done": dealt with; "" = back to the list with nothing changed."""
        finding = self.finding
        subtitle = "%s · %s" % (_t(*FAULT_TEXTS[(finding["fault"], False)]), _amount(finding["seconds"]))
        first = next((index for index, row in enumerate(self.rows) if row[0] in self.sources and row[3]), 0)
        kind, index = show_panel(
            "%s  %s" % (episode_name(finding), finding["title"]), rows=self.panel_rows(), subtitle=subtitle,
            buttons=[_t(49413, "Back")], preselect=first, pictures=True, worker=self.work)
        if kind != RESULT_ROW:
            return ""
        what, pair = self.rows[index][0], self.rows[index][3]
        if what == USUAL:
            return ""
        if what != "keep":
            try:
                files.retime(finding["file"], finding["type"], (finding["start"], finding["end"]), None if what == "remove" else pair)
            except Exception as error:
                log_always("Sidecar check: %s not changed: %s" % (episode_name(finding), error))
                show_panel_message(_t(49414, "Not changed"), _t(
                    49415, "The sidecar could not be changed: another segment is in the way, or the file is not as it was. Play the episode and use the segment editor."))
                return ""
        job.keep(finding)
        return "done"


def picture_folder() -> str:
    import xbmcvfs

    return os.path.join(xbmcvfs.translatePath("special://temp/"), "skippy_check")


# ----------------------------------------------------------------------
# What to check
# ----------------------------------------------------------------------
def _shows(**which) -> list:
    import studio_busy

    studio_busy.show()
    try:
        return job.library_shows(**which)
    finally:
        studio_busy.hide()


def _pick_show():
    """The ids of the show to check, or None. Those watched last are listed; the others by name."""
    near = _shows(newest=RECENT_SHOWS)
    heading, search = _t(49382, "One show…"), _t(49419, "Search by name…")
    while True:
        pick = show_panel_list_pick(heading, [PanelRow(search)] + [PanelRow(title) for _id, title in near], preselect=1)
        if pick < 0:
            return None
        if pick > 0:
            return [near[pick - 1][0]]
        import xbmcgui

        words = (xbmcgui.Dialog().input(search) or "").strip()
        if not words:
            continue
        hits = _shows(name=words, newest=MAX_ROWS)
        if not hits:
            show_panel_message(heading, _t(49420, "No show of that name."))
            continue
        pick = show_panel_list_pick(heading, [PanelRow(title) for _id, title in hits])
        if pick >= 0:
            return [hits[pick][0]]


def _order(**what) -> bool:
    if job.order(**what):
        return True
    show_panel_message(_t(49379, "Sidecar check"), _t(49416, "Skippy's service did not answer. Something else may be keeping Kodi busy: try again in a moment."))
    return False


def _start(results) -> bool:
    """All shows, one, or where it stopped. True when the check runs."""
    choices = [("start", _t(49381, "All shows")), ("one", _t(49382, "One show…"))]
    if results.get("state") == "open":
        choices.insert(0, ("go_on", _t(49384, "Continue where it stopped")))
    pick = show_panel_list_pick(_t(49385, "Check…"), [text for _what, text in choices])
    if pick < 0:
        return False
    return _begin(choices[pick][0])


def _begin(what) -> bool:
    if what == "one":
        shows = _pick_show()
        return bool(shows) and _order(do="start", shows=shows)
    return _order(do=what)


def _first_time() -> bool:
    while True:
        kind, index = show_panel(
            _t(49379, "Sidecar check"),
            message=_t(49380, "Finds episodes whose credits or intro do not match the rest of their season.\n\nIt runs in the background, also when you close this window, and waits while something plays. A large library takes an hour or more, and the network drives stay awake that long.\n\nNo file is changed until you choose it. Films and specials are not checked."),
            buttons=[_t(49381, "All shows"), _t(49382, "One show…"), _t(40001, "Close")])
        if kind != RESULT_BUTTON or index not in (0, 1):
            return False
        if _begin(("start", "one")[index]):
            return True


def _fix_all() -> None:
    fixable = fixable_ones(job.open_findings())
    if fixable and show_panel_yesno(_t(49386, "Fix all almost certain ones"), _t(
            49421, "Look up the credits of %s episodes online and write those times?\n\nSearched in this order: %s. An episode that none of them has a time for stays as it is. So does one whose online time does not look right; it stays in the list for you to check.\n\nEvery old file is kept beside the new one as .bck.",
            len(fixable), ", ".join(job.sources_for_many())),
            _t(49422, "Fix them"), _t(35019, "Cancel")):
        _order(do="fix")


def show_sidecar_check() -> None:
    try:
        _run()
    except Exception as error:
        log_always("Sidecar check window failed: %r" % error)
        from settings_utils import notify_skippy

        notify_skippy(get_addon(), _t(49423, "The sidecar check could not be opened. See Kodi's log."))


def _run() -> None:
    results = job.load_results()
    if not job.read_status() and not results["findings"] and not results.get("state") and not results.get("last") and not _first_time():
        return
    window = _List()
    while True:
        kind, what, running = window.show()
        if kind == REFRESH:
            continue
        if kind == RESULT_CANCEL:
            return
        if kind == RESULT_ROW:
            if what == FIX_ALL:
                _fix_all()
            elif isinstance(what, dict):
                _Episode(what).show()
        elif what != 0:
            return
        elif running:
            _order(do="stop")
            _until(lambda: not job.read_status())
        else:
            _start(job.load_results())


def _until(ready, limit=6.0) -> None:
    until = time.time() + limit
    while not ready() and time.time() < until:
        time.sleep(0.1)
