# -*- coding: utf-8 -*-
"""AniSkip lookup for anime: openings, endings and recaps timed by its users.

AniSkip knows a series by its MyAnimeList id and counts each MyAnimeList entry's episodes
from 1. Kodi has the TVDB or TMDB id with a season and an episode, so two public id lists
translate: arm.haglund.dev (which MyAnimeList entries belong to the show, by season) and,
only when a season is split over several entries or not numbered there, api.ani.zip (which
episode of the entry it is). A show that is not in the first list is not anime: one short
request per show, remembered until Kodi restarts.

When the numbering cannot be settled there is no result: times of another episode would
skip real content.
"""

from __future__ import annotations

from urllib.parse import urlencode

from remote_http import _rlog, fetch_remote_json
from segment_item import SegmentItem
from settings_utils import addon_get_bool

SETTING = "tv_use_aniskip"
SKIP_TIMES_URL = "https://api.aniskip.com/v2/skip-times"
SHOW_IDS_URL = "https://arm.haglund.dev/api/v2"
EPISODE_IDS_URL = "https://api.ani.zip/mappings"

# mixed-op / mixed-ed (story told over the song) are not asked for: they are not clean skips.
_TYPES = {"op": "intro", "ed": "credits", "recap": "recap"}
_MAX_CACHED = 64

_show_rows: dict = {}
_episode_maps: dict = {}


def aniskip_enabled(addon) -> bool:
    return bool(addon) and addon_get_bool(addon, SETTING, False)


def clear_cache() -> None:
    _show_rows.clear()
    _episode_maps.clear()


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _remember(cache, key, value):
    if len(cache) >= _MAX_CACHED:
        cache.pop(next(iter(cache)))
    cache[key] = value
    return value


def _rows_for_show(context):
    """MyAnimeList entries of the show (``[]``: not anime), or None when the request failed."""
    if context.get("tvdb_id"):
        kind, number = "thetvdb", context["tvdb_id"]
    elif context.get("tmdb_id"):
        kind, number = "themoviedb", context["tmdb_id"]
    else:
        return []
    key = (kind, number)
    if key in _show_rows:
        return _show_rows[key]
    data = fetch_remote_json("%s/%s?%s" % (SHOW_IDS_URL, kind, urlencode({"id": number})), "Anime ids")
    if data is None:
        return None
    rows = []
    for row in data if isinstance(data, list) else ():
        if not isinstance(row, dict) or str(row.get("media") or "").upper() == "MOVIE":
            continue
        rows.append({
            "mal": _int(row.get("myanimelist")),
            "tvdb": _int(row.get("thetvdb-season")),
            "tmdb": _int(row.get("themoviedb-season")),
        })
    return _remember(_show_rows, key, rows)


def _episode_map(mal_id):
    """``{"season": {(season, episode): n}, "absolute": {number: n}}``, or None when the request failed."""
    if mal_id in _episode_maps:
        return _episode_maps[mal_id]
    data = fetch_remote_json("%s?%s" % (EPISODE_IDS_URL, urlencode({"mal_id": mal_id})), "Anime ids")
    if data is None:
        return None
    by_season, absolute = {}, {}
    episodes = data.get("episodes") if isinstance(data, dict) else None
    for name, row in (episodes.items() if isinstance(episodes, dict) else ()):
        number = _int(name)  # specials are "S1", "S2"
        if number is None or not isinstance(row, dict):
            continue
        season, episode = _int(row.get("seasonNumber")), _int(row.get("episodeNumber"))
        if season is not None and episode is not None:
            by_season[(season, episode)] = number
        if _int(row.get("absoluteEpisodeNumber")) is not None:
            absolute[_int(row.get("absoluteEpisodeNumber"))] = number
    return _remember(_episode_maps, mal_id, {"season": by_season, "absolute": absolute})


def resolve_episode(context):
    """``(mal_id, episode)``, ``()`` when there is no sure match, None when a request failed."""
    season, episode = _int(context.get("season")), _int(context.get("episode"))
    if not season or not episode or season < 1 or episode < 1:
        return ()
    rows = _rows_for_show(context)
    if rows is None:
        return None
    in_tvdb = [r for r in rows if r["tvdb"] == season]
    in_tmdb = [r for r in rows if r["tmdb"] == season]
    if len(in_tvdb) == 1 and in_tvdb == in_tmdb:
        mal = in_tvdb[0]["mal"]  # one entry is the whole season, however it is numbered
        return (mal, episode) if mal else ()
    # A season split over entries, or a long show without season numbers there.
    unnumbered = [r for r in rows if r["tvdb"] is None and r["tmdb"] is None]
    candidates = []
    for row in in_tvdb + in_tmdb + unnumbered:
        if row["mal"] and row["mal"] not in candidates:
            candidates.append(row["mal"])
    maps = []
    for mal in candidates:
        found = _episode_map(mal)
        if found is None:
            return None
        maps.append((mal, found))
    for mal, found in maps:
        if (season, episode) in found["season"]:
            return mal, found["season"][(season, episode)]
    if season == 1 and len(in_tmdb) > 1:  # TMDB keeps all of it in one season
        for mal, found in maps:
            if episode in found["absolute"]:
                return mal, found["absolute"][episode]
    return ()


def _segments(payload, total_time):
    from remote_lookup import normalize_skip_window

    out = []
    results = payload.get("results") if isinstance(payload, dict) else None
    for row in results if isinstance(results, list) else ():
        if not isinstance(row, dict):
            continue
        label = _TYPES.get(row.get("skipType"))
        interval = row.get("interval")
        if not label or not isinstance(interval, dict) or interval.get("startTime") is None:
            continue
        window = normalize_skip_window(
            interval.get("startTime"), interval.get("endTime"), total_time, allow_zero_start=True
        )
        if window:
            out.append(SegmentItem(window[0], window[1], label, source="aniskip"))
    return out


def fetch_aniskip_segments(context, total_time):
    """SegmentItems for the episode; ``[]`` for no match, None when a request failed (do not cache)."""
    match = resolve_episode(context)
    if match is None:
        return None
    if not match:
        _rlog("AniSkip: not anime, or no sure MyAnimeList episode for this one")
        return []
    query = [("types", name) for name in _TYPES]
    query.append(("episodeLength", "%.3f" % float(total_time)))  # AniSkip leaves out other cuts by length
    payload = fetch_remote_json("%s/%d/%d?%s" % (SKIP_TIMES_URL, match[0], match[1], urlencode(query)), "AniSkip")
    if payload is None:
        return None
    segments = _segments(payload, total_time)
    _rlog("AniSkip: MyAnimeList %d episode %d: %d segment(s)" % (match[0], match[1], len(segments)))
    return segments
