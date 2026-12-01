# -*- coding: utf-8 -*-
"""What the round 4 Up Next designs show of the next episode: where it starts after its recap and intro, frames
from it, the season it belongs to and the shape of the picture. Every part may come back empty; the design then
shows its plain form."""

from __future__ import annotations

import skip_canvas_extras
import skippy_thumbs
from settings_utils import get_localized, log

DESIGNS = ("NLanding", "NFilm", "NLetter", "NCaption", "NSeason", "NLogo", "NCount")
STRIP_FRAMES = 8
LEAD_KINDS = ("recap", "intro")
LEAD_GAP = 10.0  # how far from the start (or from the block before) a recap or intro may begin
LEAD_LIMIT = 900.0  # a "recap" that ends later than this is not one to jump over


def lead_in(segments) -> tuple:
    """``(seconds, kinds)``: where the episode itself begins when it opens with a recap or an intro, and which of
    the two are passed. Only blocks that follow each other from the start count: an intro that comes after a
    first scene is left to the skip dialog, so that the scene is not lost."""
    from segment_editor_layout import chip_key

    cursor, kinds = 0.0, []
    for item in sorted(segments or (), key=lambda s: s.start_seconds):
        kind = chip_key(getattr(item, "segment_type_label", "") or "")
        if kind not in LEAD_KINDS or item.start_seconds > cursor + LEAD_GAP or item.end_seconds > LEAD_LIMIT:
            continue
        if item.end_seconds > cursor:
            cursor = float(item.end_seconds)
            if kind not in kinds:
                kinds.append(kind)
    return cursor, tuple(kinds)


def segments_of(path) -> list:
    """The segments known for a file that is not playing yet: those fetched ahead, else its sidecar files."""
    if not path:
        return []
    try:
        from prefetch_segment_cache import peek_tv_prefetch_for_playing_path

        entry = peek_tv_prefetch_for_playing_path(path)
        if entry and entry.get("segments"):
            return list(entry["segments"])
    except Exception:
        pass
    try:
        from segment_editor_parser import parse_chapters, parse_edl

        return list(parse_chapters(path) or parse_edl(path) or [])
    except Exception as exc:
        log("Up Next: the next episode's segments could not be read: %s" % exc)
        return []


def season_row(rows, next_season, next_number) -> tuple:
    """``(season, left)``: the blocks of the next episode's season, and how many of it are still to watch from
    the next episode on."""
    mine = sorted((r for r in rows or () if r.get("season") == next_season and (r.get("episode") or 0) > 0),
                  key=lambda r: r.get("episode"))
    out, seen = [], set()
    for row in mine:
        number = row.get("episode")
        if number in seen:
            continue
        seen.add(number)
        if number == next_number:
            state = "next"
        elif number == next_number - 1:
            state = "current"  # what is playing now
        else:
            state = "watched" if (row.get("playcount") or 0) > 0 else "todo"
        out.append((number, state))
    left = sum(1 for number, state in out if state == "next" or (state == "todo" and number > next_number))
    return tuple(out), left


def _episodes(tvshowid) -> list:
    from remote_http import jsonrpc

    response = jsonrpc("VideoLibrary.GetEpisodes", {"tvshowid": tvshowid, "properties": ["season", "episode", "playcount"]},
                       log_errors=False)
    return (response.get("result") or {}).get("episodes") or []


def _details(episode_id) -> dict:
    from remote_http import jsonrpc

    response = jsonrpc("VideoLibrary.GetEpisodeDetails", {"episodeid": episode_id, "properties": ["runtime", "resume"]},
                       log_errors=False)
    return (response.get("result") or {}).get("episodedetails") or {}


def clock(seconds) -> str:
    seconds = max(0, int(seconds))
    return "%d:%02d" % (seconds // 60, seconds % 60)


def words(addon, texts) -> None:
    texts.play_word = get_localized(addon, 49242, "Play")
    texts.back_hint = get_localized(addon, 49243, "Back cancels")


def _landing(addon, texts, episode) -> None:
    path = episode.get("file") or ""
    start, kinds = lead_in(segments_of(path))
    if start >= 5 and episode.get("episodeid"):
        # a place the user stopped at further on is kept: nothing to jump over then
        position = (_details(episode["episodeid"]).get("resume") or {}).get("position") or 0
        if position > start:
            start, kinds = 0.0, ()
    if start < 5:
        start, kinds = 0.0, ()
    texts.start_at = start
    texts.play_from = (get_localized(addon, 49244, "Play from %s") % clock(start)) if start else ""
    texts.from_text = (get_localized(addon, 49245, "from %s") % clock(start)) if start else ""
    if start:
        if len(kinds) > 1:
            first, skipped = (49246, "Its first scene, after the recap and intro"), (49249, "The recap and intro will be skipped")
        elif kinds == ("recap",):
            first, skipped = (49247, "Its first scene, after the recap"), (49250, "The recap will be skipped")
        else:
            first, skipped = (49248, "Its first scene, after the intro"), (49251, "The intro will be skipped")
        texts.start_note = "%s · %s" % (get_localized(addon, *first), texts.from_text)
        texts.skip_note = get_localized(addon, *skipped)
    else:
        texts.start_note, texts.skip_note = "", ""
    found = skippy_thumbs.frames(path, [start + 2.0]) if start else []
    texts.start_thumb = found[0] if found else ""
    if start and not found:
        texts.start_note = ""  # the episode's picture is not "its first scene"


def sample(addon, texts, design, still) -> None:
    """The Studio's preview: sample values, the Studio's own picture for the frames."""
    if design not in DESIGNS:
        return
    words(addon, texts)
    texts.start_at, texts.start_thumb = 46.0, still
    texts.play_from = get_localized(addon, 49244, "Play from %s") % "0:46"
    texts.from_text = get_localized(addon, 49245, "from %s") % "0:46"
    texts.start_note = "%s · %s" % (get_localized(addon, 49247, "Its first scene, after the recap"), texts.from_text)
    texts.skip_note = get_localized(addon, 49250, "The recap will be skipped")
    texts.strip = (still,) * STRIP_FRAMES if still else ()
    texts.season = ((1, "watched"), (2, "current"), (3, "next")) + tuple((n, "todo") for n in range(4, 9))
    texts.season_text = get_localized(addon, 49252, "Season %d · next") % 1
    texts.left_text = get_localized(addon, 49253, "%d of %d left") % (6, 8)
    texts.episode_short = "E3"


def fill(addon, texts, design, episode) -> None:
    """Fill the fields of ``texts`` that ``design`` shows for the next ``episode``."""
    if design not in DESIGNS:
        return
    episode = episode or {}
    try:
        words(addon, texts)
        # nothing of the mockups' samples may reach the screen
        texts.start_thumb, texts.start_note, texts.skip_note, texts.play_from, texts.from_text = "", "", "", "", ""
        texts.start_at, texts.strip, texts.season, texts.season_text, texts.left_text = 0.0, (), (), "", ""
        number = episode.get("episode")
        texts.episode_short = "E%s" % number if texts.episode and number is not None else ""
        if design == "NLanding":
            _landing(addon, texts, episode)
        elif design == "NFilm":
            path = episode.get("file") or ""
            runtime = (_details(episode["episodeid"]).get("runtime") if episode.get("episodeid") else 0) or 0
            runtime = float(runtime) or 1500.0
            times = skippy_thumbs.strip_times(runtime * 0.08, runtime * 0.8, STRIP_FRAMES)
            texts.strip = tuple(skippy_thumbs.frames(path, times))
        elif design == "NLetter":
            texts.aspect = skip_canvas_extras.aspect()
        elif design == "NSeason":
            season = episode.get("season")
            rows = _episodes(episode["tvshowid"]) if episode.get("tvshowid") else []
            blocks, left = season_row(rows, season, number)
            texts.season = blocks or ((number or 1, "next"),)
            texts.season_text = get_localized(addon, 49252, "Season %d · next") % (season or 1)
            if blocks:
                texts.left_text = get_localized(addon, 49253, "%d of %d left") % (left, len(blocks))
    except Exception as exc:
        log("Up Next: extras for %s: %s" % (design, exc))
