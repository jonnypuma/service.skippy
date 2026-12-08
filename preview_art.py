# -*- coding: utf-8 -*-
"""A picture of the library for the Studios' previews: Background Fanart shows a real show's fanart
(the one watched last), else a film's, else Skippy's own picture."""

from __future__ import annotations

_FOUND = {}


def library_fanart(fallback="") -> str:
    """The fanart of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    if "fanart" not in _FOUND:
        _FOUND["fanart"] = _look_up("fanart")
    return _FOUND["fanart"] or fallback


def library_poster(fallback="") -> str:
    """The poster of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    if "poster" not in _FOUND:
        _FOUND["poster"] = _look_up("poster")
    return _FOUND["poster"] or fallback


def _look_up(kind="fanart") -> str:
    try:
        from remote_http import jsonrpc
    except Exception:
        return ""
    for method, key in (("VideoLibrary.GetTVShows", "tvshows"), ("VideoLibrary.GetMovies", "movies")):
        try:
            found = jsonrpc(method, {"properties": ["art"], "limits": {"start": 0, "end": 25},
                                     "sort": {"method": "lastplayed", "order": "descending"}}, log_errors=False) or {}
        except Exception:
            continue
        for item in (found.get("result") or {}).get(key) or []:
            found = (item.get("art") or {}).get(kind)
            if found:
                return found
    return ""
