# -*- coding: utf-8 -*-
"""What the further designs show besides the words: frames of the video, the file's segments, the show's logo
and the picture's shape. Read from what is playing; every part may come back empty, then the design shows its
plain form."""

from __future__ import annotations

import re
import threading
import time

import canvas_extras
import skippy_thumbs
from settings_utils import get_localized, log

FRAME_DESIGNS = ("Landing", "Filmstrip", "Photo")
ROUND8 = ("Tape", "Slate", "Marquee", "Comic", "Photo", "Ribbon", "Cam", "Brush", "Slant")  # skip_canvas_round8
STRIP_FRAMES = 8


def _info(label) -> str:
    try:
        import xbmc

        return xbmc.getInfoLabel(label) or ""
    except Exception:
        return ""


def logo_and_title() -> tuple:
    logo = ""
    for label in ("Player.Art(tvshow.clearlogo)", "Player.Art(clearlogo)", "Player.Art(tvshow.clearart)"):
        logo = _info(label)
        if logo:
            break
    return logo, _info("VideoPlayer.TVShowTitle") or _info("VideoPlayer.Title")


def aspect() -> float:
    try:
        return float(_info("VideoPlayer.VideoAspect").replace(",", "."))
    except ValueError:
        return 0.0


def segment_shares(segments, total, current) -> tuple:
    """``(from, to, colour, name, current)`` of every segment of a file ``total`` seconds long."""
    from segment_editor_layout import CHIP_COLORS, chip_key
    if not total or total <= 0:
        return ()
    out = []
    for item in sorted(segments or (), key=lambda s: s.start_seconds):
        start = max(0.0, min(1.0, item.start_seconds / float(total)))
        end = max(start, min(1.0, item.end_seconds / float(total)))
        label = getattr(item, "segment_type_label", "") or ""
        rgb = CHIP_COLORS.get(chip_key(label), "8A93A3")
        colour = (int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16), 255)
        now = current is not None and abs(item.start_seconds - current.start_seconds) < 0.5 and \
            abs(item.end_seconds - current.end_seconds) < 0.5
        out.append((start, end, colour, label.capitalize(), now))
    return tuple(out)


def words(addon, texts, design="") -> None:
    texts.land_word = get_localized(addon, 49239, "You land at")
    texts.lands_word = get_localized(addon, 49240, "Lands at")
    texts.skips_word = get_localized(addon, 49241, "Skips")
    texts.back_closes = get_localized(addon, 49254, "Back closes")
    texts.from_word = get_localized(addon, 49361, "From")
    texts.to_word = get_localized(addon, 49362, "To")
    texts.length_word = get_localized(addon, 49363, "Length")
    if design in ROUND8:
        _round8_words(addon, texts)


def _round8_words(addon, texts) -> None:
    texts.production_word, texts.scene_word = get_localized(addon, 49480, "Production"), get_localized(addon, 49481, "Scene")
    texts.take_word, texts.roll_word = get_localized(addon, 49482, "Take"), get_localized(addon, 49483, "Roll")
    texts.cut_word, texts.showing_word = get_localized(addon, 49484, "Cut"), get_localized(addon, 49485, "Now showing")
    texts.ends_line = get_localized(addon, 49356, "Ends in %s")
    texts.ask = get_localized(addon, 49486, "%s?").replace("%s", texts.skip)
    texts.until = get_localized(addon, 49487, "%s until the story goes on\u2026")
    texts.skip_shout, texts.watch_shout = get_localized(addon, 49488, "Skip!"), get_localized(addon, 49489, "Watch!")
    texts.zap, texts.skip_to = get_localized(addon, 49491, "Zap!"), get_localized(addon, 49492, "Skip to %s")
    texts.left_line = get_localized(addon, 49493, "%s left")
    texts.left_then = get_localized(addon, 49494, "%s left, then the story at %s")
    texts.stop_word = get_localized(addon, 47072, "Stop")
    if texts.scene:
        texts.skip_shout = texts.skip  # it goes to the scene after the credits


def _playing(texts) -> None:
    """What is playing: the show, the episode's number and title. A film has its title for the show."""
    season, number = _info("VideoPlayer.Season"), _info("VideoPlayer.Episode")
    show, title = _info("VideoPlayer.TVShowTitle"), _info("VideoPlayer.Title")
    texts.episode = "S%s E%s" % (season, number) if show and season.isdigit() and number.isdigit() else ""
    texts.show, texts.playing = show or title, title if show else ""


def frame_times(design, segment, land) -> list:
    """The times (seconds) of the frames ``design`` shows for a segment that Skip leaves at ``land``."""
    target = float(land) if land else float(segment.end_seconds)
    if design in ("Landing", "Photo"):
        return [target]
    if design == "Filmstrip":
        return skippy_thumbs.strip_times(float(segment.start_seconds), target, STRIP_FRAMES)
    return []


def prepare(video, segments) -> None:
    """At the start of playback: cut the frames the chosen design will show, off the service thread (on a box
    with its videos on the network eight frames take some seconds, too long for a dialog that is due)."""
    try:
        import skip_layouts as sl
        from settings_utils import addon_get_setting_text, compute_skip_seek_destination_seconds, get_addon

        addon = get_addon()
        design = sl.normalize_layout(addon_get_setting_text(addon, sl.KEY_LAYOUT, "")) if addon else ""
        if design not in FRAME_DESIGNS or not video or not segments:
            return
        wanted = [frame_times(design, item, compute_skip_seek_destination_seconds(item, addon)) for item in segments]
    except Exception as exc:
        log("Skip dialog: frames could not be prepared: %s" % exc)
        return

    def work():
        started = time.time()
        made = 0
        for times in wanted:
            found = skippy_thumbs.frames(video, times)
            made += len(found)
            if design == "Photo" and found:
                _print_ahead(addon, found[0])
        log("Skip dialog: %d frames ready ahead for %s (%.1f s)" % (made, design, time.time() - started))

    threading.Thread(target=work, daemon=True, name="skippy-frames").start()


def _print_ahead(addon, frame) -> None:
    """Instant photo: the frame as it is printed on the photo, made before the dialog is due."""
    import skip_canvas as cv
    import skip_layouts as sl
    from settings_utils import addon_get_setting_text

    look = sl.normalize_look(addon_get_setting_text(addon, sl.KEY_LOOK, ""))
    for size in cv.SIZES:
        cv.draw(cv.Options(design="Photo", size=size, look=look), cv.Texts(land_thumb=frame))


def fill(addon, texts, design, player, segment, land) -> None:
    """Fill the fields of ``texts`` that ``design`` shows. ``land`` is where Skip arrives (seconds)."""
    try:
        words(addon, texts, design)
        if design in ("Tape", "Slate", "Cam"):
            _playing(texts)
        if design in FRAME_DESIGNS:
            found = skippy_thumbs.frames(player.getPlayingFile(), frame_times(design, segment, land))
            if design in ("Landing", "Photo"):
                texts.land_thumb = found[0] if found else ""
            else:
                texts.strip = tuple(found)
        elif design == "Map":
            from playback_segment_cache import get_parse_cache_snapshot

            cache = get_parse_cache_snapshot() or {}
            segments = cache.get("segments") or [segment]
            texts.segments = segment_shares(segments, player.getTotalTime(), segment) or ()
        elif design == "Logo":
            texts.logo, texts.title = logo_and_title()
        elif design in ("Poster", "Ticket"):
            from skip_layout_dialog import playing_poster

            texts.poster = playing_poster()
            if design == "Ticket":
                if re.search(r"(^|/)Default\w+\.png/?$", texts.poster):
                    texts.poster = ""  # Kodi's own icon for a file without art: the ticket closes up instead
                _logo, texts.title = logo_and_title()
        elif design == "Letterbox":
            texts.aspect = aspect()
    except Exception as exc:
        log("Skip dialog: extras for %s: %s" % (design, exc))


# --- the switches of the skip dialog --------------------------------------------------------------
SCENE_ROOM = 30.0  # seconds that have to follow the credits for there to be a scene after them
CREDIT_KINDS = ("credits", "outro")


def has_scene(segment, total, segments=()) -> bool:
    """Credits that end well before the file does, with no preview of the next episode right after them."""
    from segment_editor_layout import chip_key

    if chip_key(getattr(segment, "segment_type_label", "") or "") not in CREDIT_KINDS:
        return False
    end = float(segment.end_seconds)
    if not total or total - end < SCENE_ROOM:
        return False
    for item in segments or ():
        if abs(item.start_seconds - end) < 5 and chip_key(item.segment_type_label or "") == "preview":
            return False
    return True


def _clock(seconds) -> str:
    seconds = max(0, int(seconds))
    if seconds >= 3600:
        return "%d:%02d:%02d" % (seconds // 3600, seconds // 60 % 60, seconds % 60)
    return "%d:%02d" % (seconds // 60, seconds % 60)


def saved_words(addon, seconds) -> tuple:
    """``(the line of Full, the words of Compact)`` for the time skipped, ("", "") under a minute."""
    if seconds < 60:
        return "", ""
    minutes = int(seconds // 60)
    if minutes >= 60:
        amount = get_localized(addon, 49270, "%d h %d min") % (minutes // 60, minutes % 60)
    else:
        amount = get_localized(addon, 49196, "%d min") % minutes
    return (get_localized(addon, 49271, "%s skipped this season") % ("[B]%s[/B]" % amount),
            get_localized(addon, 49272, "%s saved") % amount)


def season_saved(path="") -> float:
    """Seconds Skippy has skipped in the season that is playing."""
    from playback_identity import title_identity
    from skippy_stats import load_statistics

    season = _info("VideoPlayer.Season")
    if not season:
        return 0.0
    key, _name = title_identity({"showtitle": _info("VideoPlayer.TVShowTitle"), "tvshowid": _info("VideoPlayer.TvShowDBID")},
                                path, "episode")
    row = (load_statistics().get("skips", {}).get("by_title") or {}).get(key) or {}
    return float((row.get("seasons") or {}).get(str(season), 0.0))


def _scene_words(addon, texts, segment) -> str:
    """Word the scene after the credits into ``texts``; returns the heading."""
    texts.scene = True
    texts.skip = get_localized(addon, 49273, "Skip to the scene")
    texts.ending = get_localized(addon, 49274, "One more scene in")
    texts.nested_line = ""
    texts.nested = get_localized(addon, 49275, "Scene after the credits at")
    texts.nested_time = _clock(segment.end_seconds)
    texts.nested_short = texts.nested_long = get_localized(addon, 49291, "Scene at")
    texts.chip = ""
    return texts.ending


def _saved_line(addon, texts, seconds) -> None:
    line, short = saved_words(addon, seconds)
    if line:
        # Full has the line, Compact a few words before Skip, Minimal nothing
        texts.extras = canvas_extras.Extras(rows=(("text", line),), before=short)


def sample(addon, texts, segment, saved_on, scene_on) -> str:
    """The switches in the Studio's preview, with made-up figures. The scene shows when the previewed type is the
    credits. Returns the heading the preview writes, empty when it stays."""
    from segment_editor_layout import chip_key

    texts.extras = None
    heading = ""
    if scene_on and chip_key(getattr(segment, "segment_type_label", "") or "") in CREDIT_KINDS:
        heading = _scene_words(addon, texts, segment)
    if saved_on:
        _saved_line(addon, texts, 4 * 60)
    return heading


def switches(addon, texts, player, segment, saved_on, scene_on) -> tuple:
    """Word the switched-on extras of the skip dialog into ``texts``. Returns ``(heading, kicker)`` the dialog
    writes from now on, empty when they stay as they are."""
    heading = kicker = ""
    texts.extras = None
    try:
        if scene_on:
            from playback_segment_cache import get_parse_cache_snapshot

            segments = (get_parse_cache_snapshot() or {}).get("segments") or []
            if has_scene(segment, player.getTotalTime(), segments):
                heading = _scene_words(addon, texts, segment)
        if saved_on:
            _saved_line(addon, texts, season_saved(player.getPlayingFile()))
    except Exception as exc:
        log("Skip dialog: extras: %s" % exc)
    return heading, kicker
