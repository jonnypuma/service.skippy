# -*- coding: utf-8 -*-
"""The Segment Marker's marks on a thin seek bar along the foot of the playing video.

After the first press the bar shows where the segment starts and how far it runs to now; after a save it shows
the saved segment in its type's colour. It is drawn with plain picture and label controls added to the full-screen
video window (12005), not a dialog, so it never takes a key: seeking, the OSD and the second press stay with Kodi.

It only shows while no marker or editor dialog is open, and never for long: ``SHOW`` seconds after a press, a save
or a seek (seeking while a start is marked brings it back, so the end can be found against it).

``plan`` decides what to show from plain values and is tested without Kodi; ``MarkerOverlay`` draws it.
"""

from __future__ import annotations

import threading
import time

PROP_START = "skippy_marker_start"
PROP_PATH = "skippy_marker_path"
PROP_STAMP = "skippy_marker_pending_ts"
PROP_SAVED = "skippy_marker_saved"  # "start|end|label|time" of the last save
PROP_MODAL = "skippy_marker_modal_open"
SETTING = "segment_marker_overlay"
SETTING_SECONDS = "segment_marker_overlay_seconds"
DEFAULT_SECONDS = 8
VIDEO_WINDOW = 12005
NEUTRAL = "FFFFFFFF"

# where it sits, in 1920 x 1080 units (scaled to the window's own)
LEFT, RIGHT, TRACK_Y, TRACK_H = 96.0, 1824.0, 1020.0, 6.0
SHADE_Y = 948.0
TICK_W, TICK_H = 4.0, 26.0
LABEL_Y, LABEL_H = 978.0, 32.0


def clock(seconds) -> str:
    seconds = max(0, int(seconds))
    if seconds >= 3600:
        return "%d:%02d:%02d" % (seconds // 3600, seconds // 60 % 60, seconds % 60)
    return "%d:%02d" % (seconds // 60, seconds % 60)


def parse_saved(text):
    """``(start, end, label, when)`` from the saved property, or None."""
    try:
        start, end, label, when = str(text).split("|", 3)
        return float(start), float(end), label, float(when)
    except (TypeError, ValueError):
        return None


def plan(now, *, start=None, path="", stamp=0.0, saved=None, playing="", position=0.0, total=0.0,
         dialogs_open=False, seeking_until=0.0, show_for=DEFAULT_SECONDS):
    """What the bar shows now: ``{"start", "end", "label", "saved"}`` or None.

    ``start`` / ``path`` / ``stamp``: the marked start (from the first press), ``saved``: ``parse_saved`` of the last
    save, ``seeking_until``: when the last seek (or OSD) stopped counting as one."""
    if dialogs_open or not playing or total <= 0:
        return None
    if saved is not None:
        s_start, s_end, label, when = saved
        if now - when <= show_for:
            return {"start": s_start, "end": s_end, "label": label, "saved": True}
    if start is not None and path == playing:
        if now - stamp <= show_for or now <= seeking_until + show_for:
            return {"start": start, "end": max(start, position), "label": "", "saved": False}
    return None


def _x(seconds, total) -> float:
    return LEFT + (RIGHT - LEFT) * max(0.0, min(1.0, seconds / total if total else 0.0))


def _shown_name(label):
    from settings_utils import format_segment_label_for_ui

    return format_segment_label_for_ui(label)


def layout(shown, total, start_word="Start", saved_word="saved") -> dict:
    """The boxes (1920 x 1080 units) and words of the bar for ``plan``'s answer."""
    x0, x1 = _x(shown["start"], total), _x(shown["end"], total)
    if shown["saved"]:
        words = "%s  %s – %s  %s" % (_shown_name(shown["label"]), clock(shown["start"]), clock(shown["end"]), saved_word)
        right = ""
    else:
        words = "%s %s" % (start_word, clock(shown["start"]))
        right = clock(shown["end"])
    return {
        "track": (LEFT, TRACK_Y, RIGHT - LEFT, TRACK_H),
        "span": (x0, TRACK_Y - 2, max(TICK_W, x1 - x0), TRACK_H + 4),
        "tick_start": (x0 - TICK_W / 2, TRACK_Y - (TICK_H - TRACK_H) / 2, TICK_W, TICK_H),
        "tick_end": (x1 - TICK_W / 2, TRACK_Y - (TICK_H - TRACK_H) / 2, TICK_W, TICK_H),
        "left_label": (max(LEFT, min(x0 - 4, RIGHT - 600)), LABEL_Y, 600, LABEL_H, words),
        # the time of the playhead after its tick, clear of the start's words
        "right_label": (min(max(x1 + 10, x0 + _words_w(words) + 24), RIGHT - 200), LABEL_Y, 200, LABEL_H, right),
    }


def _words_w(words) -> float:
    return 13.0 * len(words)  # about what a 24 px font needs per character


def colour_of(label) -> str:
    try:
        from segment_editor_layout import CHIP_COLORS, chip_key

        rgb = CHIP_COLORS.get(chip_key(label or ""), "")
        return "FF" + rgb if rgb else "FFE8B04B"
    except Exception:
        return "FFE8B04B"


class MarkerOverlay(threading.Thread):
    """Runs in the service: watches the marker's properties and draws the bar on the video window."""

    TICK = 0.25

    def __init__(self, monitor, addon_getter):
        super().__init__(name="skippy-marker-overlay", daemon=True)
        self.monitor = monitor
        self.addon_getter = addon_getter
        self.controls = None
        self.window = None
        self.seeking_until = 0.0
        self._last_settings = (0.0, False, DEFAULT_SECONDS)

    # --- reading ----------------------------------------------------------------------------------
    def _settings(self):
        when, on, seconds = self._last_settings
        if time.time() - when < 5:
            return on, seconds
        try:
            from settings_utils import addon_get_bool

            addon = self.addon_getter()
            on = addon_get_bool(addon, SETTING, True) and addon_get_bool(addon, "segment_marker_enabled", False)
            try:
                seconds = int(addon.getSetting(SETTING_SECONDS) or DEFAULT_SECONDS)
            except ValueError:
                seconds = DEFAULT_SECONDS
        except Exception:
            on, seconds = False, DEFAULT_SECONDS
        self._last_settings = (time.time(), on, max(2, min(60, seconds)))
        return on, self._last_settings[2]

    def _state(self, show_for):
        import xbmc
        import xbmcgui

        home = xbmcgui.Window(10000)
        start = home.getProperty(PROP_START)
        try:
            start = float(start) if start else None
        except ValueError:
            start = None
        try:
            stamp = float(home.getProperty(PROP_STAMP) or 0)
        except ValueError:
            stamp = 0.0
        player = xbmc.Player()
        playing, position, total = "", 0.0, 0.0
        if player.isPlayingVideo():
            try:
                playing = player.getPlayingFile()
                position, total = player.getTime(), player.getTotalTime()
            except Exception:
                playing = ""
        if xbmc.getCondVisibility("Player.Seeking | Player.Forwarding | Player.Rewinding | Player.HasPerformedSeek(1) | "
                                  "Window.IsVisible(videoosd) | Window.IsVisible(seekbar)"):
            self.seeking_until = time.time()
        from segment_editor_utils import segment_editor_modal_is_open

        from segment_editor_utils import MARKER_SECOND_PRESS_FLOW_PROP

        dialogs_open = (bool(home.getProperty(PROP_MODAL)) or bool(home.getProperty(MARKER_SECOND_PRESS_FLOW_PROP))
                        or segment_editor_modal_is_open()
                        or xbmcgui.getCurrentWindowId() != VIDEO_WINDOW
                        or xbmc.getCondVisibility("System.HasActiveModalDialog"))
        return plan(time.time(), start=start, path=home.getProperty(PROP_PATH), stamp=stamp,
                    saved=parse_saved(home.getProperty(PROP_SAVED)), playing=playing, position=position, total=total,
                    dialogs_open=dialogs_open, seeking_until=self.seeking_until, show_for=show_for), total

    # --- drawing ----------------------------------------------------------------------------------
    def _build(self):
        import os

        import xbmcgui

        from skip_canvas_draw import pick_font, read_fonts

        window = xbmcgui.Window(VIDEO_WINDOW)
        sx, sy = window.getWidth() / 1920.0, window.getHeight() / 1080.0
        media = os.path.join(self.addon_getter().getAddonInfo("path"), "resources", "skins", "default", "media")
        white = os.path.join(media, "white.png")
        font = pick_font(read_fonts(), 24)[0]

        def picture(colour):
            return xbmcgui.ControlImage(0, 0, 1, 1, white, colorDiffuse=colour)

        def label(align):
            return xbmcgui.ControlLabel(0, 0, 1, 1, "", font=font, textColor="FFFFFFFF", alignment=align)

        controls = {
            "shade": picture("90000000"),
            "track": picture("50FFFFFF"),
            "span": picture("FFE8B04B"),
            "tick_start": picture(NEUTRAL),
            "tick_end": picture(NEUTRAL),
            "left_label": label(0x00000000 | 0x00000004),  # left, centred up and down
            "right_label": label(0x00000000 | 0x00000004),
        }
        window.addControls(list(controls.values()))
        for control in controls.values():
            control.setVisible(False)
        self.window, self.controls, self.scale = window, controls, (sx, sy)

    def _remove(self):
        if self.controls and self.window is not None:
            try:
                self.window.removeControls(list(self.controls.values()))
            except Exception:
                pass
        self.controls = self.window = None

    def _hide(self):
        if self.controls:
            for control in self.controls.values():
                control.setVisible(False)

    def _draw(self, shown, total):
        if self.controls is None:
            self._build()
        from settings_utils import get_localized

        addon = self.addon_getter()
        boxes = layout(shown, total, get_localized(addon, 49292, "Start"), get_localized(addon, 49293, "saved"))
        sx, sy = self.scale
        colour = colour_of(shown["label"]) if shown["saved"] else "FFE8B04B"
        self.controls["span"].setColorDiffuse(colour)
        self.controls["shade"].setPosition(0, int(SHADE_Y * sy))
        self.controls["shade"].setWidth(int(1920 * sx))
        self.controls["shade"].setHeight(int((1080 - SHADE_Y) * sy))
        for name in ("track", "span", "tick_start", "tick_end"):
            x, y, w, h = boxes[name]
            control = self.controls[name]
            control.setPosition(int(x * sx), int(y * sy))
            control.setWidth(max(1, int(w * sx)))
            control.setHeight(max(1, int(h * sy)))
        for name in ("left_label", "right_label"):
            x, y, w, h, words = boxes[name]
            control = self.controls[name]
            control.setPosition(int(x * sx), int(y * sy))
            control.setWidth(int(w * sx))
            control.setHeight(int(h * sy))
            control.setLabel(words)
        self.controls["tick_end"].setVisible(True)
        for control in self.controls.values():
            control.setVisible(True)

    def run(self):
        import xbmcgui

        shown_before = None
        while not self.monitor.abortRequested():
            try:
                on, seconds = self._settings()
                shown, total = self._state(seconds) if on else (None, 0.0)
                if shown is None:
                    if shown_before is not None:
                        self._hide()
                    if self.controls is not None and xbmcgui.getCurrentWindowId() != VIDEO_WINDOW:
                        self._remove()  # the video window goes when playback ends
                else:
                    self._draw(shown, total)
                shown_before = shown
            except Exception:
                self._remove()
                shown_before = None
            if self.monitor.waitForAbort(self.TICK):
                break
        self._remove()


def start(monitor, addon_getter):
    overlay = MarkerOverlay(monitor, addon_getter)
    overlay.start()
    return overlay
