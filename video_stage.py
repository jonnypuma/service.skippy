# -*- coding: utf-8 -*-
"""The playing video, small, under a dialog: Takeover + video (Up Next) and the segment editor's small video.

Kodi draws a video in a ``videowindow`` control at that control's size only while its full-screen video
window is not the active one. Over full-screen video, a dialog's video window only shows the piece of the
full picture that lies behind it (tried in 8.31.0). So a plain window (a ``WindowXML``, not a dialog) is
opened first: it has the video window at the same place as the dialog's, and while it is the active window
the video is drawn small. The dialog then opens over it. When the dialog closes, the window closes too and a
video that still plays gets the whole screen back.

A modal dialog keeps Kodi from activating another window, so the window must open before the dialog does
(the segment editor reopens itself to switch). For the same reason Kodi's own video controls are closed first:
a key that opens the editor works while they are up too.

A box that shows the video on a layer of its own (Amlogic: CoreELEC) fits that layer to its place when the next
frame comes. A paused video has none, so it is moved on by one frame, when it becomes small and when it gets the
whole screen back.
"""

from __future__ import annotations

import xbmc
import xbmcgui

from settings_utils import log

FULLSCREEN_VIDEO = 12005
# Kodi's dialogs over a playing video, by the names its built-ins know. While one is up, no window can be opened.
VIDEO_DIALOGS = ("osdvideosettings", "osdaudiosettings", "osdsubtitlesettings", "osdcmssettings", "videobookmarks",
                 "subtitlesearch", "pvrosdchannels", "pvrchannelguide", "videoosd")
STEP_MS = 25
SETTLE_MS = 150  # until Kodi has drawn the window that says where the video goes
FANART_PROPERTY = "skippy_stage_fanart"  # on the Home window: the picture the stage shows (else it is black)


def _modal() -> bool:
    return bool(xbmc.getCondVisibility("System.HasActiveModalDialog"))


def close_video_dialogs() -> bool:
    """Close Kodi's own dialogs over the video. True when no modal dialog is left that would stop a window."""
    if not _modal():
        return True
    for name in VIDEO_DIALOGS:
        if xbmc.getCondVisibility("Window.IsActive(%s)" % name):
            xbmc.executebuiltin("Dialog.Close(%s,true)" % name, True)
    for _ in range(20):
        if not _modal():
            return True
        xbmc.sleep(STEP_MS)
    return False


def fit_paused_video() -> bool:
    """Show the next frame of a paused video, so that it takes the size of the window that is open now."""
    try:
        if not (xbmc.Player().isPlayingVideo() and xbmc.getCondVisibility("Player.Paused")):
            return False
        xbmc.sleep(SETTLE_MS)
        xbmc.executebuiltin("PlayerControl(FrameAdvance(1))")
        return True
    except Exception as exc:
        log("Video stage: the paused video could not be fitted: %s" % exc)
        return False


def open_stage(addon, xml_name, fanart=""):
    """Open the plain window ``xml_name`` (a file of Skippy's skin folder) without waiting on it, while a video
    plays. Returns the window, or None when nothing plays or it could not be opened."""
    try:
        if not xbmc.Player().isPlayingVideo():
            return None
        free = close_video_dialogs()
        xbmcgui.Window(10000).setProperty(FANART_PROPERTY, fanart or "")
        stage = xbmcgui.WindowXML(xml_name, addon.getAddonInfo("path"), "default", "1080i")
        stage.show()
        # until Kodi has it as the active window, so the dialog comes over it
        for _ in range(40 if free else 8):
            if xbmcgui.getCurrentWindowId() != FULLSCREEN_VIDEO:
                break
            xbmc.sleep(STEP_MS)
        else:
            log("Video stage %s was refused: another dialog is open. The video stays at full size" % xml_name)
            _drop(stage)
            return None
        log("Video stage %s open (window %s)" % (xml_name, xbmcgui.getCurrentWindowId()))
        fit_paused_video()
        return stage
    except Exception as exc:
        log("Video stage %s could not be opened: %s" % (xml_name, exc))
        return None


def _drop(stage) -> None:
    try:
        stage.close()
    except Exception:
        pass
    try:
        xbmcgui.Window(10000).clearProperty(FANART_PROPERTY)
    except Exception:
        pass


def close_stage(stage) -> None:
    """Close the plain window and give a video that still plays the whole screen back."""
    if stage is None:
        return
    _drop(stage)
    del stage
    try:
        if not xbmc.Player().isPlayingVideo():
            return
        if xbmcgui.getCurrentWindowId() != FULLSCREEN_VIDEO:
            xbmc.executebuiltin("ActivateWindow(fullscreenvideo)", True)
        for _ in range(20):
            if xbmcgui.getCurrentWindowId() == FULLSCREEN_VIDEO:
                break
            xbmc.sleep(STEP_MS)
        fit_paused_video()
    except Exception:
        pass
