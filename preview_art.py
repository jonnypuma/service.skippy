# -*- coding: utf-8 -*-
"""A picture of the library for the Studios' previews: Background Fanart shows a real show's fanart
(the one watched last), else a film's, else Skippy's own picture."""

from __future__ import annotations

_FOUND = {}


def library_fanart(fallback="") -> str:
    """The fanart of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    if "path" not in _FOUND:
        _FOUND["path"] = _look_up()
    return _FOUND["path"] or fallback


def _look_up() -> str:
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
            fanart = (item.get("art") or {}).get("fanart")
            if fanart:
                return fanart
    return ""
