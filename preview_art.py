# -*- coding: utf-8 -*-
"""A picture of the library for the Studios' previews: Background Fanart shows a real show's fanart
(the one watched last), else a film's, else Skippy's own picture."""

from __future__ import annotations

import threading

WAIT_S = 0.6  # a library that is busy (just after a film) takes seconds to answer: a Studio does not wait for that
_FOUND = {}  # "fanart" and "poster", once the library has answered
_GIVEN = {}  # the stand-in a caller got because the answer was late
_ASKING = []  # the thread that asks, while it does


def library_fanart(fallback="") -> str:
    """The fanart of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    return _picture("fanart", fallback)


def library_poster(fallback="") -> str:
    """The poster of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    return _picture("poster", fallback)


def _picture(kind, fallback) -> str:
    if kind not in _FOUND:
        if not _ASKING:
            asking = threading.Thread(target=_ask, name="skippy-preview-art", daemon=True)
            _ASKING.append(asking)
            asking.start()
            asking.join(WAIT_S)
        if kind not in _FOUND:
            _GIVEN[kind] = fallback
            return fallback
    return _FOUND[kind] or fallback


def _ask() -> None:
    try:
        _FOUND.update(_look_up())
    finally:
        del _ASKING[:]


def came_late(texts) -> bool:
    """The library has answered since ``texts`` got a stand-in from here."""
    return any(_FOUND.get(kind) and getattr(texts, kind, None) == given for kind, given in list(_GIVEN.items()))


def fill(texts) -> None:
    """Put the pictures that came late in ``texts``."""
    for kind, given in list(_GIVEN.items()):
        if _FOUND.get(kind) and getattr(texts, kind, None) == given:
            setattr(texts, kind, _FOUND[kind])


def _look_up() -> dict:
    """Both pictures from one question: a large library takes most of a second to answer it."""
    out = {"fanart": "", "poster": ""}
    try:
        from remote_http import jsonrpc
    except Exception:
        return out
    for method, key in (("VideoLibrary.GetTVShows", "tvshows"), ("VideoLibrary.GetMovies", "movies")):
        try:
            found = jsonrpc(method, {"properties": ["art"], "limits": {"start": 0, "end": 25},
                                     "sort": {"method": "lastplayed", "order": "descending"}}, log_errors=False) or {}
        except Exception:
            continue
        for item in (found.get("result") or {}).get(key) or []:
            for kind in out:
                out[kind] = out[kind] or (item.get("art") or {}).get(kind) or ""
            if all(out.values()):
                return out
    return out
