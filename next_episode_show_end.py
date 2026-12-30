# -*- coding: utf-8 -*-
"""After the last episode of a show: the Up Next popup says that the show is finished, lets the user rate it and
offers the next episode of another show the user is in the middle of.

``find`` answers with the item the popup is about, like ``next_episode_lookup`` does: the other show's episode with
a ``show_end`` part (which show ended and how), or, without another show to go on with, an item with only that part
(``SOURCE_SHOW_END``, nothing to play). ``word`` gives a drawn design its texts, ``lines`` the words of the toast
and of a skin that draws the popup itself.

How a show ends (``state``): ``finished`` (it has ended and every episode in the library is watched), ``uptodate``
(watched, but the show goes on) or ``last`` (other episodes of it are still to watch).
"""

from __future__ import annotations

import dataclasses
from typing import Optional

from next_episode_lookup import (
    _FANART_KEYS,
    _LOGO_KEYS,
    _ORDER_PROPERTIES,
    _POSTER_KEYS,
    _THUMB_KEYS,
    _positive_int,
    episode_label,
    library_episode,
    pick_next_episode,
    pick_thumb,
)
from remote_http import jsonrpc, parse_int
from settings_utils import get_localized

KEY_SHOW_END = "next_episode_show_end"
SOURCE_SHOW_END = "show_end"
FINISHED, UP_TO_DATE, LAST = "finished", "uptodate", "last"
ENDED_WORDS = ("ended", "canceled", "cancelled")
# how many of the shows in progress are looked at, the one watched last first
SHOWS_TRIED = 6
# designs with a place of their own for the show's name or logo: their title stays the episode's
NAMES_SHOW = ("NLogo", "NTake", "NQueue", "NTicket")
# designs that can say "finished" without an episode to play; the others lend the Card
WITHOUT_OFFER = ("NCard", "NSlab", "NRing", "NBand", "NFloat", "NTake", "NRail", "NLogo")
_WHOLE = {FINISHED: (49348, "You've finished %s"), UP_TO_DATE: (49349, "You're up to date with %s"),
          LAST: (49350, "That was the last episode of %s in your library")}
_SHORT = {FINISHED: (49351, "Finished"), UP_TO_DATE: (49352, "Up to date"), LAST: (49353, "Last episode")}


def is_show_end(item) -> bool:
    return isinstance(item, dict) and isinstance(item.get("show_end"), dict)


def has_offer(item) -> bool:
    """Whether there is another show to go on with (else the popup has only Close)."""
    return is_show_end(item) and item.get("source") != SOURCE_SHOW_END


def _rpc(method, params) -> dict:
    return (jsonrpc(method, params, log_errors=False) or {}).get("result") or {}


def _regular(rows) -> list:
    """The episodes without the specials, in order."""
    found = []
    for row in rows or ():
        season, number = parse_int(row.get("season")), parse_int(row.get("episode"))
        if season and season > 0 and number is not None and number >= 0 and _positive_int(row.get("episodeid")):
            found.append((season, number, row))
    return [row for _season, _number, row in sorted(found, key=lambda item: item[:2])]


def _watched(row) -> bool:
    return (parse_int(row.get("playcount")) or 0) > 0


def _started_at(row) -> float:
    try:
        return float((row.get("resume") or {}).get("position") or 0)
    except (TypeError, ValueError):
        return 0.0


def how_it_ends(rows, current, status) -> Optional[str]:
    """The state of the show when ``current`` is its last episode in the library, or None when it is not."""
    season = parse_int(current.get("season"))
    if not season or season < 0 or pick_next_episode(rows, current) is not None:
        return None  # a special, or more episodes follow (watched before: "skip watched" passes them over)
    same_file = current.get("file") or None
    open_ones = [row for row in _regular(rows) if not _watched(row) and row.get("episodeid") != current.get("id")
                 and row.get("file") != same_file]
    if open_ones:
        return LAST
    return FINISHED if str(status or "").strip().lower() in ENDED_WORDS else UP_TO_DATE


def choose_episode(rows):
    """The episode to go on with: the one watched last when it was left halfway, else the first unwatched one after
    it, else the first unwatched one."""
    regular = _regular(rows)
    played = [row for row in regular if row.get("lastplayed") or _watched(row)]
    at = -1
    if played:
        latest = max(played, key=lambda row: (str(row.get("lastplayed") or ""), regular.index(row)))
        if not _watched(latest) and _started_at(latest) > 0:
            return latest
        at = regular.index(latest)
    for row in regular[at + 1:] + regular[:at + 1]:
        if not _watched(row):
            return row
    return None


def other_show(exclude=None) -> Optional[dict]:
    """The next episode of the show in progress that was watched last (not ``exclude``), or None."""
    shows = _rpc("VideoLibrary.GetInProgressTVShows", {"properties": ["title", "lastplayed"]}).get("tvshows") or []
    shows = [show for show in shows if show.get("lastplayed") and _positive_int(show.get("tvshowid"))
             and show.get("tvshowid") != exclude]
    # Kodi answers in the order of the titles whatever it is asked for
    shows.sort(key=lambda show: str(show["lastplayed"]), reverse=True)
    for show in shows[:SHOWS_TRIED]:
        rows = _rpc("VideoLibrary.GetEpisodes", {"tvshowid": show["tvshowid"],
                                                 "properties": _ORDER_PROPERTIES + ["lastplayed", "resume"]}).get("episodes")
        row = choose_episode(rows)
        if row:
            found = library_episode(_positive_int(row.get("episodeid")), row, show["tvshowid"])
            found["showtitle"] = found.get("showtitle") or show.get("title") or show.get("label") or ""
            if found["file"]:
                return found
    return None


def _item(facts, art, exclude) -> dict:
    item = other_show(exclude)
    if item is None:
        item = {"source": SOURCE_SHOW_END, "title": facts["show"], "showtitle": facts["show"], "season": None,
                "episode": None, "file": "", "thumb": pick_thumb(art, _FANART_KEYS) or pick_thumb(art, _THUMB_KEYS),
                "poster": pick_thumb(art, _POSTER_KEYS), "fanart": pick_thumb(art, _FANART_KEYS),
                "logo": pick_thumb(art, _LOGO_KEYS), "plot": ""}
    item["show_end"] = facts
    return item


def _show(tvshowid) -> dict:
    return _rpc("VideoLibrary.GetTVShowDetails",
                {"tvshowid": tvshowid, "properties": ["title", "status", "userrating", "art"]}).get("tvshowdetails") or {}


def find(current) -> Optional[dict]:
    """What to show when the episode ``current`` (``describe_current_episode``) ends, or None when more follow."""
    tvshowid = _positive_int((current or {}).get("tvshowid"))
    if not tvshowid or not current.get("id"):
        return None
    rows = _rpc("VideoLibrary.GetEpisodes", {"tvshowid": tvshowid, "properties": _ORDER_PROPERTIES}).get("episodes") or []
    if not rows:
        return None
    show = _show(tvshowid)
    state = how_it_ends(rows, current, show.get("status"))
    name = (show.get("title") or show.get("label") or "").strip()
    if not state or not name:
        return None
    ended = str(show.get("status") or "").strip().lower() in ENDED_WORDS
    facts = {"show": name, "state": state, "tvshowid": tvshowid, "ended": ended, "userrating": show.get("userrating") or 0}
    return _item(facts, show.get("art"), tvshowid)


def sample(addon) -> dict:
    """The item of the preview: the show watched to its end last, with what the popup would offer now."""
    shows = _rpc("VideoLibrary.GetTVShows", {"properties": ["title", "status", "lastplayed", "episode", "watchedepisodes", "art"],
                                             "filter": {"field": "playcount", "operator": "greaterthan", "value": "0"}})
    done = [show for show in shows.get("tvshows") or [] if show.get("lastplayed") and show.get("episode")
            and str(show.get("status") or "").strip().lower() in ENDED_WORDS and show.get("watchedepisodes") == show.get("episode")]
    show = max(done, key=lambda row: str(row["lastplayed"])) if done else {}
    # number 0: the stars of the preview are saved nowhere
    facts = {"show": show.get("title") or get_localized(addon, 47053, "Episode title"), "state": FINISHED, "tvshowid": 0,
             "ended": True, "userrating": 0}
    return _item(facts, show.get("art"), show.get("tvshowid"))


# ----------------------------------------------------------------------------------------------- words
def headline(addon, item) -> str:
    """``You've finished Last Samurai Standing``"""
    facts = item["show_end"]
    number, words = _WHOLE.get(facts.get("state"), _WHOLE[LAST])
    text = get_localized(addon, number, words)
    return text % facts["show"] if "%s" in text else "%s %s" % (text, facts["show"])


def offer_line(addon, item) -> str:
    """``Continue watching: Ripley · S01E03 · Sommerso``, or "" without an offer."""
    if not has_offer(item):
        return ""
    parts = [part for part in (item.get("showtitle"), episode_label(item)) if part]
    return "%s: %s" % (get_localized(addon, 49355, "Continue watching"), " \u00b7 ".join(parts))


def lines(addon, item) -> dict:
    """The words of a popup that Skippy does not draw: heading, label and the two buttons."""
    close, airs = get_localized(addon, 40001, "Close"), airs_line(addon, item)
    found = {"heading": headline(addon, item), "label": offer_line(addon, item),
             "play": get_localized(addon, 47050, "Play now") if has_offer(item) else close, "close": close}
    return dict(found, note=airs) if airs else found


def design_for(design, options, item):
    """``(design, options)`` this popup is drawn with. It has more to say than the small forms hold, so it comes in
    the full form; a design that fills the screen in that form lends the Card instead. So does one that is all about
    the next episode when there is none to go on with, and the board, which is about when each episode starts."""
    if (options.size != "Full" and design == "NTake") or design == "NBoard" or (
            not has_offer(item) and design not in WITHOUT_OFFER):
        design = "NCard"
    more = {"design": design, "size": "Full", "credits": False}
    if has_offer(item):
        more["time"] = False  # a time on Play would say that the episode starts by itself
        if design == "NTicket":
            more["kicker"] = True  # its line for the show's name
    else:
        more.update(close=False, icons=False, plot=False)  # one button, and it closes
    return design, dataclasses.replace(options, **more)


def count_words(addon, texts, timed=False, movie=False) -> None:
    """What the time left of a popup says that starts nothing when it runs out."""
    def plain(number, words):
        return get_localized(addon, number, words).replace("%s", "").strip()

    if timed:
        texts.starts = texts.starts_short = texts.up_in = plain(47125, "Closing in %s")
    else:
        texts.starts = plain(47147, "Movie ends in %s") if movie else plain(47051, "Episode ends in %s")
        texts.starts_short = texts.up_in = plain(49356, "Ends in %s")


def fit_count(texts, design) -> None:
    """The two designs that are all about the count say what it counts to."""
    if design == "NLeader":
        texts.up_next = "%s \u00b7 %s {cd}" % (texts.up_next, texts.up_in)  # nothing starts when its count is over
    if design == "NCount":
        texts.title = "%s: %s \u00b7" % (texts.next_word, texts.title)  # over the large figures: "... ends in"


def counting_words(addon, texts, design, timed=False, movie=False) -> None:
    count_words(addon, texts, timed, movie)
    fit_count(texts, design)


def word(addon, texts, item, design, timed=False) -> None:
    """Write the texts of a drawn design (``next_canvas.Texts``) for the end of a show."""
    count_words(addon, texts, timed)
    texts.close = get_localized(addon, 40001, "Close")
    if not has_offer(item):
        texts.up_next = get_localized(addon, *_SHORT.get(item["show_end"].get("state"), _SHORT[LAST]))
        texts.title, texts.show, texts.episode, texts.mins, texts.plot = item["show_end"]["show"], item["show_end"]["show"], "", "", ""
        texts.play = texts.play_word = texts.close
        texts.starts_short = texts.up_in = texts.starts
        if design == "NLogo":
            texts.title = texts.up_next  # its logo, or the name in its place, stands over it
        elif design == "NTake":
            texts.logo = ""  # the large title is the name already
        elif design == "NFloat":
            texts.episode = texts.up_next  # it has no line for that word: before the name, as the number stands
        return
    texts.up_next = get_localized(addon, 49355, "Continue watching")
    texts.next_word = get_localized(addon, 47071, "Continue")
    named = design in NAMES_SHOW and (design != "NTake" or texts.logo)  # Takeover names it with its logo only
    if not named and texts.show:
        # the episode's own title says little here: the show's name takes its place, and it opens the plot
        texts.plot = " \u00b7 ".join(part for part in (texts.title, texts.plot) if part)
        texts.title = texts.show
    fit_count(texts, design)


def airs_line(addon, item) -> str:
    """``Next episode: Friday, 8 January`` for a show that goes on, or "" when no date is known."""
    if not item["show_end"].get("airs"):
        return ""
    import next_episode_airdate

    return next_episode_airdate.line(addon, item)


def rows(addon, item) -> tuple:
    """The lines put into the design: what has ended, when a running show goes on, and the stars for a show that has
    ended. A show that goes on is not rated each time its newest episode ends."""
    facts, out = item["show_end"], []
    if has_offer(item):
        out.append(("text", "[B]%s[/B]" % headline(addon, item)))
    airs = airs_line(addon, item)
    if airs:
        out.append(("text", airs))
    if facts.get("ended"):
        out.append(("stars", get_localized(addon, 49354, "How was it?"), get_localized(addon, 49255, "Up to rate")))
    return tuple(out)


def told(addon, item) -> tuple:
    """``(lines over the design, lines in it)``: over the other show, or in the design that names the show itself."""
    found = rows(addon, item)
    return (found, ()) if has_offer(item) else ((), found)


def rated(item) -> dict:
    """What the stars are for: the show that ended (``next_episode_extras.save_rating``)."""
    facts = item["show_end"]
    return {"type": "tvshow", "id": facts.get("tvshowid") or 0, "userrating": facts.get("userrating") or 0}
