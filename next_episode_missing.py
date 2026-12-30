# -*- coding: utf-8 -*-
"""Episodes that are missing from the library between the one that plays and the one Up Next would offer.

Without this the popup goes from episode 3 to episode 5 without a word. ``mark`` puts what is missing on the item
(``missing``); the popup then says it and only offers: the later episode never starts by itself.
"""

from __future__ import annotations

import dataclasses

from next_episode_lookup import SOURCE_LIBRARY, SOURCE_PLAYLIST, episode_label
from next_episode_show_end import counting_words
from remote_http import jsonrpc, parse_int
from settings_utils import get_localized

KEY_MISSING = "next_episode_missing"
# a season named after its year: such shows often number their episodes by date, with gaps that mean nothing
YEAR_SEASON = 1900


def is_missing(item) -> bool:
    return isinstance(item, dict) and isinstance(item.get("missing"), dict)


def between(rows, current, following):
    """What the library lacks between two episodes: ``{"season": 1, "episodes": (4,), "code": False}``,
    ``{"seasons": (3,)}`` or None.

    ``rows`` are all episodes of the show. An episode that is there but was passed over (watched, or part of the
    same file) is not missing. A new season whose numbers run on from the one before has nothing missing at its start.
    """
    season, number = parse_int((current or {}).get("season")), parse_int((current or {}).get("episode"))
    next_season, next_number = parse_int((following or {}).get("season")), parse_int((following or {}).get("episode"))
    if None in (season, number, next_season, next_number) or season <= 0 or number < 0 or next_season < season:
        return None
    if next_season >= YEAR_SEASON:
        return None
    have = {(parse_int(row.get("season")), parse_int(row.get("episode"))) for row in rows or ()}
    if next_season == season:
        first = number + 1
    else:
        seasons = tuple(n for n in range(season + 1, next_season) if not any(key[0] == n for key in have))
        if seasons:
            return {"seasons": seasons}
        first = 1
        if next_number > max([key[1] for key in have if key[0] == season and key[1] is not None] + [number]):
            return None  # numbered through: season 2 opens with episode 11
    gone = tuple(n for n in range(first, next_number) if (next_season, n) not in have)
    return {"season": next_season, "episodes": gone, "code": next_season != season} if gone else None


def mark(item, current) -> None:
    """Put ``missing`` on ``item``, the episode found to come after ``current`` (``describe_current_episode``)."""
    if not item or item.get("source") not in (SOURCE_LIBRARY, SOURCE_PLAYLIST) or not (current or {}).get("tvshowid"):
        return
    rows = ((jsonrpc("VideoLibrary.GetEpisodes", {"tvshowid": current["tvshowid"], "properties": ["season", "episode", "file"]},
                     log_errors=False) or {}).get("result") or {}).get("episodes") or []
    if item["source"] == SOURCE_PLAYLIST and not any(row.get("file") and row.get("file") == item.get("file") for row in rows):
        return  # what the playlist has next is no episode of this show
    found = between(rows, current, item)
    if found:
        item["missing"] = found


# ----------------------------------------------------------------------------------------------- words
def ranges(numbers) -> str:
    """``4``, ``4-6`` or ``4, 6-8`` (with a dash of the right length)."""
    parts = []
    for number in sorted(set(numbers)):
        if parts and number == parts[-1][1] + 1:
            parts[-1][1] = number
        else:
            parts.append([number, number])
    return ", ".join("%d" % first if first == last else "%d\u2013%d" % (first, last) for first, last in parts)


def line(addon, item) -> str:
    """``Episode 4 is missing from your library``"""
    found = item["missing"]
    if found.get("seasons"):
        many, text = len(found["seasons"]) > 1, ranges(found["seasons"])
        return get_localized(addon, 49470 if many else 49469, "Seasons %s are missing from your library" if many
                             else "Season %s is missing from your library") % text
    many, text = len(found["episodes"]) > 1, ranges(found["episodes"])
    if found.get("code"):
        text = "S%d E%s" % (found["season"], text)
    return get_localized(addon, 49468 if many else 49467, "Episodes %s are missing from your library" if many
                         else "Episode %s is missing from your library") % text


def lines(addon, item) -> dict:
    """The words of a popup that Skippy does not draw."""
    return {"heading": line(addon, item), "label": episode_label(item), "play": get_localized(addon, 47050, "Play now"),
            "close": get_localized(addon, 40001, "Close"), "note": line(addon, item)}


def design_for(design, options, item):
    """The user's own design, in the full form: the small ones have no room for the line. The board lends the Card
    (it is about when each episode starts), as does Takeover, which fills the screen in that form."""
    if (options.size != "Full" and design == "NTake") or design == "NBoard":
        design = "NCard"
    # no time on Play and no Watch credits: both would say that it starts by itself
    return design, dataclasses.replace(options, design=design, size="Full", time=False, credits=False)


def word(addon, texts, item, design, timed=False) -> None:
    counting_words(addon, texts, design, timed)


def told(addon, item) -> tuple:
    """``(lines over the design, lines in it)``"""
    return (("text", "[B]%s[/B]" % line(addon, item)),), ()
