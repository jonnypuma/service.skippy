# -*- coding: utf-8 -*-
"""A picture of the library for the Studios' previews: Background Fanart shows a real show's fanart
(the one watched last), else a film's, else Skippy's own picture."""

from __future__ import annotations

_FOUND = {}  # "fanart" and "poster", once looked for


def library_fanart(fallback="") -> str:
    """The fanart of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    return _art("fanart") or fallback


def library_poster(fallback="") -> str:
    """The poster of the TV show (else film) played most recently; ``fallback`` when the library has none."""
    return _art("poster") or fallback


def _art(kind) -> str:
    if kind not in _FOUND:
        _FOUND.update(_look_up())
    return _FOUND[kind]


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
