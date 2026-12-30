# -*- coding: utf-8 -*-
"""When a show goes on: the date of its next episode, from TMDB, for the popup after its last episode in the library.

Asked once per show and kept for some hours. Without a TMDB key, without an answer or without a date the popup says
what it said before.
"""

from __future__ import annotations

import datetime
import re
import time

from next_episode_show_end import UP_TO_DATE, is_show_end
from remote_http import jsonrpc, normalize_imdb_id, normalize_numeric_id
from remote_tmdb import _get_tmdb_api_key, _tmdb_api3_json, _tmdb_search_tv_show_id
from settings_utils import get_localized, log

KEY_AIR_DATE = "next_episode_air_date"
KEEP_SECONDS = 6 * 3600.0
_KNOWN = {}  # tvshowid -> (when, answer of TMDB)
_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
           "December")
# Kodi's own names of the days and the months, in its language
_FIRST_WEEKDAY, _FIRST_MONTH = 11, 21


def _details(method, params, key) -> dict:
    return ((jsonrpc(method, params, log_errors=False) or {}).get("result") or {}).get(key) or {}


def show_number(tvshowid, api_key):
    """The TMDB number of a show of the library: its own, else found by its IMDb or TVDB number, else by name."""
    show = _details("VideoLibrary.GetTVShowDetails",
                    {"tvshowid": tvshowid, "properties": ["title", "year", "uniqueid", "imdbnumber"]}, "tvshowdetails")
    ids = show.get("uniqueid") if isinstance(show.get("uniqueid"), dict) else {}
    number = normalize_numeric_id(ids.get("tmdb"))
    if number:
        return number
    for value, source in ((normalize_imdb_id(ids.get("imdb") or show.get("imdbnumber")), "imdb_id"),
                          (normalize_numeric_id(ids.get("tvdb")), "tvdb_id")):
        if not value:
            continue
        found = _tmdb_api3_json("/find/%s" % value, api_key, {"external_source": source})
        for row in (found.get("tv_results") or []) if isinstance(found, dict) else []:
            if normalize_numeric_id(row.get("id")):
                return normalize_numeric_id(row["id"])
    return _tmdb_search_tv_show_id(show.get("title") or show.get("label") or "", api_key, show.get("year"))


def parse_date(value):
    try:
        return datetime.date(*(int(part) for part in str(value or "")[:10].split("-")))
    except (TypeError, ValueError):
        return None


def pick(show, aired, today):
    """What to say of a show TMDB knows: ``{"date": date, "out": False}`` for the next episode, with ``out`` when a
    newer one than the last of the library (``aired``: its date) can be seen already; None when nothing is known."""
    last = parse_date(((show or {}).get("last_episode_to_air") or {}).get("air_date"))
    # a day of play: the same evening has two dates on two sides of the world
    if last and aired and last <= today and last > aired + datetime.timedelta(days=1):
        return {"date": last, "out": True}
    coming = parse_date(((show or {}).get("next_episode_to_air") or {}).get("air_date"))
    return {"date": coming, "out": False} if coming and coming >= today else None


def add(item, current, today=None) -> None:
    """Put ``airs`` on the ``show_end`` part of ``item`` when the show goes on and TMDB knows a date. Never raises."""
    if not is_show_end(item) or item["show_end"].get("state") != UP_TO_DATE or not item["show_end"].get("tvshowid"):
        return
    tvshowid = item["show_end"]["tvshowid"]
    try:
        when, show = _KNOWN.get(tvshowid, (None, None))
        if when is None or time.monotonic() - when > KEEP_SECONDS:
            api_key = _get_tmdb_api_key()
            if not api_key:
                log("Next episode: no date for %s, there is no TMDB API key" % item["show_end"].get("show"))
                return
            number = show_number(tvshowid, api_key)
            show = _tmdb_api3_json("/tv/%d" % int(number), api_key) if number else {}
            if not isinstance(show, dict):
                return  # no answer: ask again next time
            _KNOWN[tvshowid] = (time.monotonic(), show)
        episode = _details("VideoLibrary.GetEpisodeDetails",
                           {"episodeid": current["id"], "properties": ["firstaired"]}, "episodedetails") if (current or {}).get("id") else {}
        found = pick(show, parse_date(episode.get("firstaired")), today or datetime.date.today())
        if found:
            item["show_end"]["airs"] = found
        log("Next episode: %s goes on: %s" % (item["show_end"].get("show"), "%s%s" % (
            found["date"], " (out already)" if found["out"] else "") if found else "no date known"))
    except Exception as exc:
        log("Next episode: the date of the next one could not be read: %s" % exc)


# ----------------------------------------------------------------------------------------------- words
def _region() -> str:
    """How Kodi writes a long date, without the year: ``%A, %d %B``."""
    try:
        import xbmc

        shape = str(xbmc.getRegion("datelong") or "")
    except Exception:
        shape = ""
    shape = re.sub(r"%[YyG]\s*\u5e74\s*", "", shape)  # the year first, as in Chinese and Japanese
    shape = re.sub(r"[\s,./-]*(?:\bde[l]?\s+)?%[YyG]\.?", "", shape).strip(" ,/-")
    shape = re.sub(r"%d%d(?!%)", "%d", shape)  # Kodi turns DD into two of them
    return shape if "%B" in shape and shape.count("%d") + shape.count("%e") == 1 else "%A %d %B"


def _name(number, english) -> str:
    try:
        import xbmc

        text = xbmc.getLocalizedString(number)
    except Exception:
        text = ""
    return text if isinstance(text, str) and text else english


def long_date(date) -> str:
    """``Friday, 8 January``, the way Kodi writes dates in the language and region it is set to."""
    parts = {"%A": _name(_FIRST_WEEKDAY + date.weekday(), _WEEKDAYS[date.weekday()]),
             "%B": _name(_FIRST_MONTH + date.month - 1, _MONTHS[date.month - 1]), "%d": str(date.day), "%e": str(date.day)}
    return re.sub(r"%[ABde]", lambda found: parts[found.group(0)], _region())


def line(addon, item) -> str:
    """``Next episode: Friday, 8 January``, or "" when no date is known."""
    found = item["show_end"].get("airs")
    if not found:
        return ""
    text = get_localized(addon, 49472, "A newer episode aired on %s") if found["out"] else get_localized(
        addon, 49471, "Next episode: %s")
    return text % long_date(found["date"])
