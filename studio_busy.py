# -*- coding: utf-8 -*-
"""Kodi's busy spinner while a Studio opens (8.36.7).

The Skip Studio and the Up Next Studio take a few seconds on a small box before their rows and live preview are
drawn: the spinner shows from the moment one is asked for until its first drawing is done, so the wait does not look
like nothing happened. ``show`` before the window is made; ``hide`` at the end of its onInit, and again (harmless)
after doModal in case the window never got that far.
"""

_SHOWN = {"on": False}


def show() -> None:
    try:
        import xbmc

        xbmc.executebuiltin("ActivateWindow(busydialognocancel)")
        _SHOWN["on"] = True
    except Exception:
        pass


def hide() -> None:
    if not _SHOWN["on"]:
        return
    _SHOWN["on"] = False
    try:
        import xbmc

        xbmc.executebuiltin("Dialog.Close(busydialognocancel,true)")
    except Exception:
        pass
