# -*- coding: utf-8 -*-
"""The Island after a skip: "Intro skipped" with Undo, for some seconds (the skip dialog's design Island only).

It takes the place of the "... skipped" message (setting ``show_toast_for_skipped_segment``). It runs on a thread of its
own: the service goes on, and its next question closes it. Undo goes back to where Skip was pressed; the segment counts
as declined then, so it is not asked about again, and the skip is taken out of the statistics.
"""

from __future__ import annotations

import dataclasses
import os
import threading
import time

import xbmc
import xbmcgui

import skip_canvas as cv
import skip_canvas_dialog as scd
import skip_canvas_draw as draw
import skip_layouts as sl
from addon_skin_resolution import reconcile_window_xml_skin_resolution
from settings_utils import addon_get_bool, addon_get_setting_text, get_localized, log, log_always

SHOWN_SECONDS = 6
DEAF_SECONDS = 0.6  # an OK that comes this soon was meant for the dialog before
BACK = (9, 10, 92, 216)
# A direction key is meant for the video: the message goes and hands it on.
HAND_ON = {1: "StepBack", 2: "StepForward", 3: "ChapterOrBigStepForward", 4: "ChapterOrBigStepBack"}


def wanted(addon) -> bool:
    """The Island is the design of the skip dialog, and messages about skipped segments are on."""
    return (sl.normalize_layout(addon_get_setting_text(addon, sl.KEY_LAYOUT, "")) == "Island"
            and addon_get_bool(addon, "show_toast_for_skipped_segment", True))


class SkippedIsland(xbmcgui.WindowXMLDialog):
    def __init__(self, *args, **kwargs):
        self._addon = kwargs.pop("addon")
        self._words = kwargs.pop("words")
        self._position = kwargs.pop("position", "")
        self._accent = kwargs.pop("accent", None)
        self._canvas = None
        self.undo = False
        self.closed = False
        self.opened = 0.0
        self._skin_resolution = None
        draw.reveal()
        super(SkippedIsland, self).__init__(*args, **kwargs)

    def onInit(self):
        try:
            draw.conceal()
            self._skin_resolution = reconcile_window_xml_skin_resolution(self, self._skin_resolution, control_ids=(cv.ID_PROBE,))
            addon = self._addon
            layout = next(item for item in sl.canvas_layouts() if item.name == "Island" and item.size == sl.SIZE_FULL)
            options = scd.options_from(
                lambda key, default: addon_get_setting_text(addon, key, default),
                lambda key, default: addon_get_bool(addon, key, default),
                layout, addon_get_setting_text(addon, sl.KEY_LOOK, sl.DEFAULT_SKIP_LOOK), self._position, self._accent)
            options = dataclasses.replace(options, size="After", close=False, pulse=False)
            folder = "720" if str(self._skin_resolution).startswith("720") else "1080"
            media = os.path.join(addon.getAddonInfo("path"), "resources", "skins", "default", "media")
            self._canvas = draw.Canvas(self, folder, media)
            self._canvas.draw(options, cv.Texts(kicker=self._words[0], skip=self._words[1], skip_word="", extras=None))
            self.setFocusId(cv.ID_SKIP)
            self._canvas.set_focus("skip")
            draw.settle()
        except Exception as exc:
            log("Island: the message after a skip could not be drawn: %s" % exc)
            self.closed = True
        finally:
            draw.reveal()
            self.setProperty("skippy_dialog_ready", "true")
            self.opened = time.monotonic()

    def _soon(self) -> bool:
        return not self.opened or time.monotonic() - self.opened < DEAF_SECONDS

    def onClick(self, controlId):
        if int(controlId) == cv.ID_SKIP and not self._soon():
            self.undo = self.closed = True

    def onAction(self, action):
        aid = action.getId()
        if aid in BACK:
            self.closed = True
        elif aid in HAND_ON and not self.closed:
            self.closed = True
            xbmc.executebuiltin("Action(%s)" % HAND_ON[aid])

    def leave(self):
        self.closed = True
        try:
            if self._canvas is not None:
                scd.leave(self, self._canvas, False)
        except Exception:
            pass
        draw.reveal()
        self.close()


def show(ctx, addon, label, position, accent, go_back) -> bool:
    """Show the message on a thread of its own. ``go_back`` is called when Undo is pressed. False when this design does
    not have it (the caller shows its usual message)."""
    try:
        if not wanted(addon):
            return False
    except Exception:
        return False
    words = (get_localized(addon, 43004, "%s skipped", label), get_localized(addon, 49374, "Undo"))

    def work():
        window = None
        try:
            player, abort = ctx.player, xbmc.Monitor()
            video = player.getPlayingFile()
            window = SkippedIsland(cv.XML, addon.getAddonInfo("path"), "default", addon=addon, words=words, position=position,
                                   accent=accent)
            window.show()
            started = time.monotonic()
            while not window.closed and not abort.abortRequested():
                xbmc.sleep(50)  # (the window's keys arrive while this thread sleeps)
                shown = time.monotonic() - (window.opened or started)
                if shown > SHOWN_SECONDS or getattr(ctx.monitor, "skip_dialog_modal_active", False):
                    break
                if not player.isPlaying() or player.getPlayingFile() != video:
                    break
            window.leave()
            if window.undo:
                log_always("Island: Undo pressed, back to before the skip")
                go_back()
        except Exception as exc:
            log("Island: the message after a skip failed: %s" % exc)
            draw.reveal()
        finally:
            del window

    threading.Thread(target=work, name="skippy-island-after", daemon=True).start()
    return True
