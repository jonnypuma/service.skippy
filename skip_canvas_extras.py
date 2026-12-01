# -*- coding: utf-8 -*-
"""What the further designs show besides the words: frames of the video, the file's segments, the show's logo
and the picture's shape. Read from what is playing; every part may come back empty, then the design shows its
plain form."""

from __future__ import annotations

import threading
import time

import skippy_thumbs
from settings_utils import get_localized, log

FRAME_DESIGNS = ("Landing", "Filmstrip")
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


def words(addon, texts) -> None:
    texts.land_word = get_localized(addon, 49239, "You land at")
    texts.lands_word = get_localized(addon, 49240, "Lands at")
    texts.skips_word = get_localized(addon, 49241, "Skips")
    texts.back_closes = get_localized(addon, 49254, "Back closes")


def frame_times(design, segment, land) -> list:
    """The times (seconds) of the frames ``design`` shows for a segment that Skip leaves at ``land``."""
    target = float(land) if land else float(segment.end_seconds)
    if design == "Landing":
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
        made = sum(len(skippy_thumbs.frames(video, times)) for times in wanted)
        log("Skip dialog: %d frames ready ahead for %s (%.1f s)" % (made, design, time.time() - started))

    threading.Thread(target=work, daemon=True, name="skippy-frames").start()


def fill(addon, texts, design, player, segment, land) -> None:
    """Fill the fields of ``texts`` that ``design`` shows. ``land`` is where Skip arrives (seconds)."""
    try:
        words(addon, texts)
        if design in FRAME_DESIGNS:
            found = skippy_thumbs.frames(player.getPlayingFile(), frame_times(design, segment, land))
            if design == "Landing":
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
        elif design == "Letterbox":
            texts.aspect = aspect()
    except Exception as exc:
        log("Skip dialog: extras for %s: %s" % (design, exc))
