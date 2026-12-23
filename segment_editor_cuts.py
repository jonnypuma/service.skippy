# -*- coding: utf-8 -*-
"""The segment editor offers a nearby cut after a start or end was set (mockup SN6-C).

You set a time as always. In the background ``segment_cuts`` looks a few seconds round it; a small line says
so. Only when it finds a better place does a panel ask whether to move the time there. Everything stays usable
while it looks, a new time starts a new search, and nothing is changed without an OK.

``CutOffer`` belongs to one editor window. The editor calls ``time_set`` after a change, ``answer`` from its
click and Back handling, ``touched`` for every key, and ``stop`` when it closes.
"""
from __future__ import annotations

import os
import threading
import time

import cut_feed
import segment_cuts
import segment_editor_layout as lay

SETTING = "segment_editor_offer_cut"
TOLD = "skippy.cut_tools_told"  # on Home: that FFmpeg Tools is missing is said once per Kodi start
QUIET_KEYS = 0.8  # the panel waits until no key was pressed for this long, so that an OK meant for something else is not taken
NEED_SECONDS = 8.0
MIN_LENGTH = 0.5  # a segment is never offered to become shorter than this


class SegmentEdge:
    """The start or the end of a segment that is in the list."""

    def __init__(self, editor, segment, edge):
        self.editor, self.segment, self.edge = editor, segment, edge
        self.was = self._now()

    def _now(self):
        return float(self.segment.start_seconds if self.edge == "start" else self.segment.end_seconds)

    def alive(self):
        return any(s is self.segment for s in self.editor.segments) and abs(self._now() - self.was) < 0.001

    def bounds(self, duration):
        if self.edge == "start":
            return 0.0, float(self.segment.end_seconds) - MIN_LENGTH
        return float(self.segment.start_seconds) + MIN_LENGTH, duration or None

    def move(self, seconds):
        self.editor._push_undo()
        if self.edge == "start":
            self.segment.start_seconds = seconds
        else:
            self.segment.end_seconds = seconds
        self.editor.segments_modified = True
        self.editor.refresh_list()

    def words(self, text):
        name = self.editor._cut_segment_name(self.segment)
        when = lay.clock_tenths(self.was)
        return text(49335, "The %s now starts at %s.", name, when) if self.edge == "start" else text(49336, "The %s now ends at %s.", name, when)


class MarkedEdge:
    """A start or an end that is marked for a segment still to be created."""

    def __init__(self, editor, edge):
        self.editor, self.edge = editor, edge
        self.was = float(self._now())

    def _now(self):
        return self.editor.pending_start_time if self.edge == "start" else self.editor.pending_end_time

    def alive(self):
        now = self._now()
        return now is not None and abs(float(now) - self.was) < 0.001

    def bounds(self, duration):
        start, end = self.editor.pending_start_time, self.editor.pending_end_time
        if self.edge == "start":
            return 0.0, (float(end) - MIN_LENGTH if end is not None else duration or None)
        return (float(start) + MIN_LENGTH if start is not None else 0.0), duration or None

    def move(self, seconds):
        if self.edge == "start":
            self.editor.pending_start_time = seconds
        else:
            self.editor.pending_end_time = seconds

    def words(self, text):
        when = lay.clock_tenths(self.was)
        return text(49337, "The marked start is at %s.", when) if self.edge == "start" else text(49338, "The marked end is at %s.", when)


class SplitPoint:
    """Where one segment was split in two: the end of the first and the start of the second move together."""

    edge = "split"

    def __init__(self, editor, first, second):
        self.editor, self.first, self.second = editor, first, second
        self.was = float(second.start_seconds)

    def alive(self):
        return (all(any(s is part for s in self.editor.segments) for part in (self.first, self.second))
                and abs(float(self.first.end_seconds) - self.was) < 0.001 and abs(float(self.second.start_seconds) - self.was) < 0.001)

    def bounds(self, _duration):
        return float(self.first.start_seconds) + MIN_LENGTH, float(self.second.end_seconds) - MIN_LENGTH

    def move(self, seconds):
        self.editor._push_undo()
        self.first.end_seconds = seconds
        self.second.start_seconds = seconds
        self.editor.segments_modified = True
        self.editor.refresh_list()

    def words(self, text):
        return text(49339, "The split is at %s now.", lay.clock_tenths(self.was))


def picture_folder() -> str:
    import xbmcvfs

    return os.path.join(xbmcvfs.translatePath("special://temp/"), "skippy_cuts")


def is_heavy(resolution) -> bool:
    """4K and more, or not known: see segment_cuts. Kodi says "1080", "4K" ..."""
    return str(resolution or "").strip().lower().rstrip("pi") not in ("480", "540", "576", "720", "1080")


class CutOffer:
    def __init__(self, editor, addon, log, search=None):
        self.editor = editor
        self.addon = addon
        self.log = log
        self.search = search or segment_cuts.search
        self.showing = False
        self._run = 0  # every new time makes the searches before it out of date
        self._stopped = False
        self._last_key = 0.0
        self._target = self._cut = None
        self._focus_before = None
        self._answered = threading.Event()
        self._thread = None
        self._lock = threading.RLock()  # what is on the screen belongs to one run at a time

    # -- what the editor calls -------------------------------------------------

    def touched(self):
        self._last_key = time.time()

    def time_set(self, *targets):
        """These times were just set by the user: look for a cut near each, one after the other."""
        try:
            if self._stopped or not targets or not self._wanted():
                return
            path = self.editor.video_path
            if not cut_feed.is_readable(path):
                self.log("no cut search: this is not a file that can be read (%s)" % str(path).split("://", 1)[0])
                return
            with self._lock:
                self._run += 1
                run = self._run
                self.answer(False)  # an offer still open is about the time before this one
            self._last_key = time.time()
            self._thread = threading.Thread(target=self._work, args=(run, list(targets), path), daemon=True)
            self._thread.start()
        except Exception as error:
            self.log("no cut search: %s" % error)

    def answer(self, move):
        """OK on one of the two buttons, or Back (keeps the time). True when a panel was open."""
        with self._lock:
            if not self.showing:
                return False
            self.showing = False
            target, cut = self._target, self._cut
            self._show("")
            self._focus_back()
        try:
            if move and target.alive():
                target.move(cut.time)
                self.log("moved to the cut: %.3f -> %.3f" % (target.was, cut.time))
        finally:
            self._answered.set()
        return True

    def stop(self):
        self._stopped = True
        self._run += 1
        self._answered.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(1.5)  # ffmpeg is stopped within a fraction of a second
        try:
            segment_cuts.clear_pictures(picture_folder())
        except Exception:
            pass

    # -- the background --------------------------------------------------------

    def _wanted(self):
        try:
            return self.addon().getSetting(SETTING) != "false"
        except Exception:
            return False

    def _over(self, run):
        return self._stopped or run != self._run or getattr(self.editor, "_closing", False)

    def _work(self, run, targets, path):
        try:
            ffmpeg = segment_cuts.find_ffmpeg()
            if not ffmpeg:
                self._say_what_is_missing(run)
                return
            folder = picture_folder()
            segment_cuts.clear_pictures(folder)
            for target in targets:
                if self._over(run):
                    return
                if not target.alive():
                    continue
                self._look_and_offer(run, target, path, ffmpeg, folder)
        except Exception as error:
            self.log("cut search failed: %r" % error)
        finally:
            self._show("", run)

    def _look_and_offer(self, run, target, path, ffmpeg, folder):
        import xbmc

        text = self.editor._T
        when = lay.clock_tenths(target.was)
        words = {"start": (49328, "Start set at %s. Looking for a cut…"), "end": (49329, "End set at %s. Looking for a cut…"),
                 "split": (49340, "Split at %s. Looking for a cut…")}[target.edge]
        self._show("look", run, line=text(words[0], words[1], when))
        duration = float(self.editor._get_playback_duration_seconds() or 0.0)
        low, high = target.bounds(duration)
        cut = self.search(path, target.was, target.edge, duration=duration, low=low, high=high,
                          heavy=is_heavy(xbmc.getInfoLabel("VideoPlayer.VideoResolution")), folder=folder,
                          cancelled=lambda: self._over(run), ffmpeg=ffmpeg, log=self.log)
        self._show("", run)
        if cut is None or not target.alive() or not self._wait_for_a_pause(run) or not target.alive():
            return
        self._offer(run, target, cut)

    def _wait_for_a_pause(self, run):
        """Until no key was pressed for a moment and no other window lies over the editor. False = not any more."""
        until = time.time() + 30.0
        while time.time() < until:
            if self._over(run):
                return False
            if time.time() - self._last_key >= QUIET_KEYS and self.editor._is_top_window():
                return True
            time.sleep(0.1)
        return False

    def _offer(self, run, target, cut):
        text = self.editor._T
        away = "%.1f" % abs(cut.time - target.was)
        when = lay.clock_tenths(cut.time)
        title = (text(49330, "Cut %s s earlier, at %s", away, when) if cut.time < target.was
                 else text(49331, "Cut %s s later, at %s", away, when))
        kind = {"both": (49332, "Black and quiet."), "black": (49333, "Black picture."), "quiet": (49334, "Quiet, and a new picture.")}[cut.kind]
        with self._lock:
            if self._over(run):
                return
            self._answered.clear()
            self._target, self._cut = target, cut
            self.showing = True
            try:
                for cid, words in ((lay.CUT_MOVE_ID, text(49341, "Move to %s", when)),
                                   (lay.CUT_KEEP_ID, text(49342, "Keep %s", lay.clock_tenths(target.was)))):
                    self.editor._set_button_label_font(self.editor.getControl(cid), words)
                self._focus_before = self.editor.getFocusId()
            except Exception as error:
                self.log("cut offer: %r" % error)
            self._show("offer", run, title="[B]%s[/B]" % title, line="%s %s" % (text(*kind), target.words(text)),
                       before=cut.before, after=cut.after, hint=text(49343, "[B]OK[/B]  moves it there      [B]Back[/B]  keeps your time"))
            self.editor._place_cut_mark(cut.time)
        # a control that is not drawn yet does not take the focus: until it has it
        for _ in range(20):
            with self._lock:
                if not self.showing or self._over(run):
                    return
                try:
                    if self.editor.getFocusId() in (lay.CUT_MOVE_ID, lay.CUT_KEEP_ID):
                        break
                    self.editor.setFocusId(lay.CUT_MOVE_ID)
                except Exception:
                    pass
            time.sleep(0.05)
        while self.showing and not self._over(run):
            self._answered.wait(0.5)

    # -- on the screen ---------------------------------------------------------

    def _show(self, state, run=None, title="", line="", before="", after="", hint=""):
        """What the panel shows; ``run``: only while that run is the latest one."""
        with self._lock:
            if run is None or not self._over(run):
                self._write(state, title, line, before, after, hint)

    def _write(self, state, title, line, before, after, hint):
        editor = self.editor
        try:
            if state:
                for name, value in (("ed_cut_title", title), ("ed_cut_line", line), ("ed_cut_before", before), ("ed_cut_after", after)):
                    editor.setProperty(name, value)
            editor.setProperty("ed_cut", state)
            if hint:
                editor.setProperty("ed_hint", hint)
            if state != "offer":
                editor._place_cut_mark(None)
        except Exception:
            pass

    def _focus_back(self):
        editor = self.editor
        try:
            editor._write_editor_words()  # the hint line says again what it said
        except Exception:
            pass
        try:
            editor.setFocusId(int(self._focus_before or 5018))
        except Exception:
            pass

    def _say_what_is_missing(self, run):
        import xbmcgui

        home = xbmcgui.Window(10000)
        if home.getProperty(TOLD):
            return
        home.setProperty(TOLD, "true")
        text = self.editor._T
        self._show("need", run, title="[B]%s[/B]" % text(49344, "Cuts need the add-on FFmpeg Tools"),
                   line=text(49345, "CoreELEC and LibreELEC have it in their own add-on repository."))
        until = time.time() + NEED_SECONDS
        while time.time() < until and not self._over(run):
            time.sleep(0.1)
