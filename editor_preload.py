# -*- coding: utf-8 -*-
"""The segment editor opens from the service, which has it loaded already (8.36.8).

A key press runs ``RunScript(service.skippy,open_segment_editor)``: a new Python interpreter that had to load
the editor's modules and read the skin's fonts before it could draw anything, every time, and longer while the
box was busy with a 4K video. Now the service loads all of that when a video starts (``preload``), and the
RunScript only tells it to open the editor (``ask_service``): a ``JSONRPC.NotifyAll`` that the service answers
on a Home window property within a moment. When no answer comes (the service is not running, or busy), the
RunScript opens the editor itself as before, and tells the service so that it does not open a second one.
"""
from __future__ import annotations

import json
import threading
import time

ADDON_ID = "service.skippy"
MESSAGE = "open_segment_editor"
ACK_PROPERTY = "skippy_editor_ack"      # the service took the request with this token
CLAIM_PROPERTY = "skippy_editor_claim"  # the RunScript gave up waiting and opens the editor itself
ANSWER_SECONDS = 0.8

_preloaded = False
_lock = threading.Lock()


def _log(message):
    try:
        from segment_editor_utils import log_always

        log_always(message)
    except Exception:
        pass


def _load():
    started = time.time()
    try:
        import segment_editor_dialog  # noqa: F401  (with its layout, parser and style modules)
        import segment_editor_session  # noqa: F401
        import skip_canvas_draw
        import video_stage  # noqa: F401

        skip_canvas_draw.read_fonts()  # the editor's large title and small labels read the skin's sizes
        _log("Segment editor preloaded in %d ms" % ((time.time() - started) * 1000))
    except Exception as exc:
        _log("Segment editor preload failed: %s" % exc)


def preload():
    """Load the editor in the background, once per service run (a video started)."""
    global _preloaded
    with _lock:
        if _preloaded:
            return
        _preloaded = True
    threading.Thread(target=_load, name="skippy-editor-preload", daemon=True).start()


def is_request(method) -> bool:
    return (method or "").endswith(MESSAGE)


def _token_of(data) -> str:
    try:
        value = json.loads(data) if isinstance(data, str) else data
        return str((value or {}).get("token") or "")
    except Exception:
        return ""


def take_request(data) -> bool:
    """Service side: answer the RunScript and open the editor on a thread of the service. False when the
    RunScript has already given up and opens it itself."""
    import xbmcgui

    token = _token_of(data)
    home = xbmcgui.Window(10000)
    if token and home.getProperty(CLAIM_PROPERTY) == token:
        _log("Segment editor request %s: opened by the key press itself" % token)
        return False
    if token:
        home.setProperty(ACK_PROPERTY, token)

    def run():
        from segment_editor_session import open_segment_editor

        open_segment_editor()

    threading.Thread(target=run, name="skippy-editor", daemon=True).start()
    return True


def ask_service() -> bool:
    """RunScript side: True when the service took the request and opens the editor."""
    import xbmc
    import xbmcgui

    token = "%.6f" % time.time()
    home = xbmcgui.Window(10000)
    request = {"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.NotifyAll",
               "params": {"sender": ADDON_ID, "message": MESSAGE, "data": {"token": token}}}
    try:
        xbmc.executeJSONRPC(json.dumps(request))
    except Exception:
        return False
    end = time.time() + ANSWER_SECONDS
    while time.time() < end:
        if home.getProperty(ACK_PROPERTY) == token:
            return True
        xbmc.sleep(20)
    home.setProperty(CLAIM_PROPERTY, token)
    # the answer may have come just as the wait ended
    return home.getProperty(ACK_PROPERTY) == token
