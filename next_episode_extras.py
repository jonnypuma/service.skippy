# -*- coding: utf-8 -*-
"""The extras of the Up Next popup, each a switch of its own (off until switched on) that works with every drawn
design: Bedtime, Season progress, Rate what you watched, Spoiler-safe, and the premiere / finale mark.

``read`` collects what is true about the next episode, ``apply`` words it into the texts of a design. Neither
raises: an extra whose facts are missing is left out.
"""

from __future__ import annotations

import datetime
import hashlib
from io import BytesIO

import canvas_extras
import next_episode_show_end as show_end
from settings_utils import get_localized, log

NAMES = ("bedtime", "season", "rate", "spoiler", "mark")
SQUARE_DESIGNS = ("NRail",)
RATED = {"episode": "Episode", "movie": "Movie", "tvshow": "TVShow"}  # what stars can be given to


def _rpc(method, params) -> dict:
    from remote_http import jsonrpc

    return (jsonrpc(method, params, log_errors=False) or {}).get("result") or {}


def clock(moment, twelve=False) -> str:
    return moment.strftime("%I:%M %p").lstrip("0") if twelve else moment.strftime("%H:%M")


def _twelve_hours() -> bool:
    try:
        import xbmc

        return "h" in str(xbmc.getRegion("time"))
    except Exception:
        return False


def length(addon, seconds) -> str:
    minutes = int(round(seconds / 60.0))
    if minutes < 60:
        return get_localized(addon, 49196, "%d min") % minutes
    return get_localized(addon, 49270, "%d h %d min") % (minutes // 60, minutes % 60)


def season_facts(rows, season, number, playing=True) -> dict:
    """``blocks`` of the season, the episodes still to watch from the next one on (``left``, ``seconds``) and
    whether the next one closes the season."""
    from next_canvas_extras import season_row

    blocks, left = season_row(rows, season, number, playing)
    mine = [r for r in rows or () if r.get("season") == season]
    known = [r.get("runtime") or 0 for r in mine if r.get("runtime")]
    usual = sum(known) / float(len(known)) if known else 0.0
    waiting = {n for n, state in blocks if state == "next" or (state == "todo" and n > (number or 0))}
    seconds = 0.0
    seen = set()
    for row in mine:
        if row.get("episode") in waiting and row.get("episode") not in seen:
            seen.add(row.get("episode"))
            seconds += row.get("runtime") or usual
    last_here = bool(blocks) and number == max(n for n, _state in blocks)
    later_season = any((r.get("season") or 0) > (season or 0) for r in rows or ())
    return {"blocks": blocks, "left": left, "seconds": seconds, "last": last_here, "later_season": later_season}


def _current() -> dict:
    """What is playing now: ``type``, ``id``, ``code``, ``title``, ``userrating``, seconds ``remaining``."""
    try:
        import xbmc

        kind = xbmc.getInfoLabel("VideoPlayer.DBTYPE")
        number = xbmc.getInfoLabel("VideoPlayer.DBID")
        player = xbmc.Player()
        if not player.isPlaying():  # a preview from the settings
            return {"remaining": 0.0, "type": "", "id": 0, "title": ""}
        found = {"remaining": max(0.0, player.getTotalTime() - player.getTime()), "type": kind,
                 "id": int(number) if str(number).isdigit() else 0, "title": xbmc.getInfoLabel("VideoPlayer.Title")}
    except Exception:
        return {"remaining": 0.0, "type": "", "id": 0, "title": ""}
    if found["id"] and kind in ("episode", "movie"):
        details = _rpc("VideoLibrary.Get%sDetails" % kind.capitalize(),
                       {kind + "id": found["id"], "properties": ["userrating", "title"] + (["season", "episode"] if kind == "episode" else [])})
        details = details.get(kind + "details") or {}
        found["userrating"] = details.get("userrating") or 0
        found["title"] = details.get("title") or found["title"]
        if kind == "episode":
            found["code"] = "S%d E%d" % (details.get("season") or 0, details.get("episode") or 0)
    return found


def read(episode, wanted) -> dict:
    """The facts the switched-on extras need (``wanted``: a set of ``NAMES``)."""
    episode = episode or {}
    facts = {"wanted": set(wanted)}
    if not facts["wanted"]:
        return facts
    try:
        facts["current"] = _current()
        facts["now"] = datetime.datetime.now()
        if episode.get("episodeid"):
            row = _rpc("VideoLibrary.GetEpisodeDetails",
                       {"episodeid": episode["episodeid"], "properties": ["runtime", "playcount"]}).get("episodedetails") or {}
            facts["runtime"], facts["playcount"] = row.get("runtime") or 0, row.get("playcount") or 0
        if episode.get("tvshowid") and facts["wanted"] & {"season", "mark"}:
            rows = _rpc("VideoLibrary.GetEpisodes", {"tvshowid": episode["tvshowid"],
                        "properties": ["season", "episode", "playcount", "runtime"]}).get("episodes") or []
            facts["season"] = season_facts(rows, episode.get("season"), episode.get("episode"),
                                           playing=not show_end.is_show_end(episode))
            if "mark" in facts["wanted"] and facts["season"]["last"] and not facts["season"]["later_season"]:
                show = _rpc("VideoLibrary.GetTVShowDetails",
                            {"tvshowid": episode["tvshowid"], "properties": ["status"]}).get("tvshowdetails") or {}
                facts["ended"] = str(show.get("status") or "").strip().lower() in ("ended", "canceled", "cancelled")
    except Exception as exc:
        log("Up Next extras: reading failed: %s" % exc)
    return facts


def wanted_from(get) -> set:
    """The switched-on extras, read with ``get(option name)`` of the popup."""
    return {name for name in NAMES if str(get("extra_" + name)).strip().lower() in ("true", "1", "yes")}


def sample(wanted) -> dict:
    """What the Studio's preview (and Preview) says: an evening in the middle of a season."""
    rows = [{"season": 1, "episode": n, "playcount": 1 if n < 3 else 0, "runtime": 2940} for n in range(1, 9)]
    return {"wanted": set(wanted), "runtime": 2940, "playcount": 0, "now": datetime.datetime(2026, 1, 1, 23, 22),
            "current": {"remaining": 20.0, "type": "episode", "id": 0, "code": "S1 E2", "title": "Awakening", "userrating": 8,
                        "sample": True},
            "season": season_facts(rows, 1, 3), "sample_mark": "finale"}


def mark_of(episode, facts) -> str:
    """``premiere``, ``finale`` or "". A season's last episode in the library only counts as its finale when a
    later season is there too or the show has ended: a running show's newest episode is not one."""
    if facts.get("sample_mark"):
        return facts["sample_mark"]
    number, season = episode.get("episode"), episode.get("season")
    if not season:
        return ""
    if number == 1:
        return "premiere"
    found = facts.get("season") or {}
    if found.get("last") and (found.get("later_season") or facts.get("ended")):
        return "finale"
    return ""


def blurred(path) -> str:
    """A blurred copy of a picture of the library (needs Pillow, which CoreELEC has); "" when it cannot be made."""
    if not path:
        return ""
    try:
        from urllib.parse import quote

        import xbmcvfs
        from PIL import Image, ImageFilter

        target = "special://temp/skippy_thumbs/blur_%s.jpg" % hashlib.md5(path.encode("utf-8", "replace")).hexdigest()[:16]
        if not xbmcvfs.exists(target):
            source = path if str(path).startswith("image://") else "image://%s/" % quote(str(path), safe="")
            handle = xbmcvfs.File(source)
            try:
                data = bytes(handle.readBytes())
            finally:
                handle.close()
            picture = Image.open(BytesIO(data)).convert("RGB")
            picture.thumbnail((320, 320))
            out = BytesIO()
            picture.filter(ImageFilter.GaussianBlur(14)).point(lambda v: int(v * 0.75)).save(out, "JPEG", quality=85)
            xbmcvfs.mkdirs("special://temp/skippy_thumbs/")
            handle = xbmcvfs.File(target, "w")
            try:
                handle.write(bytearray(out.getvalue()))
            finally:
                handle.close()
        return xbmcvfs.translatePath(target)
    except Exception:
        return ""


def hidden(facts, episode) -> bool:
    """Whether Spoiler-safe hides this episode: it is switched on and the episode has not been watched."""
    return "spoiler" in facts.get("wanted", ()) and bool(episode.get("episodeid") or facts.get("sample_mark")) \
        and not facts.get("playcount")


def _hide(addon, texts, episode) -> None:
    number = episode.get("episode")
    name = get_localized(addon, 49268, "Episode %s") % number
    texts.title, texts.plot = name, get_localized(addon, 49269, "Plot hidden until you have watched it. Up shows it.")
    # a blurred copy; without Pillow the show's own picture stands in, which gives nothing away
    texts.thumb = blurred(texts.thumb) or texts.fanart
    texts.start_thumb, texts.strip, texts.start_note = "", (), ""
    texts.queue = tuple((code, get_localized(addon, 49268, "Episode %s") % str(code).split("E")[-1], minutes,
                         blurred(picture) or texts.fanart) for code, _title, minutes, picture in texts.queue)


def apply(addon, texts, design, facts, episode, revealed=False, still_watching=False) -> None:
    """Word the switched-on extras into ``texts`` (a ``next_canvas.Texts``)."""
    episode = episode or {}
    wanted = set(facts.get("wanted") or ())
    ending = show_end.is_show_end(episode)  # the end of a show is told, and rated, whatever is switched on
    if ending and not show_end.has_offer(episode):
        wanted &= {"rate"}  # nothing comes next to tell about
    texts.extras = None
    if (not wanted and not ending) or still_watching:
        return
    try:
        extras = canvas_extras.Extras()
        rows, suffix = [], []
        current, now = facts.get("current") or {}, facts.get("now") or datetime.datetime.now()
        twelve = _twelve_hours()
        runtime = facts.get("runtime") or _as_seconds(episode.get("runtime"))
        season = facts.get("season") or {}
        if hidden(facts, episode) and not revealed:
            _hide(addon, texts, episode)
        mark = mark_of(episode, facts) if "mark" in wanted else ""
        if mark:
            premiere = mark == "premiere"
            extras.mark = get_localized(addon, 49263 if premiere else 49262, "Season premiere" if premiere else "Season finale")
            word = get_localized(addon, 49265 if premiere else 49264, "Premiere" if premiere else "Finale")
            soon = get_localized(addon, 49267 if premiere else 49266, "Premiere in" if premiere else "Finale in")
            # the small forms say it in their own words for what comes next
            texts.next_word = word
            if texts_size_is_small(facts):
                texts.starts_short = texts.up_in = soon
                extras.short = word
        if "season" in wanted and season.get("blocks"):
            left = season["left"]
            if left > 1:
                done = clock(now + datetime.timedelta(seconds=current.get("remaining", 0) + season["seconds"]), twelve)
                words = get_localized(addon, 49260, "%d episodes left · %s · done at %s") % (left, length(addon, season["seconds"]), done)
            else:
                words = get_localized(addon, 49276, "Last episode of the season")
            rows.append(("season", tuple(state for _n, state in season["blocks"]), words))
            suffix.append(get_localized(addon, 49261, "%d left") % left)
            extras.short = extras.short or suffix[-1]
        told = show_end.rows(addon, episode) if ending else ()
        if ending and show_end.has_offer(episode):
            extras.head = told  # over the other show
        else:
            rows.extend(told)  # the design itself names the show
        if any(row[0] == "stars" for row in told):
            facts["rated"] = facts.get("rated") or show_end.rated(episode)
            extras.stars = int(round((facts["rated"].get("userrating") or 0) / 2.0))
        elif "rate" in wanted and (current.get("id") or current.get("sample")) and current.get("type") in ("episode", "movie"):
            what = " · ".join(part for part in (current.get("code"), current.get("title")) if part)
            extras.stars = int(round((current.get("userrating") or 0) / 2.0))
            rows.append(("stars", get_localized(addon, 49256, "How was %s?") % what, get_localized(addon, 49255, "Up to rate")))
            extras.small_stars = True
        if "bedtime" in wanted:
            # Stop after next needs nothing to be known; the end time needs the next episode's running time
            extras.stop = get_localized(addon, 49257, "Stop after next")
            if runtime:
                end = clock(now + datetime.timedelta(seconds=current.get("remaining", 0) + runtime), twelve)
                rows.append(("text", "%s · %s" % (get_localized(addon, 49258, "Ends at %s") % ("[B]%s[/B]" % end),
                                                  length(addon, runtime))))
                suffix.append(get_localized(addon, 49259, "ends %s") % end)
                extras.short = end
        extras.rows = tuple(rows)
        # a small form has room for one thing after the time: the end time before the count
        extras.suffix = suffix[-1] if suffix else ""
        if extras.any():
            texts.extras = extras
    except Exception as exc:
        log("Up Next extras: %s" % exc)


def _as_seconds(value) -> float:
    try:
        return max(0.0, float(value or 0))
    except (TypeError, ValueError):
        return 0.0


def texts_size_is_small(facts) -> bool:
    return facts.get("size") in ("Compact", "Minimal")


def save_rating(facts, stars) -> bool:
    """Give what was just watched (the whole show at its end) ``stars`` out of five in the library."""
    current = facts.get("rated") or facts.get("current") or {}
    kind, number = current.get("type"), current.get("id")
    if kind not in RATED or not number:
        return False
    try:
        from remote_http import jsonrpc

        value = max(0, min(5, int(stars))) * 2
        response = jsonrpc("VideoLibrary.Set%sDetails" % RATED[kind], {kind + "id": number, "userrating": value})
        current["userrating"] = value
        log("Up Next: rated %s %s %d of 10" % (kind, number, value))
        return bool(response) and not response.get("error")
    except Exception as exc:
        log("Up Next: the rating was not saved: %s" % exc)
        return False
