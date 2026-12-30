# -*- coding: utf-8 -*-
"""After a movie that nothing follows: up to three movies of the library that have not been watched, to choose from.

``find`` answers with the first of them, like ``next_episode_lookup`` does for the next movie of a collection, and
the others in its ``ideas``. They share a genre with the movie that plays; after one for the family only such movies
are offered. Nothing here ever starts by itself.
"""

from __future__ import annotations

import dataclasses
import random
import unicodedata
from typing import Optional

from next_episode_lookup import _MOVIE_SET_PROPERTIES, _positive_int, _movie_order, episode_label, movie_item
from next_episode_show_end import counting_words
from remote_http import jsonrpc, parse_int
from settings_utils import get_localized

KEY_IDEAS = "next_episode_movie_ideas"
COUNT = 3
UNWATCHED = {"field": "playcount", "operator": "is", "value": "0"}
# the genre for the whole family, as the scrapers write it in the languages of this add-on (without accents)
FAMILY = ("fami", "children", "kids", "kinder", "barn", "enfant", "infantil", "bambin", "\u03bf\u03b9\u03ba\u03bf\u03b3\u03b5\u03bd")


def is_ideas(item) -> bool:
    return isinstance(item, dict) and isinstance(item.get("ideas"), (list, tuple))


def queue_of(item) -> list:
    """The movies to choose from, the one the popup starts on first."""
    return [item] + list(item["ideas"])


def _rpc(method, params) -> dict:
    return (jsonrpc(method, params, log_errors=False) or {}).get("result") or {}


def _genres(row) -> set:
    found = row.get("genre") or ()
    return {str(name).strip().casefold() for name in ([found] if isinstance(found, str) else found) if str(name).strip()}


def _for_family(genres) -> bool:
    plain = ("".join(ch for ch in unicodedata.normalize("NFKD", name) if not unicodedata.combining(ch)) for name in genres)
    return any(name.startswith(FAMILY) for name in plain)


def choose(rows, current, genres, chance=random.random) -> list:
    """Up to ``COUNT`` of the unwatched ``rows``, the best match first.

    Of a collection only the first movie still to watch counts. The more genres it shares, the better; its rating
    and some chance decide between equals, so that it is not the same three every time.
    """
    genres = {name.casefold() for name in genres or ()}
    family, seen, found = _for_family(genres), set(), []
    for row in sorted((row for row in rows or () if _positive_int(row.get("movieid"))), key=_movie_order):
        if row["movieid"] == current.get("id") or (current.get("file") and row.get("file") == current["file"]):
            continue
        if (parse_int(row.get("playcount")) or 0) > 0:
            continue
        collection = _positive_int(row.get("setid"))
        if collection in seen:
            continue  # part 3 is no idea while part 2 has not been watched
        if collection:
            seen.add(collection)
        mine = _genres(row)
        if family and not _for_family(mine):
            continue
        try:
            rating = min(10.0, max(0.0, float(row.get("rating") or 0))) / 10.0
        except (TypeError, ValueError):
            rating = 0.0
        shared = len(genres & mine) / float(len(genres | mine)) if genres and mine else 0.0
        found.append((2.0 * shared + 0.6 * rating + 0.5 * chance(), row))
    found.sort(key=lambda entry: -entry[0])
    return [row for _score, row in found[:COUNT]]


def _full(row) -> dict:
    details = _rpc("VideoLibrary.GetMovieDetails", {"movieid": row["movieid"], "properties": _MOVIE_SET_PROPERTIES})
    return movie_item(dict(row, **(details.get("moviedetails") or {})))


def find(current) -> Optional[dict]:
    """The movies to offer when ``current`` (``describe_current_movie``) ends, or None when there are none. A movie
    that is not in the library gets nothing."""
    if not (current or {}).get("id"):
        return None
    playing = _rpc("VideoLibrary.GetMovieDetails", {"movieid": current["id"], "properties": ["genre"]}).get("moviedetails") or {}
    rows = _rpc("VideoLibrary.GetMovies", {"filter": UNWATCHED, "properties": [
        "genre", "rating", "year", "sorttitle", "title", "setid", "playcount", "file"]}).get("movies") or []
    items = [_full(row) for row in choose(rows, current, _genres(playing))]
    if not items:
        return None
    items[0]["ideas"] = items[1:]
    return items[0]


def sample() -> Optional[dict]:
    """The item of the preview: what would be offered now after the movie watched last (or after any)."""
    rows = _rpc("VideoLibrary.GetMovies", {"properties": ["lastplayed"], "limits": {"start": 0, "end": 1},
                                           "sort": {"method": "lastplayed", "order": "descending"}}).get("movies") or []
    return find({"id": rows[0].get("movieid")}) if rows else None


# ----------------------------------------------------------------------------------------------- words
def lines(addon, item) -> dict:
    """The words of a popup that Skippy does not draw: it offers the first movie."""
    return {"heading": get_localized(addon, 49474, "Watch another movie?"), "label": episode_label(item),
            "play": get_localized(addon, 47050, "Play now"), "close": get_localized(addon, 40001, "Close")}


def design_for(design, options, item):
    """Choosing from several is what the Queue is for, whatever design the user has; the look stays theirs. Its
    smallest form shows one only, so that becomes the compact one. A single movie comes on the Card."""
    several = len(item["ideas"]) > 0
    size = "Compact" if several and options.size != "Full" else "Full"
    design = "NQueue" if several else "NCard"
    return design, dataclasses.replace(options, design=design, size=size, time=False, credits=False)


def word(addon, texts, item, design, timed=False) -> None:
    counting_words(addon, texts, design, timed, movie=True)
    texts.up_next = get_localized(addon, 49473, "Movies you haven't seen yet") if item["ideas"] else get_localized(
        addon, 49474, "Watch another movie?")
    texts.close = get_localized(addon, 40001, "Close")
    texts.play_one, texts.later, texts.names = texts.play, get_localized(addon, 49475, "Choose another"), True
    year = parse_int(item.get("year"))
    texts.episode = str(year) if year and year > 0 else ""


def told(addon, item) -> tuple:
    return (), ()
