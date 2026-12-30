# -*- coding: utf-8 -*-
"""IntroHater lookup (introhater.com, data under the ODbL): the last resort, unless the user places it higher.

It knows many lesser-known shows that TheIntroDB and IntroDB.app do not have, but part of its data is
wrong. So it never counts beside a sidecar or chapters in the file that name known types, and after TheIntroDB
and IntroDB.app in the user's order (the default) only when no source before it knows the episode either.
During playback nothing it says is written to a sidecar, where it would pass for the user's own times. The
sidecar check may write it: unseen only where the rest of the season agrees, else when the user picks it. What
cannot be right is left out:

- an "intro" of most of the episode, a second long, or credits in the first half;
- an intro of exactly 90 seconds: a guess (checked on 107 episodes: all five such intros with a known
  right time were wrong, and all 41 of another length began at the right time). Not for anime
  (``is_anime`` in the context), whose openings are 90 seconds long: 27 of 29 such began at the right time;
- one time meant for every episode of a show (``seriesSkip``);
- entries its users voted down or reported;
- in later seasons, the times that season 1's episode of the same number also has.

For anime, against TheIntroDB (2026-12): 84 of 86 credits and 59 of 71 openings began at the right time;
AniSkip's 92 of 120 and 92 of 123. IntroDB.app is no judge of openings: it has some of AniSkip's wrong ones.

Segments are keyed by the show's IMDb id, the season and the episode. No key is needed. Never ask for
the bare id: that answers with every episode of the show. For an episode it does not have, IntroHater
first searches elsewhere itself: up to twelve seconds the first time, at once after that.
"""

from __future__ import annotations

from remote_http import _rlog, fetch_remote_json, normalize_imdb_id, parse_int
from segment_item import SegmentItem

SOURCE = "introhater"
SEGMENTS_URL = "https://introhater.com/api/v1/segments"

_TYPES = {
    "intro": "intro", "op": "intro", "opening": "intro",
    "outro": "credits", "credits": "credits", "credit": "credits", "ed": "credits", "ending": "credits",
    "closing": "credits",
    "recap": "recap", "preview": "preview", "commercial": "commercial",
}
MIN_SECONDS = 5.0
MAX_SECONDS = 300.0
MAX_SHARE = 0.25  # of the episode
GUESSED_INTRO = 90.0


def without_introhater(segments) -> list:
    """The segments that did not come from IntroHater: all that may count beside local ones.

    With IntroHater placed higher, the times of the other sources that it stood in for come back."""
    out = [s for s in segments or () if getattr(s, "source", None) != SOURCE]
    back = [b for s in segments or () if getattr(s, "source", None) == SOURCE for b in getattr(s, "instead", ())]
    return sorted(out + back, key=lambda s: s.start_seconds) if back else out


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _times(row):
    """``(type, start, end)`` as IntroHater has them, or None for a row that cannot be read."""
    if not isinstance(row, dict):
        return None
    label = _TYPES.get(str(row.get("label") or "").strip().lower())
    start, end = _number(row.get("start")), _number(row.get("end"))
    if not label or start is None or end is None:
        return None
    return label, start, end


def _is_plausible(row, total_time, anime=False) -> bool:
    label, start, end = _times(row)
    if row.get("seriesSkip") or (_number(row.get("votes")) or 0) < 0 or (_number(row.get("reportCount")) or 0) > 0:
        return False
    if start < 0 or not MIN_SECONDS <= end - start <= min(MAX_SECONDS, total_time * MAX_SHARE):
        return False
    if label == "intro":
        return start < total_time / 2 and (anime or abs(end - start - GUESSED_INTRO) > 0.05)
    if label == "credits":
        return total_time / 2 <= start < total_time
    return start < total_time


def _segments(rows, total_time):
    from remote_lookup import normalize_skip_window

    out = []
    for row in sorted(rows, key=lambda r: r.get("verified") is not True):  # verified ones first
        label, start, end = _times(row)
        window = normalize_skip_window(start, end, total_time, allow_zero_start=True)
        if not window or any(
            s.segment_type_label == label and s.start_seconds < window[1] and window[0] < s.end_seconds for s in out
        ):
            continue
        out.append(SegmentItem(window[0], window[1], label, source=SOURCE))
    return sorted(out, key=lambda s: s.start_seconds)


def _fetch_rows(imdb_id, season, episode):
    """The readable rows of one episode, or None when the request failed."""
    data = fetch_remote_json(
        "%s/%s:%d:%d" % (SEGMENTS_URL, imdb_id, season, episode), "IntroHater", slow_tries=2
    )
    if data is None:
        return None
    return [row for row in data if _times(row)] if isinstance(data, list) else []


def fetch_introhater_segments(context, total_time):
    """SegmentItems for the episode; ``[]`` for no match, None when a request failed (do not cache)."""
    imdb_id = normalize_imdb_id(context.get("show_imdb_id"))
    season, episode = parse_int(context.get("season")), parse_int(context.get("episode"))
    if not imdb_id or not season or not episode:
        _rlog("IntroHater lookup skipped: needs the show's IMDb id, a season and an episode")
        return []
    found = _fetch_rows(imdb_id, season, episode)
    if found is None:
        return None
    rows = [row for row in found if _is_plausible(row, total_time, bool(context.get("is_anime")))]
    if rows and season > 1:
        first = _fetch_rows(imdb_id, 1, episode)
        if first is None:
            return None
        in_season_1 = {_times(row) for row in first}
        rows = [row for row in rows if _times(row) not in in_season_1]
    segments = _segments(rows, total_time)
    _rlog("IntroHater: %d of %d segment(s) usable" % (len(segments), len(found)))
    return segments
