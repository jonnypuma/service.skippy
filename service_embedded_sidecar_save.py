# -*- coding: utf-8 -*-
"""Save a file's own chapters as sidecars (8.37.0, setting Save embedded chapters to sidecars).

When a video has no chapter file or EDL of its own, no online segments, but chapters embedded in the file that
name known segment types (Recap, Intro, Credits, ...), Skippy uses those chapters. With this setting on it also
writes them beside the video, in the chosen format, so the next playback (and other players and tools) reads a
plain sidecar. Only new files are written: a sidecar that is already there is never touched.
"""
from __future__ import annotations

import threading

from settings_utils import addon_get_setting_text, get_addon, get_localized, log, notify_skippy

SETTING = "save_embedded_chapters_to_sidecars"
OFF, XML, EDL, BOTH = "Off", "XML", "EDL", "Both"
FORMATS = (OFF, XML, EDL, BOTH)


def save_format(addon) -> str:
    value = (addon_get_setting_text(addon, SETTING, OFF) or OFF).strip()
    return value if value in FORMATS else OFF


def wanted(addon, video_path, segments, origin, segment_monitor=None) -> str:
    """The format to write, or "" when nothing is to be saved for this playback."""
    fmt = save_format(addon)
    if fmt == OFF or origin != "embedded" or not segments or not video_path:
        return ""
    if segment_monitor is not None and getattr(segment_monitor, "embedded_sidecar_saved_path", None) == video_path:
        return ""
    from service_segment_sources import has_known_type
    from service_sidecar_paths import local_chapter_or_edl_file_exists, playback_path_supports_sidecar_chapters_xml

    if not has_known_type(segments):
        return ""  # chapters named "Chapter 1", "Chapter 2": nothing Skippy can skip by type
    if not playback_path_supports_sidecar_chapters_xml(video_path):
        return ""  # a stream, a plugin item or an STRM: there is no folder to write to
    if local_chapter_or_edl_file_exists(video_path, segment_monitor):
        return ""
    return fmt


def known_only(segments) -> list:
    from segment_types import resolve_segment_type

    out = []
    for segment in segments or ():
        try:
            if resolve_segment_type(segment.segment_type_label):
                out.append(segment)
        except Exception:
            continue
    return out


def write(video_path, segments, fmt) -> list:
    """Write the sidecars of ``fmt``; the paths written."""
    from segment_editor_parser import save_edl
    from service_online_sidecar_write import _write_chapters_xml_to_path
    from service_sidecar_paths import _default_new_sidecar_chapter_xml_path

    written = []
    if fmt in (XML, BOTH):
        out = _default_new_sidecar_chapter_xml_path(video_path)
        try:
            _write_chapters_xml_to_path(out, list(segments))
            written.append(out)
        except Exception as exc:
            log("⚠️ Could not save the embedded chapters as chapter XML: %s" % exc)
    if fmt in (EDL, BOTH):
        # an EDL keeps no names, only a type number: a plain "Chapter 3" would come back as a nameless segment
        known = known_only(segments)
        try:
            if known and save_edl(video_path, known):
                written.append(video_path.rsplit(".", 1)[0] + ".edl")
        except Exception as exc:
            log("⚠️ Could not save the embedded chapters as EDL: %s" % exc)
    return written


def maybe_save(video_path, segments, origin, segment_monitor=None) -> bool:
    """Start the save when this playback qualifies (on a thread: the segments are in use already)."""
    addon = get_addon()
    if not addon:
        return False
    fmt = wanted(addon, video_path, segments, origin, segment_monitor)
    if not fmt:
        return False
    if segment_monitor is not None:
        segment_monitor.embedded_sidecar_saved_path = video_path
    items = list(segments)

    def run():
        written = write(video_path, items, fmt)
        if not written:
            return
        log("💾 Saved %d embedded chapter(s) to %s" % (len(items), ", ".join(written)))
        try:
            notify_skippy(addon, get_localized(addon, 49316, "Saved the file's chapters as a sidecar"), time_ms=3500)
        except Exception:
            pass

    threading.Thread(target=run, name="skippy-embedded-sidecar", daemon=True).start()
    return True
